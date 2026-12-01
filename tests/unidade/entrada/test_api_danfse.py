import httpx
import pytest
from fastapi.testclient import TestClient

from hub_rtc.dominio.danfse import TAMANHO_MAXIMO_XML, PedidoDanfse, SituacaoNota
from hub_rtc.dominio.erros import MotorIndisponivel, MotorRejeitouOperacao
from hub_rtc.entrada.api import criar_app
from hub_rtc.entrada.api_danfse import criar_roteador_danfse

XML = "<NFSe><nome>Serviço ç</nome></NFSe>".encode()


class CasoDeUsoFalso:
    def __init__(self, falha: Exception | None = None) -> None:
        self.falha = falha
        self.recebido: PedidoDanfse | None = None

    def executar(self, pedido: PedidoDanfse) -> bytes:
        self.recebido = pedido
        if self.falha:
            raise self.falha
        return b"%PDF-1.7 falso"


def cliente(caso_de_uso: CasoDeUsoFalso) -> TestClient:
    return TestClient(criar_app([criar_roteador_danfse(caso_de_uso)]))


def enviar(http: TestClient, xml: bytes = XML, **parametros: str | int) -> httpx.Response:
    resposta: httpx.Response = http.post(
        "/api/danfse", content=xml, params=parametros, headers={"Content-Type": "application/xml"}
    )
    return resposta


def test_devolve_o_pdf_para_baixar() -> None:
    caso = CasoDeUsoFalso()

    resposta = enviar(cliente(caso))

    assert resposta.status_code == 200
    assert resposta.content == b"%PDF-1.7 falso"
    assert resposta.headers["Content-Type"] == "application/pdf"
    assert 'filename="danfse.pdf"' in resposta.headers["Content-Disposition"]


def test_passa_o_xml_inteiro_e_os_padroes_ao_caso_de_uso() -> None:
    caso = CasoDeUsoFalso()

    enviar(cliente(caso))

    assert caso.recebido == PedidoDanfse(XML, SituacaoNota.VALIDA, canhoto=True)


def test_passa_a_situacao_e_o_canhoto() -> None:
    caso = CasoDeUsoFalso()

    enviar(cliente(caso), situacao=2, canhoto="false")

    assert caso.recebido == PedidoDanfse(XML, SituacaoNota.CANCELADA, canhoto=False)


@pytest.mark.parametrize("situacao", [3, -1, "x"])
def test_situacao_fora_de_0_a_2_e_recusada(situacao: str | int) -> None:
    caso = CasoDeUsoFalso()

    resposta = enviar(cliente(caso), situacao=situacao)

    assert resposta.status_code == 422
    assert caso.recebido is None


def test_xml_vazio_devolve_422_com_o_motivo() -> None:
    resposta = enviar(cliente(CasoDeUsoFalso()), xml=b"  ")

    assert resposta.status_code == 422
    assert resposta.json() == {"erro": "Informe o XML da NFS-e."}


def test_xml_acima_de_5_mb_e_recusado_sem_chamar_o_motor() -> None:
    caso = CasoDeUsoFalso()

    resposta = enviar(cliente(caso), xml=b"a" * (TAMANHO_MAXIMO_XML + 1))

    assert resposta.status_code == 422
    assert "5 MB" in resposta.json()["erro"]
    assert caso.recebido is None


def test_recusa_do_motor_devolve_422_com_a_mensagem_dele() -> None:
    caso = CasoDeUsoFalso(MotorRejeitouOperacao("infNFSe Id is empty"))

    resposta = enviar(cliente(caso))

    assert resposta.status_code == 422
    assert resposta.json() == {"erro": "infNFSe Id is empty"}


def test_motor_fora_do_ar_devolve_503() -> None:
    resposta = enviar(cliente(CasoDeUsoFalso(MotorIndisponivel("o motor não respondeu"))))

    assert resposta.status_code == 503
