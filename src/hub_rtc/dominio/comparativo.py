"""Comparativo de um mês do optante do Simples: tributos de hoje x reforma, em três cenários.

- Atual: o DAS de hoje (mais o ISS/ICMS pago fora dele, como o ISS fixo).
- Reforma, tudo no Simples: o DAS pela tabela do ano (LC 214, ver simples_reforma), com a CBS e
  o IBS dentro dele. O optante não toma crédito das compras (LC 214, art. 47, § 9º, I).
- Reforma, IBS e CBS por fora ("híbrido", LC 214, art. 41, § 3º): a parte de PIS e Cofins sai do
  DAS (e a de ICMS e ISS na medida em que a transição avança) e o IBS e a CBS são apurados no
  regime regular: débito nas vendas menos crédito nas compras.
  Compra de optante do Simples só dá o crédito que ele pagou no DAS (art. 47, § 9º, II).

A partilha de hoje vem da LC 123 (simples_lc123) e a de 2027 em diante da LC 214
(simples_reforma); o débito e o crédito do regime regular, do
motor oficial (o caso de uso chama o motor e entrega os valores aqui).
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_EVEN, Decimal
from enum import StrEnum

from hub_rtc.dominio.erros import OperacaoInvalida
from hub_rtc.dominio.operacao import (
    TAMANHO_CLASSIFICACAO,
    AliquotasNominais,
    ItemOperacao,
    Operacao,
    exigir_digitos,
)
from hub_rtc.dominio.resultado import ResultadoCalculo
from hub_rtc.dominio.simples_lc123 import (
    ANEXOS,
    CBS,
    IBS,
    ICMS,
    ISS,
    LIMITE_DO_SIMPLES,
    SUBLIMITE,
    TRIBUTOS_DO_DAS,
    Enquadramento,
    enquadrar,
)
from hub_rtc.dominio.simples_reforma import enquadrar_na_reforma, fator_local

CENTAVO = Decimal("0.01")
ZERO = Decimal(0)
CEM = Decimal(100)
# Dia do mês usado como fato gerador das simulações no motor (o mês inteiro vira uma operação).
DIA_DA_SIMULACAO = 15
FUSO_DE_BRASILIA = timezone(timedelta(hours=-3))
# Tributos do DAS que a reforma extingue.
LOCAIS_EXTINTOS = (ICMS, ISS)


TAMANHO_DA_DESCRICAO = 120


def exigir_descricao(descricao: str) -> None:
    if len(descricao) > TAMANHO_DA_DESCRICAO:
        raise OperacaoInvalida(f"descrição deve ter até {TAMANHO_DA_DESCRICAO} caracteres")


def centavos(valor: Decimal) -> Decimal:
    return valor.quantize(CENTAVO, rounding=ROUND_HALF_EVEN)


class Fase(StrEnum):
    # 2027 e 2028: CBS cheia e IBS de teste (0,1%); ICMS e ISS seguem como hoje.
    TESTE = "teste"
    # 2029 a 2032: ICMS e ISS caem para 90%, 80%, 70% e 60% e o IBS ocupa o resto.
    TRANSICAO = "transicao"
    # 2033 em diante: ICMS e ISS extintos, IBS cheio.
    FINAL = "final"


ULTIMO_ANO_DE_TESTE = 2028
PRIMEIRO_ANO_FINAL = 2033
PRIMEIRO_ANO = 2027


def fase_do_ano(ano: int) -> Fase:
    if ano < PRIMEIRO_ANO:
        raise OperacaoInvalida("o comparativo começa em 2027, quando a CBS substitui PIS e Cofins")
    if ano <= ULTIMO_ANO_DE_TESTE:
        return Fase.TESTE
    return Fase.FINAL if ano >= PRIMEIRO_ANO_FINAL else Fase.TRANSICAO


class Cenario(StrEnum):
    ATUAL = "atual"
    SIMPLES = "simples"
    HIBRIDO = "hibrido"


@dataclass(frozen=True)
class Receita:
    """Receita do mês de uma atividade: anexo do Simples e a classificação no regime regular."""

    anexo: str
    valor: Decimal
    classificacao_tributaria: str = "000001"
    # Hoje o ICMS ou o ISS desta receita não entra no DAS (ex.: ISS fixo, ICMS por substituição).
    tributo_local_fora_do_das: bool = False
    descricao: str = ""

    def __post_init__(self) -> None:
        if self.valor < 0:
            raise OperacaoInvalida("valor da receita não pode ser negativo")
        exigir_descricao(self.descricao)
        exigir_digitos(
            self.classificacao_tributaria, TAMANHO_CLASSIFICACAO, "classificação tributária"
        )

    @property
    def cst(self) -> str:
        # Os três primeiros dígitos da classificação são o CST dela.
        return self.classificacao_tributaria[:3]


@dataclass(frozen=True)
class Compra:
    """Compra ou serviço tomado do mês. De optante do Simples, o crédito é o que o fornecedor
    pagou no DAS. Gasto de uso ou consumo pessoal não dá crédito (LC 214, art. 57)."""

    valor: Decimal
    fornecedor_do_simples: bool = False
    classificacao_tributaria: str = "000001"
    descricao: str = ""
    gera_credito: bool = True

    def __post_init__(self) -> None:
        if self.valor < 0:
            raise OperacaoInvalida("valor da compra não pode ser negativo")
        exigir_descricao(self.descricao)
        exigir_digitos(
            self.classificacao_tributaria, TAMANHO_CLASSIFICACAO, "classificação tributária"
        )


@dataclass(frozen=True)
class AliquotasDoAno:
    """Alíquotas nominais do regime regular e as efetivas dos fornecedores do Simples, em %."""

    ano: int
    nominais: AliquotasNominais
    fornecedor_simples_cbs: Decimal = ZERO
    fornecedor_simples_ibs: Decimal = ZERO

    def __post_init__(self) -> None:
        fase_do_ano(self.ano)
        for valor in (self.fornecedor_simples_cbs, self.fornecedor_simples_ibs):
            if not ZERO <= valor <= CEM:
                raise OperacaoInvalida(
                    "alíquota do fornecedor do Simples deve estar entre 0 e 100%"
                )

    @property
    def fase(self) -> Fase:
        return fase_do_ano(self.ano)


@dataclass(frozen=True)
class PedidoComparativo:
    receita_bruta_12_meses: Decimal
    uf: str
    municipio: int
    receitas: tuple[Receita, ...]
    anos: tuple[AliquotasDoAno, ...]
    compras: tuple[Compra, ...] = ()
    # ISS ou ICMS pago fora do DAS no mês (ex.: ISS fixo). Some em 2033, com o ISS e o ICMS.
    fora_do_das: Decimal = ZERO

    def __post_init__(self) -> None:
        self._exigir_listas()
        if not ZERO < self.receita_bruta_12_meses <= LIMITE_DO_SIMPLES:
            raise OperacaoInvalida(
                "receita bruta dos últimos 12 meses deve ser maior que zero e até R$ 4,8 milhões"
            )
        if self.fora_do_das < 0:
            raise OperacaoInvalida("valor pago fora do DAS não pode ser negativo")
        for receita in self.receitas:
            enquadrar(receita.anexo, self.receita_bruta_12_meses)

    def _exigir_listas(self) -> None:
        if not self.receitas:
            raise OperacaoInvalida("informe ao menos uma receita do mês")
        if not self.anos:
            raise OperacaoInvalida("informe ao menos um ano para comparar")
        if len({a.ano for a in self.anos}) != len(self.anos):
            raise OperacaoInvalida("ano repetido no comparativo")

    def enquadramento(self, anexo: str) -> Enquadramento:
        return enquadrar(anexo, self.receita_bruta_12_meses)


# ---------- DAS em cada cenário ----------


def _tabela(pedido: PedidoComparativo, anexo: str, ano: int | None) -> dict[str, Decimal]:
    """Cada tributo do DAS em % da receita: a tabela de hoje (ano None) ou a do ano da reforma."""
    if ano is None:
        return pedido.enquadramento(anexo).por_tributo
    return enquadrar_na_reforma(anexo, pedido.receita_bruta_12_meses, ano).por_tributo


def _fica_no_das(tributo: str, receita: Receita, cenario: Cenario) -> bool:
    # No híbrido, a CBS e o IBS saem do DAS e são apurados no regime regular.
    if cenario is Cenario.HIBRIDO and tributo in (CBS, IBS):
        return False
    # Receita com ISS fixo ou ICMS por substituição: o tributo local não está no DAS.
    return not (receita.tributo_local_fora_do_das and tributo in LOCAIS_EXTINTOS)


def das_do_cenario(pedido: PedidoComparativo, cenario: Cenario, ano: int) -> dict[str, Decimal]:
    """DAS do mês por tributo, em R$, na ordem de TRIBUTOS_DO_DAS (só os que existem)."""
    ano_da_tabela = None if cenario is Cenario.ATUAL else ano
    soma: dict[str, Decimal] = {}
    for receita in pedido.receitas:
        for tributo, percentual in _tabela(pedido, receita.anexo, ano_da_tabela).items():
            if _fica_no_das(tributo, receita, cenario):
                soma[tributo] = soma.get(tributo, ZERO) + receita.valor * percentual / CEM
    return {t: centavos(soma[t]) for t in TRIBUTOS_DO_DAS if t in soma}


# ---------- IVA do híbrido (regime regular) ----------


def operacao_do_mes(pedido: PedidoComparativo, aliquotas: AliquotasDoAno) -> Operacao:
    """O mês vira uma operação para o motor: as vendas e, depois delas, as compras de quem
    está no regime regular (estas só para saber o crédito)."""
    vendas = [
        ItemOperacao(n, r.cst, r.classificacao_tributaria, r.valor)
        for n, r in enumerate(pedido.receitas, start=1)
    ]
    regulares = [c for c in pedido.compras if c.gera_credito and not c.fornecedor_do_simples]
    compras = [
        ItemOperacao(
            len(vendas) + n, c.classificacao_tributaria[:3], c.classificacao_tributaria, c.valor
        )
        for n, c in enumerate(regulares, start=1)
    ]
    return Operacao(
        fato_gerador=datetime(aliquotas.ano, 1, DIA_DA_SIMULACAO, 12, tzinfo=FUSO_DE_BRASILIA),
        municipio=pedido.municipio,
        uf=pedido.uf,
        itens=tuple(vendas + compras),
        aliquotas_nominais=aliquotas.nominais,
    )


@dataclass(frozen=True)
class ParDeTributos:
    cbs: Decimal = ZERO
    ibs: Decimal = ZERO

    def __add__(self, outro: "ParDeTributos") -> "ParDeTributos":
        return ParDeTributos(self.cbs + outro.cbs, self.ibs + outro.ibs)

    def __sub__(self, outro: "ParDeTributos") -> "ParDeTributos":
        return ParDeTributos(self.cbs - outro.cbs, self.ibs - outro.ibs)

    def positivo(self) -> "ParDeTributos":
        return ParDeTributos(max(self.cbs, ZERO), max(self.ibs, ZERO))

    @property
    def total(self) -> Decimal:
        return self.cbs + self.ibs


@dataclass(frozen=True)
class Iva:
    """IBS e CBS apurados no regime regular. Crédito de CBS só abate CBS; de IBS, só IBS."""

    debito: ParDeTributos
    credito_fornecedor_regular: ParDeTributos
    credito_fornecedor_simples: ParDeTributos

    @property
    def credito(self) -> ParDeTributos:
        return self.credito_fornecedor_regular + self.credito_fornecedor_simples

    @property
    def a_recolher(self) -> ParDeTributos:
        return (self.debito - self.credito).positivo()

    @property
    def saldo_credor(self) -> ParDeTributos:
        return (self.credito - self.debito).positivo()


def apurar_iva(
    pedido: PedidoComparativo, aliquotas: AliquotasDoAno, calculado: ResultadoCalculo
) -> Iva:
    """Separa, no resultado do motor, o débito das vendas e o crédito das compras."""
    vendas = len(pedido.receitas)

    def somar(itens: list[ParDeTributos]) -> ParDeTributos:
        return sum(itens, ParDeTributos())

    debito = somar([ParDeTributos(i.cbs, i.ibs) for i in calculado.itens if i.numero <= vendas])
    credito = somar([ParDeTributos(i.cbs, i.ibs) for i in calculado.itens if i.numero > vendas])
    do_simples = sum(
        (c.valor for c in pedido.compras if c.gera_credito and c.fornecedor_do_simples), ZERO
    )
    credito_simples = ParDeTributos(
        centavos(do_simples * aliquotas.fornecedor_simples_cbs / CEM),
        centavos(do_simples * aliquotas.fornecedor_simples_ibs / CEM),
    )
    return Iva(debito, credito, credito_simples)


# ---------- resultado ----------


@dataclass(frozen=True)
class CenarioDoAno:
    cenario: Cenario
    das: dict[str, Decimal]
    fora_do_das: Decimal
    iva: Iva | None = None

    @property
    def das_total(self) -> Decimal:
        return sum(self.das.values(), ZERO)

    @property
    def total(self) -> Decimal:
        iva = self.iva.a_recolher.total if self.iva else ZERO
        return self.das_total + self.fora_do_das + iva


@dataclass(frozen=True)
class ComparativoDoAno:
    ano: int
    fase: Fase
    cenarios: tuple[CenarioDoAno, ...]

    @property
    def atual(self) -> CenarioDoAno:
        return self.cenarios[0]


@dataclass(frozen=True)
class ResultadoComparativo:
    enquadramentos: tuple[Enquadramento, ...]
    anos: tuple[ComparativoDoAno, ...]
    avisos: tuple[str, ...]


def _ibs_fora_no_simples(pedido: PedidoComparativo, iva: Iva) -> Iva | None:
    """Acima do sublimite o IBS não é recolhido no Simples nem com a empresa "toda no Simples"
    (LC 123, art. 13-A, redação da LC 214): é apurado por fora, débito menos crédito."""
    if pedido.receita_bruta_12_meses <= SUBLIMITE:
        return None
    partes = (iva.debito, iva.credito_fornecedor_regular, iva.credito_fornecedor_simples)
    return Iva(*(ParDeTributos(ibs=parte.ibs) for parte in partes))


def comparar_ano(
    pedido: PedidoComparativo, aliquotas: AliquotasDoAno, iva: Iva
) -> ComparativoDoAno:
    ano = aliquotas.ano
    # ISS e ICMS pagos fora do DAS caem com a transição (90% a 60% de 2029 a 2032) e somem em 2033.
    fora_na_reforma = centavos(pedido.fora_do_das * fator_local(ano))
    return ComparativoDoAno(
        ano=ano,
        fase=aliquotas.fase,
        cenarios=(
            CenarioDoAno(
                Cenario.ATUAL, das_do_cenario(pedido, Cenario.ATUAL, ano), pedido.fora_do_das
            ),
            CenarioDoAno(
                Cenario.SIMPLES,
                das_do_cenario(pedido, Cenario.SIMPLES, ano),
                fora_na_reforma,
                _ibs_fora_no_simples(pedido, iva),
            ),
            CenarioDoAno(
                Cenario.HIBRIDO, das_do_cenario(pedido, Cenario.HIBRIDO, ano), fora_na_reforma, iva
            ),
        ),
    )


def enquadramentos_do_pedido(pedido: PedidoComparativo) -> tuple[Enquadramento, ...]:
    anexos = dict.fromkeys(r.anexo for r in pedido.receitas)
    return tuple(pedido.enquadramento(anexo) for anexo in anexos)


def avisos_do_pedido(enquadramentos: tuple[Enquadramento, ...]) -> tuple[str, ...]:
    avisos: list[str] = []
    if any(e.faixa == len(ANEXOS[e.anexo]) for e in enquadramentos):
        avisos.append(
            "Receita acima de R$ 3,6 milhões (sublimite): o ICMS, o ISS e o IBS saem do DAS, "
            'e o IBS aparece "por fora" também no cenário todo no Simples. '
            'Informe o que for pago deles em "pago fora do DAS". '
            "Em 2027 e 2028 essa faixa tem alíquota e partilha próprias (LC 214)."
        )
    if any(e.anexo == "IV" for e in enquadramentos):
        avisos.append(
            "Anexo IV: a CPP é paga fora do DAS e não entra no comparativo "
            "(é a mesma nos três cenários)."
        )
    return tuple(avisos)
