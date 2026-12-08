"""Tributos de hoje sobre o consumo da empresa do Lucro Presumido ou Real, e o que sobra deles em
cada ano da transição para a reforma.

- PIS e Cofins: no Presumido, cumulativos (0,65% + 3% sobre a receita, Lei 9.718); no Real, não
  cumulativos (1,65% + 7,6% sobre a receita, menos o crédito das compras e serviços tomados, Leis
  10.637 e 10.833). Acabam em 2027, quando entra a CBS.
- ISS (serviços) e ICMS (mercadorias): pelas alíquotas informadas. No ICMS, a efetiva (já com o
  crédito das entradas); no ISS fixo da sociedade profissional, o valor do mês. Caem um décimo por
  ano de 2029 a 2032 (90%, 80%, 70% e 60%) e acabam em 2033 (EC 132/2023).

IRPJ e CSLL ficam de fora: não mudam com a reforma do consumo.
"""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from hub_rtc.dominio.comparativo import CEM, ZERO, centavos
from hub_rtc.dominio.erros import OperacaoInvalida


class RegimeAtual(StrEnum):
    PRESUMIDO = "presumido"
    REAL = "real"


# PIS e Cofins de hoje, em %.
ALIQUOTAS_PIS_COFINS = {
    RegimeAtual.PRESUMIDO: (Decimal("0.65"), Decimal(3)),
    RegimeAtual.REAL: (Decimal("1.65"), Decimal("7.6")),
}
ULTIMO_ANO_DO_PIS_COFINS = 2026
ULTIMO_ANO_LOCAL_CHEIO = 2028
PRIMEIRO_ANO_SEM_LOCAL = 2033
# Parte do ISS e do ICMS que continua em cada ano da transição.
FATOR_LOCAL_NA_TRANSICAO = {
    2029: Decimal("0.9"),
    2030: Decimal("0.8"),
    2031: Decimal("0.7"),
    2032: Decimal("0.6"),
}


def fator_local(ano: int) -> Decimal:
    """Quanto do ISS e do ICMS de hoje ainda se paga no ano (1 até 2028, 0 a partir de 2033)."""
    if ano <= ULTIMO_ANO_LOCAL_CHEIO:
        return Decimal(1)
    if ano >= PRIMEIRO_ANO_SEM_LOCAL:
        return ZERO
    return FATOR_LOCAL_NA_TRANSICAO[ano]


@dataclass(frozen=True)
class RegimeDeHoje:
    regime: RegimeAtual
    aliquota_iss: Decimal = ZERO
    # ISS fixo da sociedade profissional (R$ no mês): quando informado, substitui a alíquota.
    iss_fixo_mensal: Decimal | None = None
    # ICMS efetivo (%) sobre as vendas de mercadoria, já descontado o crédito das entradas.
    aliquota_icms: Decimal = ZERO

    def __post_init__(self) -> None:
        for nome, valor in (("ISS", self.aliquota_iss), ("ICMS", self.aliquota_icms)):
            if not ZERO <= valor <= CEM:
                raise OperacaoInvalida(f"alíquota de {nome} deve estar entre 0 e 100%")
        if self.iss_fixo_mensal is not None and self.iss_fixo_mensal < 0:
            raise OperacaoInvalida("ISS fixo não pode ser negativo")


@dataclass(frozen=True)
class BasesDoMes:
    """O que os lançamentos do mês dão de base para os tributos de hoje."""

    servicos: Decimal
    mercadorias: Decimal
    # Compras e serviços tomados que dão crédito de PIS e Cofins (só conta no Lucro Real).
    entradas_com_credito: Decimal

    @property
    def receita(self) -> Decimal:
        return self.servicos + self.mercadorias


@dataclass(frozen=True)
class TributosDeHoje:
    pis: Decimal = ZERO
    cofins: Decimal = ZERO
    iss: Decimal = ZERO
    icms: Decimal = ZERO

    @property
    def locais(self) -> Decimal:
        return self.iss + self.icms

    @property
    def total(self) -> Decimal:
        return self.pis + self.cofins + self.locais

    def no_ano(self, ano: int) -> "TributosDeHoje":
        """O que continua no ano: PIS e Cofins até 2026; ISS e ICMS caindo de 2029 a 2032."""
        fator = fator_local(ano)
        federais = ano <= ULTIMO_ANO_DO_PIS_COFINS
        return TributosDeHoje(
            pis=self.pis if federais else ZERO,
            cofins=self.cofins if federais else ZERO,
            iss=centavos(self.iss * fator),
            icms=centavos(self.icms * fator),
        )


def _percentual(base: Decimal, aliquota: Decimal) -> Decimal:
    return centavos(max(base, ZERO) * aliquota / CEM)


def tributos_de_hoje(hoje: RegimeDeHoje, bases: BasesDoMes) -> TributosDeHoje:
    aliquota_pis, aliquota_cofins = ALIQUOTAS_PIS_COFINS[hoje.regime]
    creditos = bases.entradas_com_credito if hoje.regime is RegimeAtual.REAL else ZERO
    # No Real, crédito maior que o débito vira saldo para os meses seguintes, não devolução.
    base_federal = bases.receita - creditos
    iss = (
        hoje.iss_fixo_mensal
        if hoje.iss_fixo_mensal is not None
        else _percentual(bases.servicos, hoje.aliquota_iss)
    )
    return TributosDeHoje(
        pis=_percentual(base_federal, aliquota_pis),
        cofins=_percentual(base_federal, aliquota_cofins),
        iss=iss,
        icms=_percentual(bases.mercadorias, hoje.aliquota_icms),
    )


@dataclass(frozen=True)
class ComparacaoComHoje:
    """Hoje x reforma no ano: IBS e CBS a recolher mais o ISS e o ICMS que ainda restam."""

    hoje: TributosDeHoje
    restantes: TributosDeHoje
    ibs_cbs_a_recolher: Decimal

    @property
    def reforma_total(self) -> Decimal:
        return self.restantes.total + self.ibs_cbs_a_recolher

    @property
    def diferenca(self) -> Decimal:
        return self.reforma_total - self.hoje.total

    @property
    def diferenca_percentual(self) -> Decimal | None:
        if not self.hoje.total:
            return None
        return centavos(self.diferenca / self.hoje.total * CEM)


def comparar_com_hoje(
    hoje: TributosDeHoje, ano: int, ibs_cbs_a_recolher: Decimal
) -> ComparacaoComHoje:
    return ComparacaoComHoje(hoje, hoje.no_ano(ano), ibs_cbs_a_recolher)
