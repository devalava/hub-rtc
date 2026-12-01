from datetime import date
from decimal import Decimal
from typing import Any

import httpx
import pytest

from hub_rtc.adaptadores.consulta_regime_regular import ConsultaRegimeRegular
from hub_rtc.dominio.erros import MotorIndisponivel, MotorRejeitouOperacao

DATA = date(2026, 10, 20)


def consulta(
    status: int = 200, corpo: Any = None, capturadas: list[httpx.Request] | None = None
) -> ConsultaRegimeRegular:
    def responder(requisicao: httpx.Request) -> httpx.Response:
        if capturadas is not None:
            capturadas.append(requisicao)
        return httpx.Response(status, json=corpo)

    cliente = httpx.Client(base_url="http://motor", transport=httpx.MockTransport(responder))
    return ConsultaRegimeRegular(cliente)


def test_ncm_junta_os_niveis_sem_repetir_e_tira_o_html() -> None:
    capturadas: list[httpx.Request] = []
    corpo = {
        "capitulo": "Vestuário, de malha.",
        "posicao": "Camisetas (<i>T-shirts</i>) &amp; afins",
        "item": "Camisetas (<i>T-shirts</i>) &amp; afins",
        "subitem": "De algodão",
        "tributadoPeloImpostoSeletivo": False,
    }

    ncm = consulta(corpo=corpo, capturadas=capturadas).ncm("61091000", DATA)

    assert ncm.descricoes == ("Vestuário, de malha.", "Camisetas (T-shirts) & afins", "De algodão")
    assert ncm.tributada_pelo_imposto_seletivo is False
    assert capturadas[0].url.path == "/api/calculadora/dados-abertos/ncm"
    assert dict(capturadas[0].url.params) == {"ncm": "61091000", "data": "2026-10-20"}


def test_ncm_do_imposto_seletivo_vem_marcada() -> None:
    corpo = {"capitulo": "Bebidas", "tributadoPeloImpostoSeletivo": True}

    assert consulta(corpo=corpo).ncm("22021000", DATA).tributada_pelo_imposto_seletivo is True


def test_nbs_consulta_o_endereco_da_nbs() -> None:
    capturadas: list[httpx.Request] = []
    corpo = {"capitulo": "Serviços de hospedagem", "item": "Hospedagem em TI"}

    nbs = consulta(corpo=corpo, capturadas=capturadas).nbs("115069000", DATA)

    assert nbs.descricoes == ("Serviços de hospedagem", "Hospedagem em TI")
    assert capturadas[0].url.path == "/api/calculadora/dados-abertos/nbs"
    assert capturadas[0].url.params["nbs"] == "115069000"


def test_classificacoes_aceitas_numa_nbs() -> None:
    capturadas: list[httpx.Request] = []

    motor = consulta(corpo=["000001", "200001"], capturadas=capturadas)
    resultado = motor.codigos_de_classificacao_da_nbs("115069000", DATA)

    assert resultado == ("000001", "200001")
    assert capturadas[0].url.path == "/api/calculadora/dados-abertos/classificacoes-tributarias/nbs"


def test_classificacao_traz_tratamento_e_reducoes() -> None:
    capturadas: list[httpx.Request] = []
    corpo = {
        "codigo": "200032",
        "descricao": "Medicamentos",
        "descricaoTratamentoTributario": "Alíquota reduzida em 60%",
        "nomenclatura": "NCM",
        "percentualReducaoCbs": 60.0,
        "percentualReducaoIbsUf": 60.0,
        "percentualReducaoIbsMun": 60.0,
    }

    detalhe = consulta(corpo=corpo, capturadas=capturadas).classificacao("200032", DATA)

    assert detalhe.tratamento == "Alíquota reduzida em 60%"
    assert (detalhe.reducao_cbs, detalhe.reducao_ibs_uf) == (Decimal("60.0"), Decimal("60.0"))
    assert capturadas[0].url.path.endswith("/classificacoes-tributarias/cbs-ibs/class-trib/200032")


def test_classificacao_sem_reducao_vem_com_zero() -> None:
    corpo = {"codigo": "000001", "descricao": "Integral", "percentualReducaoCbs": 0.0}

    detalhe = consulta(corpo=corpo).classificacao("000001", DATA)

    assert detalhe.reducao_ibs_municipal == Decimal(0)
    assert detalhe.tratamento == ""


def test_codigo_nao_encontrado_traz_a_mensagem_do_motor() -> None:
    corpo = {"detail": "NCM de código 99999999 não encontrada para a data 2026-10-20"}

    with pytest.raises(MotorRejeitouOperacao, match="não encontrada"):
        consulta(404, corpo).ncm("99999999", DATA)


def test_motor_fora_do_ar_vira_indisponivel() -> None:
    with pytest.raises(MotorIndisponivel):
        consulta(503, {}).ncm("61091000", DATA)
