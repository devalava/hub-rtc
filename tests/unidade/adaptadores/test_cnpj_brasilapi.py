from typing import Any

import httpx
import pytest

from hub_rtc.adaptadores.cnpj_brasilapi import CnpjBrasilApi
from hub_rtc.dominio.empresa import RegimeCadastral
from hub_rtc.dominio.erros import MotorIndisponivel, OperacaoInvalida, RegistroNaoEncontrado

CNPJ = "00000000000191"
CORPO: dict[str, Any] = {
    "razao_social": "BANCO DO BRASIL SA",
    "uf": "DF",
    "codigo_municipio_ibge": 5300108,
    "descricao_situacao_cadastral": "ATIVA",
    "cnae_fiscal_descricao": "Bancos múltiplos, com carteira comercial",
    "opcao_pelo_simples": False,
    "opcao_pelo_mei": False,
    "regime_tributario": [
        {"ano": 2016, "forma_de_tributacao": "LUCRO REAL"},
        {"ano": 2017, "forma_de_tributacao": "LUCRO PRESUMIDO"},
    ],
}


def consulta(
    status: int = 200, corpo: object = CORPO, capturadas: list[httpx.Request] | None = None
) -> CnpjBrasilApi:
    def responder(requisicao: httpx.Request) -> httpx.Response:
        if capturadas is not None:
            capturadas.append(requisicao)
        return httpx.Response(status, json=corpo)

    cliente = httpx.Client(base_url="http://api", transport=httpx.MockTransport(responder))
    return CnpjBrasilApi(cliente)


def test_consulta_so_o_cnpj_e_devolve_os_dados() -> None:
    capturadas: list[httpx.Request] = []

    empresa = consulta(capturadas=capturadas).consultar("00.000.000/0001-91")

    assert [str(r.url) for r in capturadas] == [f"http://api/api/cnpj/v1/{CNPJ}"]
    assert capturadas[0].content == b""
    assert (empresa.cnpj, empresa.razao_social, empresa.uf) == (CNPJ, "BANCO DO BRASIL SA", "DF")
    assert empresa.municipio_ibge == 5300108
    assert (empresa.regime, empresa.ano_do_regime) == (RegimeCadastral.PRESUMIDO, 2017)
    assert empresa.situacao == "ATIVA"


def test_campos_ausentes_viram_nulos_e_o_regime_nao_e_informado() -> None:
    empresa = consulta(corpo={"razao_social": "  ", "regime_tributario": None}).consultar(CNPJ)

    assert empresa.razao_social == CNPJ
    assert (empresa.uf, empresa.municipio_ibge, empresa.cnae_descricao) == (None, None, None)
    assert empresa.regime is RegimeCadastral.NAO_INFORMADO


def test_cnpj_invalido_nem_chega_a_api() -> None:
    capturadas: list[httpx.Request] = []

    with pytest.raises(OperacaoInvalida, match="CNPJ inválido"):
        consulta(capturadas=capturadas).consultar("123")

    assert capturadas == []


def test_404_vira_cnpj_nao_encontrado() -> None:
    with pytest.raises(RegistroNaoEncontrado, match="não encontrado"):
        consulta(404, {"message": "CNPJ não encontrado"}).consultar(CNPJ)


@pytest.mark.parametrize("status", [429, 500, 503])
def test_limite_e_falha_da_api_viram_indisponivel(status: int) -> None:
    with pytest.raises(MotorIndisponivel, match="BrasilAPI"):
        consulta(status, {}).consultar(CNPJ)


def test_resposta_inesperada_e_rede_fora_do_ar() -> None:
    with pytest.raises(MotorIndisponivel, match="inesperada"):
        consulta(corpo=[1, 2]).consultar(CNPJ)

    def cair(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("sem rede")

    sem_rede = CnpjBrasilApi(httpx.Client(transport=httpx.MockTransport(cair)))
    with pytest.raises(MotorIndisponivel, match="BrasilAPI"):
        sem_rede.consultar(CNPJ)
