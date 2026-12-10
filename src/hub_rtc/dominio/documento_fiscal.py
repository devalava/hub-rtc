"""Leitura de NF-e (modelo 55) e NFS-e nacional (XML) para propor lançamentos da Apuração.

O CNPJ da empresa diz de que lado ela está na nota:
- NF-e emitida por ela, de saída → venda (débito, mercadoria); de entrada → compra, com aviso;
- NF-e destinada a ela → compra; NFS-e em que ela presta → serviço prestado;
- NFS-e em que ela toma → serviço tomado.

Do próprio XML saem o valor, a classificação tributária (quando a nota traz `cClassTrib`) e se o
fornecedor é do Simples (CRT da NF-e; `opSimpNac` da NFS-e), sem consulta a ninguém. NFS-e de
padrão ABRASF (versões 1.x e 2.x, `CompNfse`/`InfNfse`, com lista de várias notas) também é lida;
layouts próprios de prefeitura (ex.: São Paulo) não. O ABRASF não traz a classificação do IBS e da
CBS, então a nota entra como 000001, com aviso. O XML é recusado se tiver DOCTYPE ou ENTITY (ataque
de expansão de entidades), então o leitor padrão é seguro.
"""

import re
import xml.etree.ElementTree as ET  # noqa: S405 - DOCTYPE e ENTITY são recusados antes.
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from hub_rtc.dominio.apuracao import CLASSIFICACAO_INTEGRAL, TipoDeLancamento
from hub_rtc.dominio.empresa import normalizar_cnpj
from hub_rtc.dominio.erros import OperacaoInvalida

TAMANHO_MAXIMO_XML = 5 * 1024 * 1024
TAMANHO_DA_DESCRICAO = 120
PROIBIDO_NO_XML = re.compile(rb"<!\s*(DOCTYPE|ENTITY)", re.IGNORECASE)
INICIOS_DE_UTF16 = (b"\xff\xfe", b"\xfe\xff")
RAIZES_DA_NFE = ("nfeProc", "NFe")
STATUS_AUTORIZADOS = ("100", "150")
CRT_DO_SIMPLES = ("1", "4")
CRT_DO_SIMPLES_COM_EXCESSO = "2"
OPCOES_DE_SIMPLES_NA_NFSE = ("2", "3")  # 2 = MEI, 3 = ME ou EPP optante do Simples
OPTANTE_DO_SIMPLES_NO_ABRASF = "1"  # 1 = sim, 2 = não
MAXIMO_DE_NOTAS_POR_ARQUIVO = 500
TIPO_DE_ENTRADA = "0"
FINALIDADE_DE_DEVOLUCAO = "4"
FORMATO_DA_CLASSIFICACAO = re.compile(r"\d{6}")


@dataclass(frozen=True)
class LancamentoLido:
    tipo: TipoDeLancamento
    valor: Decimal
    descricao: str
    classificacao_tributaria: str = CLASSIFICACAO_INTEGRAL
    fornecedor_do_simples: bool = False
    mercadoria: bool = False


@dataclass(frozen=True)
class DocumentoLido:
    tipo_documento: str
    # Chave da NF-e ou Id da NFS-e: serve para não contar a mesma nota duas vezes.
    chave: str
    numero: str
    competencia: str
    lancamentos: tuple[LancamentoLido, ...]
    avisos: tuple[str, ...]


@dataclass(frozen=True)
class ArquivoLido:
    """O que um arquivo deu: as notas lidas e, de arquivo com várias, as que foram recusadas."""

    documentos: tuple[DocumentoLido, ...]
    recusadas: tuple[str, ...] = ()


# ---------- navegação no XML, sem depender do namespace ----------


def _nome(no: ET.Element) -> str:
    return no.tag.rsplit("}", 1)[-1]


def _filho(no: ET.Element | None, nome: str) -> ET.Element | None:
    if no is None:
        return None
    return next((c for c in no if _nome(c) == nome), None)


def _descer(no: ET.Element | None, *caminho: str) -> ET.Element | None:
    for nome in caminho:
        no = _filho(no, nome)
    return no


def _texto(no: ET.Element | None, *caminho: str) -> str:
    destino = _descer(no, *caminho)
    return (destino.text or "").strip() if destino is not None else ""


def _procurar(no: ET.Element, nome: str) -> ET.Element | None:
    return next((e for e in no.iter() if _nome(e) == nome), None)


def _valor(texto: str) -> Decimal:
    try:
        valor = Decimal(texto or "0")
    except InvalidOperation as erro:
        raise OperacaoInvalida(f"valor inválido no XML: '{texto}'") from erro
    if not valor.is_finite():
        raise OperacaoInvalida(f"valor inválido no XML: '{texto}'")
    return valor


def _classificacao(no: ET.Element) -> str:
    achado = _procurar(no, "cClassTrib")
    texto = (achado.text or "").strip() if achado is not None else ""
    return texto if FORMATO_DA_CLASSIFICACAO.fullmatch(texto) else CLASSIFICACAO_INTEGRAL


def _cnpj(parte: ET.Element | None) -> str:
    return _texto(parte, "CNPJ").upper()


def _descricao(origem: str, numero: str, *detalhes: str) -> str:
    partes = [f"{origem} nº {numero}", *[d for d in detalhes if d]]
    return " · ".join(partes)[:TAMANHO_DA_DESCRICAO]


def _raiz(xml: bytes) -> ET.Element:
    if xml.startswith(INICIOS_DE_UTF16):
        raise OperacaoInvalida("XML em UTF-16 não é suportado: salve-o em UTF-8")
    if PROIBIDO_NO_XML.search(xml):
        raise OperacaoInvalida("XML recusado: DOCTYPE e ENTITY não são aceitos")
    try:
        return ET.fromstring(xml)  # noqa: S314 - conferido acima.
    except ET.ParseError as erro:
        raise OperacaoInvalida(f"o arquivo não é um XML válido: {erro}") from erro


# ---------- itens agrupados por classificação ----------


@dataclass(frozen=True)
class _Item:
    classificacao: str
    valor: Decimal
    produto: str


def _agrupar(itens: list[_Item]) -> list[tuple[str, Decimal, str]]:
    """Um lançamento por classificação: soma os valores e resume o produto."""
    grupos: dict[str, list[_Item]] = {}
    for item in itens:
        grupos.setdefault(item.classificacao, []).append(item)
    resumo: list[tuple[str, Decimal, str]] = []
    for classificacao, lista in grupos.items():
        produto = lista[0].produto + (" e outros" if len(lista) > 1 and lista[0].produto else "")
        resumo.append((classificacao, sum((i.valor for i in lista), Decimal(0)), produto))
    return resumo


# ---------- NF-e ----------


@dataclass(frozen=True)
class _Papel:
    tipo: TipoDeLancamento
    outra_parte: str
    fornecedor_do_simples: bool = False
    mercadoria: bool = False
    avisos: tuple[str, ...] = ()


def _conferir_protocolo(raiz: ET.Element) -> tuple[str, ...]:
    protocolo = _procurar(raiz, "protNFe")
    status = _texto(_descer(protocolo, "infProt"), "cStat") if protocolo is not None else ""
    if not status:
        return ("NF-e sem protocolo de autorização no arquivo: confirme que foi autorizada",)
    if status not in STATUS_AUTORIZADOS:
        raise OperacaoInvalida(f"NF-e não autorizada (cStat {status}): não entra na apuração")
    return ()


def _papel_na_nfe(inf: ET.Element, empresa: str) -> _Papel:
    emit, dest, ide = _filho(inf, "emit"), _filho(inf, "dest"), _filho(inf, "ide")
    if _cnpj(emit) == empresa:
        if _texto(ide, "tpNF") == TIPO_DE_ENTRADA:
            aviso = "NF-e de entrada emitida pela própria empresa: confira se dá crédito"
            return _Papel(TipoDeLancamento.COMPRA, _texto(dest, "xNome"), avisos=(aviso,))
        return _Papel(TipoDeLancamento.PRESTADO, _texto(dest, "xNome"), mercadoria=True)
    if _cnpj(dest) == empresa:
        crt = _texto(emit, "CRT")
        avisos: tuple[str, ...] = ()
        if crt == CRT_DO_SIMPLES_COM_EXCESSO:
            avisos = ("Fornecedor do Simples com excesso de sublimite: confira o crédito",)
        return _Papel(
            TipoDeLancamento.COMPRA,
            _texto(emit, "xNome"),
            fornecedor_do_simples=crt in CRT_DO_SIMPLES,
            avisos=avisos,
        )
    raise OperacaoInvalida("a empresa (CNPJ informado) não é emitente nem destinatária desta NF-e")


def _itens_da_nfe(inf: ET.Element) -> list[_Item]:
    itens: list[_Item] = []
    for det in (d for d in inf if _nome(d) == "det"):
        prod = _filho(det, "prod")
        soma = sum(
            (_valor(_texto(prod, campo)) for campo in ("vProd", "vFrete", "vSeg", "vOutro")),
            Decimal(0),
        )
        valor = soma - _valor(_texto(prod, "vDesc"))
        itens.append(_Item(_classificacao(det), valor, _texto(prod, "xProd")))
    return itens


def _aviso_de_cfop(inf: ET.Element) -> tuple[str, ...]:
    for det in (d for d in inf if _nome(d) == "det"):
        cfop = _texto(_filho(det, "prod"), "CFOP")
        if len(cfop) == 4 and cfop[1] == "9":  # noqa: PLR2004 - 5.9xx, 6.9xx: outras operações
            return (f"CFOP {cfop} (remessa ou outra operação sem venda): confira se entra",)
    return ()


def _ler_nfe(raiz: ET.Element, empresa: str) -> DocumentoLido:
    inf = _procurar(raiz, "infNFe")
    if inf is None:
        raise OperacaoInvalida("NF-e sem o grupo infNFe")
    ide = _filho(inf, "ide")
    if _texto(ide, "finNFe") == FINALIDADE_DE_DEVOLUCAO:
        raise OperacaoInvalida("NF-e de devolução: lance à mão, pois ela reduz débito ou crédito")
    avisos = _conferir_protocolo(raiz)
    papel = _papel_na_nfe(inf, empresa)
    numero = _texto(ide, "nNF")
    lancamentos = tuple(
        LancamentoLido(
            papel.tipo,
            valor,
            _descricao("NF-e", numero, papel.outra_parte, produto),
            classificacao,
            papel.fornecedor_do_simples,
            papel.mercadoria,
        )
        for classificacao, valor, produto in _agrupar(_itens_da_nfe(inf))
        if valor > 0
    )
    emissao = _texto(ide, "dhEmi") or _texto(ide, "dEmi")
    avisos = (*avisos, *papel.avisos, *_aviso_de_cfop(inf))
    chave = inf.get("Id", "").removeprefix("NFe")
    _exigir_valor(lancamentos)
    return DocumentoLido("NF-e", chave, numero, emissao[:7], lancamentos, avisos)


# ---------- NFS-e nacional ----------


def _ler_nfse(raiz: ET.Element, empresa: str) -> DocumentoLido:
    inf = _filho(raiz, "infNFSe")
    dps = _descer(inf, "DPS", "infDPS")
    if inf is None or dps is None:
        raise OperacaoInvalida("NFS-e nacional sem o grupo infNFSe/DPS/infDPS")
    prestador = _texto(dps, "prest", "CNPJ").upper() or _cnpj(_filho(inf, "emit"))
    tomador = _cnpj(_filho(dps, "toma"))
    numero = _texto(inf, "nNFSe")
    servico = _texto(dps, "serv", "cServ", "xDescServ")
    valor = _valor(_texto(dps, "valores", "vServPrest", "vServ"))
    classificacao = _classificacao(dps)
    if prestador == empresa:
        papel = _Papel(TipoDeLancamento.PRESTADO, _texto(dps, "toma", "xNome"))
    elif tomador == empresa:
        opcao = _texto(dps, "prest", "regTrib", "opSimpNac")
        papel = _Papel(
            TipoDeLancamento.TOMADO,
            _texto(inf, "emit", "xNome") or _texto(dps, "prest", "xNome"),
            fornecedor_do_simples=opcao in OPCOES_DE_SIMPLES_NA_NFSE,
        )
    else:
        raise OperacaoInvalida(
            "a empresa (CNPJ informado) não é prestadora nem tomadora desta NFS-e"
        )
    lancamentos = (
        (
            LancamentoLido(
                papel.tipo,
                valor,
                _descricao("NFS-e", numero, papel.outra_parte, servico),
                classificacao,
                papel.fornecedor_do_simples,
            ),
        )
        if valor > 0
        else ()
    )
    competencia = (_texto(dps, "dCompet") or _texto(dps, "dhEmi"))[:7]
    chave = inf.get("Id", "") or f"{prestador}-{numero}"
    _exigir_valor(lancamentos)
    return DocumentoLido("NFS-e", chave, numero, competencia, lancamentos, ())


def _exigir_valor(lancamentos: tuple[LancamentoLido, ...]) -> None:
    if not lancamentos:
        raise OperacaoInvalida("a nota não tem valor a lançar")


# ---------- NFS-e municipal (padrão ABRASF) ----------

AVISO_SEM_CLASSIFICACAO = (
    "NFS-e municipal não traz a classificação do IBS e da CBS (entrou como 000001): "
    "ajuste se o serviço tiver redução"
)


def _achado(no: ET.Element | None, *nomes: str) -> ET.Element | None:
    for nome in nomes:
        achado = _procurar(no, nome) if no is not None else None
        if achado is not None:
            return achado
    return None


def _cnpj_abrasf(inf: ET.Element, *grupos: str) -> str:
    cnpj = _achado(_achado(inf, *grupos), "Cnpj")
    return (cnpj.text or "").strip().upper() if cnpj is not None else ""


def _razao_abrasf(inf: ET.Element, *grupos: str) -> str:
    razao = _achado(_achado(inf, *grupos), "RazaoSocial")
    return (razao.text or "").strip() if razao is not None else ""


def _ler_nfse_abrasf(inf: ET.Element, empresa: str) -> DocumentoLido:
    prestador = _cnpj_abrasf(inf, "PrestadorServico", "Prestador", "IdentificacaoPrestador")
    tomador = _cnpj_abrasf(inf, "TomadorServico", "Tomador", "IdentificacaoTomador")
    numero = _texto(inf, "Numero")
    servico = " ".join(
        _texto(
            _achado(inf, "Discriminacao"),
        ).split()
    )
    valor = _valor(_texto(_achado(inf, "ValorServicos")))
    if prestador == empresa:
        papel = _Papel(
            TipoDeLancamento.PRESTADO,
            _razao_abrasf(inf, "TomadorServico", "Tomador"),
            avisos=(AVISO_SEM_CLASSIFICACAO,),
        )
    elif tomador == empresa:
        optante = _texto(_achado(inf, "OptanteSimplesNacional"))
        papel = _Papel(
            TipoDeLancamento.TOMADO,
            _razao_abrasf(inf, "PrestadorServico", "Prestador"),
            fornecedor_do_simples=optante == OPTANTE_DO_SIMPLES_NO_ABRASF,
        )
    else:
        raise OperacaoInvalida(
            "a empresa (CNPJ informado) não é prestadora nem tomadora desta NFS-e"
        )
    lancamentos = (
        (
            LancamentoLido(
                papel.tipo,
                valor,
                _descricao("NFS-e", numero, papel.outra_parte, servico),
                CLASSIFICACAO_INTEGRAL,
                papel.fornecedor_do_simples,
            ),
        )
        if valor > 0
        else ()
    )
    _exigir_valor(lancamentos)
    emissao = _texto(_achado(inf, "Competencia")) or _texto(_achado(inf, "DataEmissao"))
    chave = inf.get("Id", "") or f"{prestador}-{numero}"
    return DocumentoLido("NFS-e", chave, numero, emissao[:7], lancamentos, papel.avisos)


def _ler_unidade_abrasf(unidade: ET.Element, empresa: str) -> DocumentoLido:
    inf = _procurar(unidade, "InfNfse")
    if inf is None:
        raise OperacaoInvalida("NFS-e sem o grupo InfNfse")
    if _procurar(unidade, "NfseCancelamento") is not None:
        raise OperacaoInvalida("NFS-e cancelada: não entra na apuração")
    return _ler_nfse_abrasf(inf, empresa)


def _ler_lista_abrasf(raiz: ET.Element, empresa: str) -> ArquivoLido:
    unidades = [e for e in raiz.iter() if _nome(e) == "CompNfse"] or [
        e for e in raiz.iter() if _nome(e) == "Nfse"
    ]
    if len(unidades) > MAXIMO_DE_NOTAS_POR_ARQUIVO:
        raise OperacaoInvalida(f"no máximo {MAXIMO_DE_NOTAS_POR_ARQUIVO} notas por arquivo")
    lidas: list[DocumentoLido] = []
    recusadas: list[str] = []
    for unidade in unidades:
        try:
            lidas.append(_ler_unidade_abrasf(unidade, empresa))
        except OperacaoInvalida as erro:
            numero = _texto(_procurar(unidade, "InfNfse"), "Numero") or "?"
            recusadas.append(f"NFS-e nº {numero}: {erro}")
    if not lidas:
        primeira = recusadas[0]
        raise OperacaoInvalida(
            primeira
            if len(recusadas) == 1
            else f"nenhuma das {len(recusadas)} notas pôde ser lida; a primeira: {primeira}"
        )
    return ArquivoLido(tuple(lidas), tuple(recusadas))


def ler_arquivo(xml: bytes, cnpj_da_empresa: str) -> ArquivoLido:
    """Notas de um XML de NF-e, NFS-e nacional ou NFS-e ABRASF (que pode trazer várias)."""
    empresa = normalizar_cnpj(cnpj_da_empresa)
    raiz = _raiz(xml)
    nome = _nome(raiz)
    if nome in RAIZES_DA_NFE:
        return ArquivoLido((_ler_nfe(raiz, empresa),))
    if nome == "NFSe":
        return ArquivoLido((_ler_nfse(raiz, empresa),))
    if _procurar(raiz, "InfNfse") is not None:
        return _ler_lista_abrasf(raiz, empresa)
    raise OperacaoInvalida(
        f"documento não reconhecido (raiz <{nome}>): envie a NF-e (modelo 55), a NFS-e nacional "
        "ou a NFS-e no padrão ABRASF"
    )
