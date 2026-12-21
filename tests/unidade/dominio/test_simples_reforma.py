"""Tabelas da LC 214 (Anexos XVIII a XXII). Os números esperados são os impressos na lei."""

from decimal import Decimal

import pytest

from hub_rtc.dominio.simples_lc123 import ANEXOS, CBS, IBS, ICMS, IRPJ, ISS, enquadrar
from hub_rtc.dominio.simples_reforma import enquadrar_na_reforma, partilha_do_ano

D = Decimal
ANOS = (2027, 2028, 2029, 2030, 2031, 2032, 2033)


@pytest.mark.parametrize("anexo", list(ANEXOS))
def test_cada_linha_das_tabelas_soma_cem(anexo: str) -> None:
    for ano in ANOS:
        for faixa in range(1, 7):
            assert sum(partilha_do_ano(anexo, faixa, ano).values()) == D(100), (ano, faixa)


@pytest.mark.parametrize(
    "celula",
    [
        ("I", 1, 2027, CBS, "15.33"),
        ("I", 1, 2027, IBS, "0.17"),
        ("II", 3, 2028, CBS, "13.85"),
        ("III", 2, 2027, CBS, "16.91"),
        ("IV", 2, 2027, IBS, "0.27"),
        ("V", 4, 2027, CBS, "18.94"),
        ("I", 6, 2027, CBS, "34.02"),
        ("II", 6, 2028, "ipi", "35.13"),
        ("I", 1, 2029, ICMS, "30.60"),
        ("I", 1, 2029, IBS, "3.40"),
        ("IV", 1, 2031, ISS, "31.15"),
        ("V", 5, 2032, IBS, "9.40"),
        ("III", 1, 2033, IBS, "33.50"),
    ],
)
def test_celulas_da_lei(celula: tuple[str, int, int, str, str]) -> None:
    anexo, faixa, ano, tributo, esperado = celula

    assert partilha_do_ano(anexo, faixa, ano)[tributo] == D(esperado)


@pytest.mark.parametrize(
    "nota",
    [
        # Notas da 5ª faixa: tributo = (efetiva - teto) x multiplicador impresso na lei.
        ("III", 2027, "5", "6.02", "0.26"),
        ("III", 2029, "4.5", "5.73", "4.80"),
        ("III", 2032, "3", "5.01", "16.77"),
        ("IV", 2027, "5", "31.33", "0.40"),
        ("IV", 2031, "3.5", "26.11", "16.67"),
    ],
)
def test_iss_no_teto_do_ano(nota: tuple[str, int, str, str, str]) -> None:
    anexo, ano, teto, irpj, ibs = nota
    das = enquadrar_na_reforma(anexo, D(3_600_000), ano)
    acima = das.aliquota_efetiva - D(teto)

    assert das.por_tributo[ISS] == D(teto)
    assert float(das.por_tributo[IRPJ] / acima * 100) == pytest.approx(float(irpj), abs=0.01)
    assert float(das.por_tributo[IBS] / acima * 100) == pytest.approx(float(ibs), abs=0.01)


def test_sexta_faixa_tem_aliquota_propria_so_em_2027_e_2028() -> None:
    rbt12 = D(4_000_000)

    assert enquadrar_na_reforma("I", rbt12, 2027).aliquota_nominal == D("18.90")
    assert enquadrar_na_reforma("I", rbt12, 2029).aliquota_nominal == D("19.00")
    assert enquadrar("I", rbt12).aliquota_nominal == D("19.00")
