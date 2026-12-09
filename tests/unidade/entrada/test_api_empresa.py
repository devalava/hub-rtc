from fastapi.testclient import TestClient

from hub_rtc.casos_de_uso.consultar_empresa import ConsultarEmpresa
from hub_rtc.dominio.empresa import DadosDaEmpresa, RegimeCadastral
from hub_rtc.dominio.erros import MotorIndisponivel, RegistroNaoEncontrado
from hub_rtc.entrada.api import criar_app
from hub_rtc.entrada.api_empresa import criar_roteador_empresa


class ConsultaFalsa:
    def __init__(self) -> None:
        self.cnpjs: list[str] = []

    def consultar(self, cnpj: str) -> DadosDaEmpresa:
        self.cnpjs.append(cnpj)
        if cnpj == "11222333000181":
            raise RegistroNaoEncontrado("CNPJ não encontrado na base da Receita (BrasilAPI)")
        if cnpj == "11444777000161":
            raise MotorIndisponivel("a BrasilAPI não respondeu")
        return DadosDaEmpresa(
            cnpj, "EMPRESA", "RJ", 3304557, "ATIVA", "Contabilidade", RegimeCadastral.REAL, 2024
        )


def cliente() -> tuple[TestClient, ConsultaFalsa]:
    consulta = ConsultaFalsa()
    roteador = criar_roteador_empresa(ConsultarEmpresa(consulta))
    return TestClient(criar_app([roteador])), consulta


def test_consulta_pelo_cnpj_com_pontos_e_traco() -> None:
    api, consulta = cliente()

    resposta = api.get("/api/empresas/00.000.000-0001-91")

    assert resposta.status_code == 200
    assert consulta.cnpjs == ["00000000000191"]
    corpo = resposta.json()
    assert (corpo["razao_social"], corpo["uf"], corpo["municipio_ibge"]) == (
        "EMPRESA",
        "RJ",
        3304557,
    )
    assert (corpo["regime"], corpo["ano_do_regime"]) == ("real", 2024)
    assert "Lucro Real" in corpo["orientacao"]


def test_cnpj_invalido_e_422_e_nao_consulta() -> None:
    api, consulta = cliente()

    resposta = api.get("/api/empresas/123")

    assert resposta.status_code == 422
    assert "CNPJ inválido" in resposta.json()["erro"]
    assert consulta.cnpjs == []


def test_nao_encontrado_e_404_e_api_fora_e_503() -> None:
    api, _ = cliente()

    assert api.get("/api/empresas/11222333000181").status_code == 404
    assert api.get("/api/empresas/11444777000161").status_code == 503
