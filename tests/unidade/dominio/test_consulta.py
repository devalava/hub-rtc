import pytest

from hub_rtc.dominio.consulta import normalizar_nbs, normalizar_ncm
from hub_rtc.dominio.erros import OperacaoInvalida


@pytest.mark.parametrize(
    ("digitado", "esperado"),
    [("6109.10.00", "61091000"), (" 61091000 ", "61091000"), ("6109", "6109")],
)
def test_ncm_aceita_pontos_e_o_comeco_do_codigo(digitado: str, esperado: str) -> None:
    assert normalizar_ncm(digitado) == esperado


@pytest.mark.parametrize("digitado", ["", "61", "610910001", "abc"])
def test_ncm_fora_de_4_a_8_digitos_e_recusada(digitado: str) -> None:
    with pytest.raises(OperacaoInvalida, match="NCM"):
        normalizar_ncm(digitado)


def test_nbs_aceita_pontos() -> None:
    assert normalizar_nbs("1.1506.90.00") == "115069000"


@pytest.mark.parametrize("digitado", ["", "11506900", "1150690000"])
def test_nbs_precisa_de_9_digitos(digitado: str) -> None:
    with pytest.raises(OperacaoInvalida, match="NBS"):
        normalizar_nbs(digitado)
