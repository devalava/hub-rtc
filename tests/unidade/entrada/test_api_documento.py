import base64

from fastapi.testclient import TestClient

from hub_rtc.casos_de_uso.ler_documento_fiscal import LerDocumentoFiscal
from hub_rtc.entrada.api import criar_app
from hub_rtc.entrada.api_documento import criar_roteador_documento
from tests.unidade.dominio.test_documento_fiscal import EMPRESA, abrasf_1x, nfe, nfse


def cliente() -> TestClient:
    return TestClient(criar_app([criar_roteador_documento(LerDocumentoFiscal())]))


def enviar(xml: bytes, cnpj: str = EMPRESA, cru: str | None = None) -> object:
    corpo = {"cnpj": cnpj, "xml_base64": cru if cru is not None else base64.b64encode(xml).decode()}
    return cliente().post("/api/documentos/xml", json=corpo)


def test_le_a_nfse_e_devolve_os_lancamentos_propostos() -> None:
    resposta = enviar(nfse())

    assert resposta.status_code == 200  # type: ignore[attr-defined]
    assert resposta.json()["recusadas"] == []  # type: ignore[attr-defined]
    (corpo,) = resposta.json()["documentos"]  # type: ignore[attr-defined]
    assert (corpo["tipo_documento"], corpo["numero"], corpo["competencia"]) == (
        "NFS-e",
        "10",
        "2026-07",
    )
    assert corpo["chave"] == "NFS3550308226"
    assert corpo["lancamentos"] == [
        {
            "tipo": "prestado",
            "valor": "250.50",
            "descricao": "NFS-e nº 10 · TOMADOR LTDA · Consultoria contábil",
            "classificacao_tributaria": "000001",
            "fornecedor_do_simples": False,
            "mercadoria": False,
        }
    ]


def test_le_a_nfe_com_acentos_e_aceita_cnpj_com_pontuacao() -> None:
    resposta = enviar(nfe(), cnpj="11.222.333/0001-81")

    assert resposta.status_code == 200  # type: ignore[attr-defined]
    documento = resposta.json()["documentos"][0]  # type: ignore[attr-defined]
    assert documento["lancamentos"][0]["mercadoria"] is True


def test_recusas_viram_422_com_mensagem() -> None:
    terceiro = enviar(nfse(), cnpj="00000000000191")
    cnpj_ruim = enviar(nfse(), cnpj="123")
    desconhecido = enviar(b"<CompNfse/>")
    base64_ruim = enviar(b"", cru="isto não é base64!!")

    assert [r.status_code for r in (terceiro, cnpj_ruim, desconhecido, base64_ruim)] == [422] * 4  # type: ignore[attr-defined]
    assert "nem tomadora" in terceiro.json()["erro"]  # type: ignore[attr-defined]
    assert "CNPJ inválido" in cnpj_ruim.json()["erro"]  # type: ignore[attr-defined]
    assert "não reconhecido" in desconhecido.json()["erro"]  # type: ignore[attr-defined]
    assert "base64" in base64_ruim.json()["erro"]  # type: ignore[attr-defined]


def test_arquivo_abrasf_com_varias_notas_devolve_lidas_e_recusadas() -> None:
    lista = (
        "<ListaNfse>"
        + abrasf_1x("1")
        + abrasf_1x("2", prestador="11444777000161", tomador="00000000000191")
        + "</ListaNfse>"
    )

    resposta = enviar(lista.encode())

    assert resposta.status_code == 200  # type: ignore[attr-defined]
    corpo = resposta.json()  # type: ignore[attr-defined]
    assert [d["numero"] for d in corpo["documentos"]] == ["1"]
    assert len(corpo["recusadas"]) == 1
    assert "nº 2" in corpo["recusadas"][0]
