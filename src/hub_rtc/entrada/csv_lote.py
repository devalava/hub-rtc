"""Leitura do lote em CSV (planilha do Excel): uma linha por item, cada uma vira uma operação.

Aceita o que o Excel em português produz: separador ";" (ou "," ou tab), UTF-8 com BOM ou
ANSI (cp1252), vírgula decimal, data AAAA-MM-DD ou DD/MM/AAAA e códigos sem os zeros à
esquerda (o Excel troca "000" por "0"). Os nomes das colunas seguem o simulador do Conta
Azul (NCM/NBS, CST, cClassTrib, preço, quantidade) e têm sinônimos.
"""

import csv
import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from io import StringIO

from hub_rtc.dominio.erros import OperacaoInvalida
from hub_rtc.dominio.lote import LIMITE_DE_LINHAS, LinhaDoLote
from hub_rtc.dominio.operacao import (
    TAMANHO_CLASSIFICACAO,
    TAMANHO_CST,
    TAMANHO_NBS,
    AliquotasNominais,
    ItemOperacao,
    Operacao,
)

TAMANHO_NCM = 8
TAMANHO_MUNICIPIO = 7
FUSO_DO_FATO_GERADOR = timezone(timedelta(hours=-3))
SEPARADORES = ";,\t"

# nome canônico -> nomes aceitos no cabeçalho (já sem acento, em minúsculas)
SINONIMOS: dict[str, tuple[str, ...]] = {
    "referencia": ("referencia", "ref", "descricao", "produto", "pedido", "nome"),
    "data": ("data", "data fato gerador", "fato gerador", "data da operacao", "data da venda"),
    "uf": ("uf", "estado"),
    "municipio": ("municipio", "municipio ibge", "codigo municipio", "ibge"),
    "cst": ("cst", "situacao tributaria"),
    "classificacao": ("classificacao", "classificacao tributaria", "cclasstrib", "class trib"),
    "ncm": ("ncm",),
    "nbs": ("nbs",),
    "base": ("base", "base de calculo", "base calculo", "valor total", "valor da operacao"),
    "preco": ("preco", "preco de venda", "preco de venda atual", "preco unitario", "valor"),
    "quantidade": ("quantidade", "qtd", "qtde"),
    "documento": ("documento", "tipo documento", "tipo de documento", "modelo"),
    "aliq_cbs": ("aliq cbs", "aliquota cbs", "aliquota nominal cbs"),
    "aliq_ibs_uf": ("aliq ibs uf", "aliquota ibs uf", "aliquota ibs estadual"),
    "aliq_ibs_municipal": ("aliq ibs municipal", "aliquota ibs municipal", "aliq ibs mun"),
}
OBRIGATORIAS = ("cst", "classificacao")
SO_MILHAR = re.compile(r"[1-9]\d{0,2}(\.\d{3})+")
INICIO_DAS_ALIQUOTAS_NOMINAIS = date(2027, 1, 1)
ULTIMO_ANO_DA_PRIMEIRA_ALIQUOTA = 2028


@dataclass(frozen=True)
class PadroesDoLote:
    """Valores usados quando a planilha não tem a coluna (ou a célula está vazia)."""

    data: date | None = None
    uf: str | None = None
    municipio: int | None = None
    aliquotas: AliquotasNominais | None = None


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", sem_acento.lower()).strip()


def decodificar(conteudo: bytes) -> str:
    try:
        return conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        return conteudo.decode("cp1252", errors="replace")


def _separador(cabecalho: str) -> str:
    return max(SEPARADORES, key=cabecalho.count)


def _decimal(texto: str, nome: str) -> Decimal:
    limpo = re.sub(r"[R$\s]", "", texto)
    if "," in limpo:
        limpo = limpo.replace(".", "").replace(",", ".")
    try:
        valor = Decimal(limpo)
    except InvalidOperation:
        raise OperacaoInvalida(f"{nome} inválido: '{texto}'") from None
    if not valor.is_finite():
        raise OperacaoInvalida(f"{nome} inválido: '{texto}'")
    return valor


def _reais(texto: str, nome: str) -> Decimal:
    """Valor em reais: dinheiro não tem três casas, então "250.000" é duzentos e cinquenta mil."""
    limpo = re.sub(r"[R$\s]", "", texto)
    return _decimal(limpo.replace(".", "") if SO_MILHAR.fullmatch(limpo) else limpo, nome)


def _preco(texto: str) -> Decimal:
    """Preço unitário pode ter três casas (combustível), então "5.899" é ambíguo: pede a vírgula."""
    if SO_MILHAR.fullmatch(re.sub(r"[R$\s]", "", texto)):
        raise OperacaoInvalida(
            f"preço ambíguo: '{texto}'. Use vírgula nos decimais (5,899) ou tire o ponto (5899)"
        )
    return _decimal(texto, "preço")


def _data(texto: str) -> date:
    for formato, tamanho in (("%Y-%m-%d", 10), ("%d/%m/%Y", 10)):
        try:
            return datetime.strptime(texto.strip()[:tamanho], formato).date()
        except ValueError:
            continue
    raise OperacaoInvalida(f"data inválida: '{texto}' (use AAAA-MM-DD ou DD/MM/AAAA)")


def _codigo(texto: str, tamanho: int, nome: str) -> str:
    """Só os dígitos, com os zeros à esquerda que o Excel costuma comer."""
    digitos = re.sub(r"\D", "", texto)
    if not digitos or len(digitos) > tamanho:
        raise OperacaoInvalida(f"{nome} deve ter {tamanho} dígitos, recebido '{texto}'")
    return digitos.zfill(tamanho)


def _municipio(texto: str) -> int:
    """Código do IBGE com 7 dígitos, exatos: completar com zeros apontaria outro município."""
    digitos = re.sub(r"\D", "", texto)
    if len(digitos) != TAMANHO_MUNICIPIO:
        raise OperacaoInvalida(
            f"município deve ter {TAMANHO_MUNICIPIO} dígitos (IBGE), recebido '{texto}'"
        )
    return int(digitos)


def _mapa_de_colunas(cabecalho: list[str]) -> dict[str, int]:
    posicao: dict[str, int] = {}
    for indice, titulo in enumerate(cabecalho):
        normalizado = _normalizar(titulo)
        for canonico, nomes in SINONIMOS.items():
            if normalizado in nomes and canonico not in posicao:
                posicao[canonico] = indice
    return posicao


def _validar_colunas(colunas: Mapping[str, int], padroes: PadroesDoLote) -> None:
    faltam = [nome for nome in OBRIGATORIAS if nome not in colunas]
    if "base" not in colunas and "preco" not in colunas:
        faltam.append("base (ou preço)")
    for nome, padrao in (
        ("data", padroes.data),
        ("uf", padroes.uf),
        ("municipio", padroes.municipio),
    ):
        if nome not in colunas and padrao is None:
            faltam.append(nome)
    if faltam:
        raise OperacaoInvalida(
            "Faltam colunas na planilha: " + ", ".join(faltam) + ". Veja o modelo para baixar."
        )


def _base(valor: Mapping[str, str]) -> Decimal:
    if valor.get("base"):
        return _reais(valor["base"], "base")
    if not valor.get("preco"):
        raise OperacaoInvalida("informe a base ou o preço")
    quantidade = _decimal(valor["quantidade"], "quantidade") if valor.get("quantidade") else 1
    return _preco(valor["preco"]) * quantidade


def _aliquotas(
    valor: Mapping[str, str], padrao: AliquotasNominais | None
) -> AliquotasNominais | None:
    campos = ("aliq_cbs", "aliq_ibs_uf", "aliq_ibs_municipal")
    informados = [valor.get(campo) for campo in campos]
    if not any(informados):
        return padrao
    if not all(informados):
        raise OperacaoInvalida("informe as três alíquotas nominais (CBS, IBS UF e IBS municipal)")
    cbs, ibs_uf, ibs_municipal = (_decimal(texto or "", "alíquota") for texto in informados)
    return AliquotasNominais(cbs, ibs_uf, ibs_municipal)


def _ano_das_aliquotas(ano: int) -> int:
    """2027 e 2028 têm as mesmas alíquotas; de 2029 em diante cada ano tem as suas."""
    return ano if ano > ULTIMO_ANO_DA_PRIMEIRA_ALIQUOTA else INICIO_DAS_ALIQUOTAS_NOMINAIS.year


def _padrao_do_dia(dia: date, padroes: PadroesDoLote) -> AliquotasNominais | None:
    """A alíquota padrão vale de 2027 em diante (antes o motor usa a dele) e só para as linhas do
    período da data padrão: a de 2027 não serve para uma linha de 2033."""
    if dia < INICIO_DAS_ALIQUOTAS_NOMINAIS:
        return None
    if padroes.data and _ano_das_aliquotas(padroes.data.year) != _ano_das_aliquotas(dia.year):
        return None
    return padroes.aliquotas


def _operacao(valor: Mapping[str, str], padroes: PadroesDoLote) -> Operacao:
    dia = _data(valor["data"]) if valor.get("data") else padroes.data
    uf = (valor.get("uf") or padroes.uf or "").strip().upper()
    municipio = _municipio(valor["municipio"]) if valor.get("municipio") else padroes.municipio
    if dia is None or municipio is None:
        raise OperacaoInvalida("informe a data e o município")
    item = ItemOperacao(
        numero=1,
        cst=_codigo(valor.get("cst", ""), TAMANHO_CST, "CST"),
        classificacao_tributaria=_codigo(
            valor.get("classificacao", ""), TAMANHO_CLASSIFICACAO, "classificação tributária"
        ),
        base_calculo=_base(valor),
        ncm=_codigo(valor["ncm"], TAMANHO_NCM, "NCM") if valor.get("ncm") else None,
        nbs=_codigo(valor["nbs"], TAMANHO_NBS, "NBS") if valor.get("nbs") else None,
    )
    return Operacao(
        fato_gerador=datetime(dia.year, dia.month, dia.day, 12, tzinfo=FUSO_DO_FATO_GERADOR),
        municipio=municipio,
        uf=uf,
        itens=(item,),
        tipo_documento=int(_codigo(valor["documento"], 2, "tipo de documento"))
        if valor.get("documento")
        else None,
        aliquotas_nominais=_aliquotas(valor, _padrao_do_dia(dia, padroes)),
    )


def _linha(numero: int, valor: Mapping[str, str], padroes: PadroesDoLote) -> LinhaDoLote:
    referencia = valor.get("referencia", "")
    try:
        return LinhaDoLote(numero, referencia, _operacao(valor, padroes), brutos=valor)
    except (OperacaoInvalida, ValueError) as erro:
        return LinhaDoLote(numero, referencia, None, str(erro), brutos=valor)


def ler_lote(conteudo: bytes, padroes: PadroesDoLote) -> tuple[LinhaDoLote, ...]:
    try:
        return _ler_linhas(conteudo, padroes)
    except csv.Error as erro:
        raise OperacaoInvalida("A planilha tem uma célula grande demais ou mal formada.") from erro


def _ler_linhas(conteudo: bytes, padroes: PadroesDoLote) -> tuple[LinhaDoLote, ...]:
    texto = decodificar(conteudo).strip()
    if not texto:
        raise OperacaoInvalida("O arquivo está vazio.")
    leitor = csv.reader(StringIO(texto), delimiter=_separador(texto.splitlines()[0]))
    colunas = _mapa_de_colunas(next(leitor))
    _validar_colunas(colunas, padroes)
    linhas: list[LinhaDoLote] = []
    for celulas in leitor:
        if not any(celula.strip() for celula in celulas):
            continue
        valor = {
            nome: celulas[posicao].strip()
            for nome, posicao in colunas.items()
            if posicao < len(celulas)
        }
        linhas.append(_linha(leitor.line_num, valor, padroes))
        if len(linhas) > LIMITE_DE_LINHAS:
            raise OperacaoInvalida(f"O lote passa de {LIMITE_DE_LINHAS} linhas. Divida a planilha.")
    if not linhas:
        raise OperacaoInvalida("A planilha não tem nenhuma linha de dados.")
    return tuple(linhas)
