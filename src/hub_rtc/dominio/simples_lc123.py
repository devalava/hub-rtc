"""Tabelas do Simples Nacional (LC 123/2006, Anexos I a V, redação da LC 155/2016).

Da receita bruta dos últimos 12 meses (RBT12) saem a faixa, a alíquota efetiva e a partilha
do DAS entre os tributos. Nenhum motor da Receita calcula isso: os motores recebem a alíquota
efetiva pronta. Por isso as tabelas ficam aqui, conferidas por testes.
"""

from dataclasses import dataclass
from decimal import Decimal

from hub_rtc.dominio.erros import OperacaoInvalida

IRPJ, CSLL, CPP, IPI, PIS, COFINS, ICMS, ISS = (
    "irpj",
    "csll",
    "cpp",
    "ipi",
    "pis",
    "cofins",
    "icms",
    "iss",
)
CBS, IBS = "cbs", "ibs"
# Ordem de exibição dos tributos do DAS, de hoje e da reforma.
TRIBUTOS_DO_DAS = (IRPJ, CSLL, CPP, IPI, PIS, COFINS, ICMS, ISS, CBS, IBS)

LIMITE_DO_SIMPLES = Decimal(4_800_000)
# Acima do sublimite o ICMS e o ISS saem do DAS (a 6ª faixa não tem partilha para eles).
SUBLIMITE = Decimal(3_600_000)
# Anexos III a V: o ISS efetivo não passa de 5%; o excesso vai, na proporção, aos federais.
TETO_DO_ISS = Decimal(5)
CEM = Decimal(100)


@dataclass(frozen=True)
class Faixa:
    limite: Decimal
    aliquota: Decimal
    deducao: Decimal
    partilha: dict[str, Decimal]


def _faixa(limite_aliquota_deducao: str, colunas: tuple[str, ...], partilha: str) -> Faixa:
    """Uma linha da tabela, em texto (sem erro de ponto flutuante): "limite alíquota dedução"
    e a partilha em %, na ordem das colunas do anexo. Partilha "0" = tributo fora do DAS."""
    limite, aliquota, deducao = (Decimal(v) for v in limite_aliquota_deducao.split())
    percentuais = zip(colunas, partilha.split(), strict=True)
    return Faixa(limite, aliquota, deducao, {t: Decimal(p) for t, p in percentuais if p != "0"})


_I = (IRPJ, CSLL, COFINS, PIS, CPP, ICMS)
_II = (IRPJ, CSLL, COFINS, PIS, CPP, IPI, ICMS)
_III = (IRPJ, CSLL, COFINS, PIS, CPP, ISS)
_IV = (IRPJ, CSLL, COFINS, PIS, ISS)  # sem CPP: no Anexo IV ela é paga fora do DAS
_V = (IRPJ, CSLL, COFINS, PIS, CPP, ISS)

ANEXOS: dict[str, tuple[Faixa, ...]] = {
    "I": (
        _faixa("180000 4.00 0", _I, "5.50 3.50 12.74 2.76 41.50 34.00"),
        _faixa("360000 7.30 5940", _I, "5.50 3.50 12.74 2.76 41.50 34.00"),
        _faixa("720000 9.50 13860", _I, "5.50 3.50 12.74 2.76 42.00 33.50"),
        _faixa("1800000 10.70 22500", _I, "5.50 3.50 12.74 2.76 42.00 33.50"),
        _faixa("3600000 14.30 87300", _I, "5.50 3.50 12.74 2.76 42.00 33.50"),
        _faixa("4800000 19.00 378000", _I, "13.50 10.00 28.27 6.13 42.10 0"),
    ),
    "II": (
        _faixa("180000 4.50 0", _II, "5.50 3.50 11.51 2.49 37.50 7.50 32.00"),
        _faixa("360000 7.80 5940", _II, "5.50 3.50 11.51 2.49 37.50 7.50 32.00"),
        _faixa("720000 10.00 13860", _II, "5.50 3.50 11.51 2.49 37.50 7.50 32.00"),
        _faixa("1800000 11.20 22500", _II, "5.50 3.50 11.51 2.49 37.50 7.50 32.00"),
        _faixa("3600000 14.70 85500", _II, "5.50 3.50 11.51 2.49 37.50 7.50 32.00"),
        _faixa("4800000 30.00 720000", _II, "8.50 7.50 20.96 4.54 23.50 35.00 0"),
    ),
    "III": (
        _faixa("180000 6.00 0", _III, "4.00 3.50 12.82 2.78 43.40 33.50"),
        _faixa("360000 11.20 9360", _III, "4.00 3.50 14.05 3.05 43.40 32.00"),
        _faixa("720000 13.50 17640", _III, "4.00 3.50 13.64 2.96 43.40 32.50"),
        _faixa("1800000 16.00 35640", _III, "4.00 3.50 13.64 2.96 43.40 32.50"),
        _faixa("3600000 21.00 125640", _III, "4.00 3.50 12.82 2.78 43.40 33.50"),
        _faixa("4800000 33.00 648000", _III, "35.00 15.00 16.03 3.47 30.50 0"),
    ),
    "IV": (
        _faixa("180000 4.50 0", _IV, "18.80 15.20 17.67 3.83 44.50"),
        _faixa("360000 9.00 8100", _IV, "19.80 15.20 20.55 4.45 40.00"),
        _faixa("720000 10.20 12420", _IV, "20.80 15.20 19.73 4.27 40.00"),
        _faixa("1800000 14.00 39780", _IV, "17.80 19.20 18.90 4.10 40.00"),
        _faixa("3600000 22.00 183780", _IV, "18.80 19.20 18.08 3.92 40.00"),
        _faixa("4800000 33.00 828000", _IV, "53.50 21.50 20.55 4.45 0"),
    ),
    "V": (
        _faixa("180000 15.50 0", _V, "25.00 15.00 14.10 3.05 28.85 14.00"),
        _faixa("360000 18.00 4500", _V, "23.00 15.00 14.10 3.05 27.85 17.00"),
        _faixa("720000 19.50 9900", _V, "24.00 15.00 14.92 3.23 23.85 19.00"),
        _faixa("1800000 20.50 17100", _V, "21.00 15.00 15.74 3.41 23.85 21.00"),
        _faixa("3600000 23.00 62100", _V, "23.00 12.50 14.10 3.05 23.85 23.50"),
        _faixa("4800000 30.50 540000", _V, "35.00 15.50 16.44 3.56 29.50 0"),
    ),
}


@dataclass(frozen=True)
class Enquadramento:
    """Onde a empresa cai no anexo e quanto cada tributo leva da receita, em %."""

    anexo: str
    faixa: int
    aliquota_nominal: Decimal
    deducao: Decimal
    aliquota_efetiva: Decimal
    por_tributo: dict[str, Decimal]


def _encontrar_faixa(faixas: tuple[Faixa, ...], rbt12: Decimal) -> tuple[int, Faixa]:
    for numero, faixa in enumerate(faixas, start=1):
        if rbt12 <= faixa.limite:
            return numero, faixa
    raise OperacaoInvalida("receita bruta dos últimos 12 meses acima do limite do Simples")


def _limitar_iss(por_tributo: dict[str, Decimal], efetiva: Decimal) -> dict[str, Decimal]:
    """ISS efetivo acima de 5%: fica em 5% e o resto vai aos federais, na proporção deles."""
    if por_tributo.get(ISS, Decimal(0)) <= TETO_DO_ISS:
        return por_tributo
    federais = {t: p for t, p in por_tributo.items() if t != ISS}
    soma_federais = sum(federais.values(), Decimal(0))
    restante = efetiva - TETO_DO_ISS
    limitado = {t: restante * p / soma_federais for t, p in federais.items()}
    return {**limitado, ISS: TETO_DO_ISS}


def enquadrar(anexo: str, rbt12: Decimal) -> Enquadramento:
    """Faixa, alíquota efetiva e partilha (em % da receita) para a RBT12 informada."""
    if anexo not in ANEXOS:
        raise OperacaoInvalida(f"anexo do Simples deve ser I, II, III, IV ou V, recebido '{anexo}'")
    if rbt12 <= 0:
        raise OperacaoInvalida("receita bruta dos últimos 12 meses deve ser maior que zero")
    numero, faixa = _encontrar_faixa(ANEXOS[anexo], rbt12)
    efetiva = (rbt12 * faixa.aliquota / CEM - faixa.deducao) / rbt12 * CEM
    por_tributo = {t: efetiva * p / CEM for t, p in faixa.partilha.items()}
    return Enquadramento(
        anexo=anexo,
        faixa=numero,
        aliquota_nominal=faixa.aliquota,
        deducao=faixa.deducao,
        aliquota_efetiva=efetiva,
        por_tributo=_limitar_iss(por_tributo, efetiva),
    )
