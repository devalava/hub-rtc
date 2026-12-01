import httpx
import pytest

from hub_rtc.adaptadores.gerador_danfse_http import GeradorDanfseHttp
from hub_rtc.dominio.danfse import PedidoDanfse, SituacaoNota
from hub_rtc.dominio.erros import MotorIndisponivel, MotorRejeitouOperacao

XML = "<NFSe><nome>Serviço ç</nome></NFSe>".encode()
PDF = b"%PDF-1.7 conteudo"


def gerador(
    status: int = 200, corpo: bytes = PDF, capturadas: list[httpx.Request] | None = None
) -> GeradorDanfseHttp:
    def responder(requisicao: httpx.Request) -> httpx.Response:
        if capturadas is not None:
            capturadas.append(requisicao)
        return httpx.Response(status, content=corpo)

    cliente = httpx.Client(base_url="http://motor", transport=httpx.MockTransport(responder))
    return GeradorDanfseHttp(cliente)


def test_envia_o_xml_sem_alterar_e_devolve_o_pdf() -> None:
    capturadas: list[httpx.Request] = []

    pdf = gerador(capturadas=capturadas).gerar(PedidoDanfse(XML))

    assert pdf == PDF
    enviada = capturadas[0]
    assert (enviada.method, enviada.url.path) == ("POST", "/api/danfse")
    assert enviada.content == XML
    assert enviada.headers["Content-Type"] == "application/xml"


def test_manda_a_situacao_e_o_canhoto_como_o_motor_espera() -> None:
    capturadas: list[httpx.Request] = []

    gerador(capturadas=capturadas).gerar(PedidoDanfse(XML, SituacaoNota.CANCELADA, canhoto=False))

    assert dict(capturadas[0].url.params) == {"stc": "2", "canhoto": "false"}


def test_padrao_pede_nota_valida_com_canhoto() -> None:
    capturadas: list[httpx.Request] = []

    gerador(capturadas=capturadas).gerar(PedidoDanfse(XML))

    assert dict(capturadas[0].url.params) == {"stc": "0", "canhoto": "true"}


def test_recusa_do_motor_traz_a_mensagem_dele() -> None:
    corpo = b'{"sucesso":false,"mensagem":"infNFSe Id is empty"}'

    with pytest.raises(MotorRejeitouOperacao, match="infNFSe Id is empty"):
        gerador(400, corpo).gerar(PedidoDanfse(XML))


def test_erro_do_servidor_vira_indisponivel() -> None:
    with pytest.raises(MotorIndisponivel, match="HTTP 500"):
        gerador(500, b"erro").gerar(PedidoDanfse(XML))


def test_resposta_que_nao_e_pdf_vira_indisponivel() -> None:
    with pytest.raises(MotorIndisponivel, match="não é um PDF"):
        gerador(200, b"<html>").gerar(PedidoDanfse(XML))


def test_motor_fora_do_ar_vira_indisponivel_com_o_nome() -> None:
    def derrubar(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("recusou")

    cliente = httpx.Client(base_url="http://motor", transport=httpx.MockTransport(derrubar))

    with pytest.raises(MotorIndisponivel, match="Gerador de DANFSe"):
        GeradorDanfseHttp(cliente).gerar(PedidoDanfse(XML))
