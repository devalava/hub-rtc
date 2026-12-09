import pytest

from hub_rtc.dominio.empresa import (
    DadosDaEmpresa,
    RegimeCadastral,
    normalizar_cnpj,
    regime_cadastral,
)
from hub_rtc.dominio.erros import OperacaoInvalida


@pytest.mark.parametrize(
    ("digitado", "esperado"),
    [
        ("00.000.000/0001-91", "00000000000191"),
        (" 00000000000191 ", "00000000000191"),
        # Exemplo oficial de CNPJ alfanumérico (IN RFB 2.229/2024).
        ("12.abc.345/01de-35", "12ABC34501DE35"),
    ],
)
def test_normaliza_e_confere_o_digito_verificador(digitado: str, esperado: str) -> None:
    assert normalizar_cnpj(digitado) == esperado


@pytest.mark.parametrize(
    "digitado",
    [
        "",
        "123",
        "00000000000192",
        "11111111111111",
        "12ABC34501DE36",
        "12ABC34501DEAB",
        "0000000000019",
    ],
)
def test_recusa_cnpj_invalido(digitado: str) -> None:
    with pytest.raises(OperacaoInvalida, match="CNPJ inválido"):
        normalizar_cnpj(digitado)


def test_mei_e_simples_vencem_a_forma_de_tributacao() -> None:
    formas = [(2024, "LUCRO REAL")]

    assert regime_cadastral(True, True, formas) == (RegimeCadastral.MEI, None)
    assert regime_cadastral(True, False, formas) == (RegimeCadastral.SIMPLES, None)


def test_usa_a_forma_do_ultimo_ano_informado() -> None:
    formas = [(2022, "LUCRO PRESUMIDO"), (2024, "LUCRO REAL"), (2023, "LUCRO PRESUMIDO")]

    assert regime_cadastral(False, False, formas) == (RegimeCadastral.REAL, 2024)


def test_no_mesmo_ano_vale_a_ultima_da_lista() -> None:
    formas = [(2024, "LUCRO REAL"), (2024, "LUCRO PRESUMIDO")]

    assert regime_cadastral(None, None, formas) == (RegimeCadastral.PRESUMIDO, 2024)


def test_outras_formas_e_ausencia_de_informacao() -> None:
    assert regime_cadastral(False, False, [(2024, "LUCRO ARBITRADO")]) == (
        RegimeCadastral.OUTRO,
        2024,
    )
    assert regime_cadastral(None, None, []) == (RegimeCadastral.NAO_INFORMADO, None)


def empresa(regime: RegimeCadastral, ano: int | None = None) -> DadosDaEmpresa:
    return DadosDaEmpresa("00000000000191", "X", None, None, None, None, regime, ano)


def test_orientacao_de_cada_regime() -> None:
    assert "Comparativo" in empresa(RegimeCadastral.SIMPLES).orientacao
    assert "MEI" in empresa(RegimeCadastral.MEI).orientacao
    assert "Lucro Real" in empresa(RegimeCadastral.REAL, 2024).orientacao
    assert "2024" in empresa(RegimeCadastral.PRESUMIDO, 2024).orientacao
    assert "escolha o regime à mão" in empresa(RegimeCadastral.OUTRO, 2024).orientacao
    assert "não informa" in empresa(RegimeCadastral.NAO_INFORMADO).orientacao
