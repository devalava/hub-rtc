"""Simples Nacional a partir de 2027: Anexos I a V da LC 123 na redação da LC 214/2025
(art. 519 e Anexos XVIII a XXII; vigência no art. 544, III), com as tabelas da LC 227/2026
nos Anexos III e IV.

As tabelas de 2029 a 2033 saem das de hoje por uma regra, conferida célula a célula com a lei:
a CBS fica com o que era de PIS e Cofins, o ICMS e o ISS caem para 90%, 80%, 70% e 60% e o IBS
fica com o que eles deixam. Em 2027 e 2028 a regra não basta: o IBS de teste sai da parte da CBS
e a 6ª faixa tem alíquota nominal e partilha próprias.
"""

from decimal import Decimal

from hub_rtc.dominio.simples_lc123 import (
    ANEXOS,
    CBS,
    CEM,
    COFINS,
    CPP,
    CSLL,
    IBS,
    ICMS,
    IPI,
    IRPJ,
    ISS,
    PIS,
    TETO_DO_ISS,
    Enquadramento,
    Faixa,
    enquadrar,
)

PRIMEIRO_ANO_DA_REFORMA = 2027
# Transição do ISS e do ICMS: parte que ainda se paga em cada ano.
ULTIMO_ANO_LOCAL_CHEIO = 2028
PRIMEIRO_ANO_SEM_LOCAL = 2033
FATOR_LOCAL_NA_TRANSICAO = {
    2029: Decimal("0.9"),
    2030: Decimal("0.8"),
    2031: Decimal("0.7"),
    2032: Decimal("0.6"),
}
SEXTA_FAIXA = 6

# 2027 e 2028, faixas 1 a 5: quanto da partilha é o IBS de teste, tirado da parte da CBS.
IBS_DE_TESTE = {
    anexo: tuple(Decimal(p) for p in partilhas.split())
    for anexo, partilhas in {
        "I": "0.17 0.17 0.17 0.17 0.17",
        "II": "0.15 0.15 0.15 0.15 0.15",
        "III": "0.17 0.19 0.19 0.19 0.17",
        "IV": "0.24 0.27 0.26 0.25 0.24",
        "V": "0.19 0.19 0.20 0.21 0.19",
    }.items()
}


def _sexta(aliquota: str, deducao: str, partilha: str) -> Faixa:
    colunas = (IRPJ, CSLL, CBS, CPP, IPI)
    valores = {t: Decimal(p) for t, p in zip(colunas, partilha.split(), strict=True) if p != "0"}
    return Faixa(Decimal(4_800_000), Decimal(aliquota), Decimal(deducao), valores)


SEXTA_FAIXA_DE_2027 = {
    "I": _sexta("18.90", "378000", "13.58 10.06 34.02 42.34 0"),
    "II": _sexta("29.90", "720000", "8.53 7.53 25.22 23.59 35.13"),
    "III": _sexta("32.90", "648000", "35.09 15.04 19.29 30.58 0"),
    "IV": _sexta("32.90", "828000", "53.71 21.59 24.70 0 0"),
    "V": _sexta("30.40", "540000", "35.10 15.54 19.78 29.58 0"),
}


def fator_local(ano: int) -> Decimal:
    """Quanto do ISS e do ICMS de hoje ainda se paga no ano (1 até 2028, 0 a partir de 2033)."""
    if ano <= ULTIMO_ANO_LOCAL_CHEIO:
        return Decimal(1)
    if ano >= PRIMEIRO_ANO_SEM_LOCAL:
        return Decimal(0)
    return FATOR_LOCAL_NA_TRANSICAO[ano]


def _faixa_do_ano(anexo: str, numero: int, ano: int) -> Faixa:
    if numero == SEXTA_FAIXA and ano <= ULTIMO_ANO_LOCAL_CHEIO:
        return SEXTA_FAIXA_DE_2027[anexo]
    return ANEXOS[anexo][numero - 1]


def _ibs_de_teste(anexo: str, numero: int, ano: int) -> Decimal:
    if numero == SEXTA_FAIXA or ano > ULTIMO_ANO_LOCAL_CHEIO:
        return Decimal(0)
    return IBS_DE_TESTE[anexo][numero - 1]


def partilha_do_ano(anexo: str, numero: int, ano: int) -> dict[str, Decimal]:
    """Percentual de cada tributo dentro do DAS, como na tabela do ano."""
    hoje = _faixa_do_ano(anexo, numero, ano).partilha
    nova = {t: p for t, p in hoje.items() if t not in (PIS, COFINS, ICMS, ISS)}
    teste = _ibs_de_teste(anexo, numero, ano)
    nova[CBS] = sum((hoje.get(t, Decimal(0)) for t in (CBS, PIS, COFINS)), Decimal(0)) - teste
    fator = fator_local(ano)
    locais = {t: hoje[t] for t in (ICMS, ISS) if t in hoje}
    nova.update({t: p * fator for t, p in locais.items()})
    nova[IBS] = teste + sum((p * (1 - fator) for p in locais.values()), Decimal(0))
    return {t: p for t, p in nova.items() if p}


def _limitar_iss(por_tributo: dict[str, Decimal], teto: Decimal) -> dict[str, Decimal]:
    """O ISS não passa do teto do ano (5% até 2028, depois 4,5% a 3%); o excesso vai para os
    outros tributos da faixa, IBS incluído, na proporção deles."""
    iss = por_tributo.get(ISS, Decimal(0))
    if iss <= teto:
        return por_tributo
    outros = {t: p for t, p in por_tributo.items() if t != ISS}
    soma = sum(outros.values(), Decimal(0))
    return {**{t: p + (iss - teto) * p / soma for t, p in outros.items()}, ISS: teto}


def enquadrar_na_reforma(anexo: str, rbt12: Decimal, ano: int) -> Enquadramento:
    """O DAS do ano (2027 em diante), com CBS e IBS dentro dele, em % da receita."""
    numero = enquadrar(anexo, rbt12).faixa
    faixa = _faixa_do_ano(anexo, numero, ano)
    efetiva = (rbt12 * faixa.aliquota / CEM - faixa.deducao) / rbt12 * CEM
    por_tributo = {t: efetiva * p / CEM for t, p in partilha_do_ano(anexo, numero, ano).items()}
    return Enquadramento(
        anexo=anexo,
        faixa=numero,
        aliquota_nominal=faixa.aliquota,
        deducao=faixa.deducao,
        aliquota_efetiva=efetiva,
        por_tributo=_limitar_iss(por_tributo, TETO_DO_ISS * fator_local(ano)),
    )
