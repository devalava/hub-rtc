"""Apuração do mês de IBS e CBS no regime regular, a partir dos lançamentos (eventos) do mês.

Cada lançamento é um evento com nota fiscal:
- prestado: serviço prestado ou venda (nota emitida pela empresa) → débito. A redução de
  alíquota (ex.: 30% das profissões intelectuais, cClassTrib 200052) vem da classificação.
- tomado: serviço contratado (advogado, contador, oficina, médico...) → crédito.
- compra: mercadoria, bem ou nota fiscal-fatura (ex.: cartão de benefícios) → crédito.

A redução é de quem presta: o tomado entra, por padrão, com a classificação de tributação
integral (000001). Se a nota do fornecedor veio com redução, informe a classificação dela: o
crédito é o imposto da nota (LC 214, art. 47). Fornecedor do Simples só dá o crédito que ele
pagou no DAS (art. 47, § 9º, II). Gasto de uso ou consumo pessoal não dá crédito (art. 57):
o lançamento fica na lista, marcado "sem crédito", e não abate o débito.

Vale para a empresa do Lucro Presumido ou Real e para o optante do Simples que recolhe IBS e
CBS por fora (art. 41, § 3º); o restante do DAS deste fica na aba Comparativo.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from hub_rtc.dominio.comparativo import (
    CEM,
    DIA_DA_SIMULACAO,
    FUSO_DE_BRASILIA,
    ZERO,
    Iva,
    ParDeTributos,
    centavos,
    exigir_descricao,
)
from hub_rtc.dominio.erros import MotorRejeitouOperacao, OperacaoInvalida
from hub_rtc.dominio.operacao import (
    TAMANHO_CLASSIFICACAO,
    AliquotasNominais,
    ItemOperacao,
    Operacao,
    exigir_digitos,
)
from hub_rtc.dominio.regime_atual import (
    BasesDoMes,
    ComparacaoComHoje,
    RegimeDeHoje,
    comparar_com_hoje,
    tributos_de_hoje,
)
from hub_rtc.dominio.resultado import ResultadoCalculo

PRIMEIRO_ANO = 2027
MAXIMO_DE_LANCAMENTOS = 500
MAXIMO_DE_ANOS = 5
CLASSIFICACAO_INTEGRAL = "000001"


class TipoDeLancamento(StrEnum):
    PRESTADO = "prestado"
    TOMADO = "tomado"
    COMPRA = "compra"


class Efeito(StrEnum):
    DEBITO = "debito"
    CREDITO = "credito"
    # Crédito de fornecedor do Simples: o que ele pagou no DAS, não o que o motor calcula.
    CREDITO_SIMPLES = "credito_simples"
    SEM_CREDITO = "sem_credito"


CREDITOS = (Efeito.CREDITO, Efeito.CREDITO_SIMPLES)


@dataclass(frozen=True)
class Lancamento:
    tipo: TipoDeLancamento
    valor: Decimal
    descricao: str = ""
    classificacao_tributaria: str = CLASSIFICACAO_INTEGRAL
    fornecedor_do_simples: bool = False
    # Falso para gasto de uso ou consumo pessoal (LC 214, art. 57): não abate o débito.
    gera_credito: bool = True
    # Venda de mercadoria: hoje paga ICMS em vez de ISS (só para o comparativo com hoje).
    mercadoria: bool = False

    def __post_init__(self) -> None:
        if self.valor < 0:
            raise OperacaoInvalida("valor do lançamento não pode ser negativo")
        exigir_descricao(self.descricao)
        exigir_digitos(
            self.classificacao_tributaria, TAMANHO_CLASSIFICACAO, "classificação tributária"
        )
        if self.tipo is TipoDeLancamento.PRESTADO and (
            self.fornecedor_do_simples or not self.gera_credito
        ):
            raise OperacaoInvalida(
                "serviço prestado gera débito: fornecedor do Simples e 'sem crédito' "
                "só valem para tomados e compras"
            )

    @property
    def efeito(self) -> Efeito:
        if self.tipo is TipoDeLancamento.PRESTADO:
            return Efeito.DEBITO
        if not self.gera_credito:
            return Efeito.SEM_CREDITO
        if self.fornecedor_do_simples:
            return Efeito.CREDITO_SIMPLES
        return Efeito.CREDITO

    @property
    def vai_ao_motor(self) -> bool:
        return self.efeito in (Efeito.DEBITO, Efeito.CREDITO)


@dataclass(frozen=True)
class AnoDaApuracao:
    """Alíquotas nominais do ano (%) e as efetivas dos fornecedores do Simples no DAS (%)."""

    ano: int
    nominais: AliquotasNominais
    fornecedor_simples_cbs: Decimal = ZERO
    fornecedor_simples_ibs: Decimal = ZERO

    def __post_init__(self) -> None:
        if self.ano < PRIMEIRO_ANO:
            raise OperacaoInvalida(
                f"a apuração começa em {PRIMEIRO_ANO}, quando a CBS substitui PIS e Cofins"
            )
        for valor in (self.fornecedor_simples_cbs, self.fornecedor_simples_ibs):
            if not ZERO <= valor <= CEM:
                raise OperacaoInvalida(
                    "alíquota do fornecedor do Simples deve estar entre 0 e 100%"
                )


@dataclass(frozen=True)
class PedidoApuracao:
    uf: str
    municipio: int
    lancamentos: tuple[Lancamento, ...]
    anos: tuple[AnoDaApuracao, ...]
    # Regime de hoje (Lucro Presumido ou Real): com ele, cada ano compara hoje x reforma.
    hoje: RegimeDeHoje | None = None

    def __post_init__(self) -> None:
        if not self.lancamentos:
            raise OperacaoInvalida("informe ao menos um lançamento do mês")
        if len(self.lancamentos) > MAXIMO_DE_LANCAMENTOS:
            raise OperacaoInvalida(f"no máximo {MAXIMO_DE_LANCAMENTOS} lançamentos por apuração")
        if not self.anos:
            raise OperacaoInvalida("informe ao menos um ano")
        if len(self.anos) > MAXIMO_DE_ANOS:
            raise OperacaoInvalida(f"no máximo {MAXIMO_DE_ANOS} anos por apuração")
        if len({a.ano for a in self.anos}) != len(self.anos):
            raise OperacaoInvalida("ano repetido na apuração")

    def bases_do_mes(self) -> BasesDoMes:
        def somar(incluir: Callable[[Lancamento], bool]) -> Decimal:
            return sum((x.valor for x in self.lancamentos if incluir(x)), ZERO)

        return BasesDoMes(
            servicos=somar(lambda x: x.efeito is Efeito.DEBITO and not x.mercadoria),
            mercadorias=somar(lambda x: x.efeito is Efeito.DEBITO and x.mercadoria),
            entradas_com_credito=somar(lambda x: x.efeito in CREDITOS),
        )


def operacao_do_ano(pedido: PedidoApuracao, ano: AnoDaApuracao) -> Operacao | None:
    """O mês vira uma operação para o motor, um item por lançamento que ele calcula (na ordem
    dos lançamentos). Sem nenhum (só fornecedor do Simples ou sem crédito), não há o que pedir."""
    itens = tuple(
        ItemOperacao(
            n, lanc.classificacao_tributaria[:3], lanc.classificacao_tributaria, lanc.valor
        )
        for n, lanc in enumerate((x for x in pedido.lancamentos if x.vai_ao_motor), start=1)
    )
    if not itens:
        return None
    return Operacao(
        fato_gerador=datetime(ano.ano, 1, DIA_DA_SIMULACAO, 12, tzinfo=FUSO_DE_BRASILIA),
        municipio=pedido.municipio,
        uf=pedido.uf,
        itens=itens,
        aliquotas_nominais=ano.nominais,
    )


@dataclass(frozen=True)
class LancamentoApurado:
    lancamento: Lancamento
    tributos: ParDeTributos

    @property
    def efeito(self) -> Efeito:
        return self.lancamento.efeito


@dataclass(frozen=True)
class ApuracaoDoAno:
    ano: int
    lancamentos: tuple[LancamentoApurado, ...]
    comparacao: ComparacaoComHoje | None = None

    def _somar(self, efeito: Efeito) -> ParDeTributos:
        return sum((x.tributos for x in self.lancamentos if x.efeito is efeito), ParDeTributos())

    @property
    def iva(self) -> Iva:
        return Iva(
            debito=self._somar(Efeito.DEBITO),
            credito_fornecedor_regular=self._somar(Efeito.CREDITO),
            credito_fornecedor_simples=self._somar(Efeito.CREDITO_SIMPLES),
        )

    def valor_por_tipo(self, tipo: TipoDeLancamento) -> Decimal:
        return sum(
            (x.lancamento.valor for x in self.lancamentos if x.lancamento.tipo is tipo), ZERO
        )


@dataclass(frozen=True)
class ResultadoApuracao:
    anos: tuple[ApuracaoDoAno, ...]
    avisos: tuple[str, ...]


def _do_simples(lancamento: Lancamento, ano: AnoDaApuracao) -> ParDeTributos:
    return ParDeTributos(
        centavos(lancamento.valor * ano.fornecedor_simples_cbs / CEM),
        centavos(lancamento.valor * ano.fornecedor_simples_ibs / CEM),
    )


def apurar_ano(
    pedido: PedidoApuracao, ano: AnoDaApuracao, calculado: ResultadoCalculo | None
) -> ApuracaoDoAno:
    """Junta o que o motor calculou (pelo número do item de operacao_do_ano) aos lançamentos."""
    do_motor = {i.numero: ParDeTributos(i.cbs, i.ibs) for i in calculado.itens} if calculado else {}
    numero = 0
    apurados: list[LancamentoApurado] = []
    for lancamento in pedido.lancamentos:
        tributos = ParDeTributos()
        if lancamento.vai_ao_motor:
            numero += 1
            if numero not in do_motor:
                raise MotorRejeitouOperacao(f"o motor não devolveu o item {numero} da apuração")
            tributos = do_motor[numero]
        elif lancamento.efeito is Efeito.CREDITO_SIMPLES:
            tributos = _do_simples(lancamento, ano)
        apurados.append(LancamentoApurado(lancamento, tributos))
    apuracao = ApuracaoDoAno(ano.ano, tuple(apurados))
    if pedido.hoje is None:
        return apuracao
    hoje = tributos_de_hoje(pedido.hoje, pedido.bases_do_mes())
    comparacao = comparar_com_hoje(hoje, ano.ano, apuracao.iva.a_recolher.total)
    return ApuracaoDoAno(ano.ano, apuracao.lancamentos, comparacao)


def avisos_do_pedido(pedido: PedidoApuracao) -> tuple[str, ...]:
    efeitos = [x.efeito for x in pedido.lancamentos]
    avisos: list[str] = []
    if Efeito.DEBITO not in efeitos:
        avisos.append("Nenhum serviço prestado ou venda no mês: todo o crédito vira saldo credor.")
    sem_aliquota = [
        a.ano for a in pedido.anos if not (a.fornecedor_simples_cbs or a.fornecedor_simples_ibs)
    ]
    if Efeito.CREDITO_SIMPLES in efeitos and sem_aliquota:
        anos = ", ".join(str(a) for a in sem_aliquota)
        avisos.append(
            f"Há fornecedor do Simples, mas sem a alíquota efetiva dele no DAS em {anos}: "
            "o crédito desses lançamentos ficou zero."
        )
    if (quantos := efeitos.count(Efeito.SEM_CREDITO)) > 0:
        avisos.append(
            f"{quantos} lançamento(s) marcado(s) sem crédito (uso ou consumo pessoal, LC 214, "
            "art. 57): aparecem na lista, mas não abatem o débito."
        )
    return tuple(avisos)
