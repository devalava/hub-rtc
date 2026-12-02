"""Cada rota de cálculo entrega ao histórico o pedido, a resposta e um resumo para a lista."""

import json

from fastapi.testclient import TestClient

from hub_rtc.dominio.historico import CalculoFeito, TipoDeCalculo
from hub_rtc.entrada.api import criar_app
from hub_rtc.entrada.api_lote import criar_roteador_lote
from hub_rtc.entrada.api_simples import criar_roteador_simples
from tests.unidade.entrada.test_api_lote import CSV
from tests.unidade.entrada.test_api_lote import CasoDeUsoFalso as LoteFalso
from tests.unidade.entrada.test_api_simples import PEDIDO as PEDIDO_SIMPLES
from tests.unidade.entrada.test_api_simples import CasoDeUsoFalso as SimplesFalso
from tests.unidade.entrada.test_api_simples import ConsultaFalsa


class RegistradorFalso:
    def __init__(self) -> None:
        self.recebidos: list[tuple[str, CalculoFeito]] = []

    def executar(self, usuario: str, calculo: CalculoFeito) -> None:
        self.recebidos.append((usuario, calculo))


def test_lote_guarda_a_planilha_os_valores_padrao_e_o_resumo() -> None:
    registrador = RegistradorFalso()
    app = criar_app([criar_roteador_lote(LoteFalso(), registrador)])

    resposta = TestClient(app).post(
        "/api/calculos/regime-regular/lote",
        content=CSV.encode("cp1252"),
        params={"uf": "rj", "municipio": 3304557},
        headers={"Content-Type": "text/csv"},
    )

    assert resposta.status_code == 200
    [(_, calculo)] = registrador.recebidos
    assert calculo.tipo is TipoDeCalculo.LOTE
    assert calculo.resumo == "2 linha(s), 1 com erro · CBS R$ 0,90 · IBS R$ 0,10"
    pedido = json.loads(calculo.pedido)
    assert pedido["csv"] == CSV  # a planilha volta como texto, mesmo vinda em ANSI
    assert pedido["parametros"] == {"uf": "rj", "municipio": 3304557}
    assert json.loads(calculo.resposta) == resposta.json()


def test_lote_recusado_nao_e_guardado() -> None:
    registrador = RegistradorFalso()
    app = criar_app([criar_roteador_lote(LoteFalso(), registrador)])

    resposta = TestClient(app).post(
        "/api/calculos/regime-regular/lote", content=b"", headers={"Content-Type": "text/csv"}
    )

    assert resposta.status_code == 422
    assert registrador.recebidos == []


def test_simples_guarda_pedido_resposta_e_resumo() -> None:
    registrador = RegistradorFalso()
    app = criar_app([criar_roteador_simples(SimplesFalso(), ConsultaFalsa(), registrador)])

    resposta = TestClient(app).post("/api/calculos/simples-nacional", json=PEDIDO_SIMPLES)

    [(_, calculo)] = registrador.recebidos
    assert calculo.tipo is TipoDeCalculo.SIMPLES_NACIONAL
    assert calculo.resumo == "2 item(ns) · CBS R$ 11,61 · IBS R$ 0,13"
    assert json.loads(calculo.resposta) == resposta.json()
    assert json.loads(calculo.pedido)["itens"][0]["atividade"] == "01"
