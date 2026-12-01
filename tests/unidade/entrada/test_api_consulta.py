from datetime import date
from decimal import Decimal

import httpx
from fastapi.testclient import TestClient

from hub_rtc.dominio.consulta import (
    ClassificacaoDaNbs,
    ConsultaDeNbs,
    DetalheDaClassificacao,
    Nomenclatura,
)
from hub_rtc.dominio.erros import MotorRejeitouOperacao, OperacaoInvalida
from hub_rtc.entrada.api import criar_app
from hub_rtc.entrada.api_consulta import criar_roteador_consulta


class CasoDeUsoFalso:
    def __init__(self, falha: Exception | None = None) -> None:
        self.falha = falha
        self.datas: list[date] = []

    def _passar(self, data: date) -> None:
        self.datas.append(data)
        if self.falha:
            raise self.falha

    def ncm(self, codigo: str, data: date) -> Nomenclatura:
        self._passar(data)
        return Nomenclatura(codigo, ("Bebidas", "Águas"), True)

    def nbs(self, codigo: str, data: date) -> ConsultaDeNbs:
        self._passar(data)
        return ConsultaDeNbs(
            Nomenclatura(codigo, ("Hospedagem",), False),
            (ClassificacaoDaNbs("000001", "Integral", "000"),),
        )

    def classificacao(self, codigo: str, data: date) -> DetalheDaClassificacao:
        self._passar(data)
        sessenta = Decimal("60.0")
        return DetalheDaClassificacao(
            codigo, "Medicamentos", "Alíquota reduzida em 60%", "NCM", sessenta, sessenta, sessenta
        )


def cliente(caso: CasoDeUsoFalso) -> TestClient:
    return TestClient(criar_app([criar_roteador_consulta(caso)]))


def obter(http: TestClient, caminho: str, **parametros: str) -> httpx.Response:
    resposta: httpx.Response = http.get(f"/api/consulta/{caminho}", params=parametros)
    return resposta


def test_ncm_devolve_descricoes_e_imposto_seletivo() -> None:
    resposta = obter(cliente(CasoDeUsoFalso()), "ncm", codigo="22021000", data="2026-10-20")

    assert resposta.status_code == 200
    assert resposta.json() == {
        "codigo": "22021000",
        "descricoes": ["Bebidas", "Águas"],
        "imposto_seletivo": True,
    }


def test_nbs_devolve_as_classificacoes_aceitas() -> None:
    corpo = obter(cliente(CasoDeUsoFalso()), "nbs", codigo="115069000").json()

    assert corpo["descricoes"] == ["Hospedagem"]
    assert corpo["classificacoes"] == [{"codigo": "000001", "descricao": "Integral", "cst": "000"}]


def test_classificacao_devolve_tratamento_e_reducoes() -> None:
    corpo = obter(cliente(CasoDeUsoFalso()), "classificacao", codigo="200032").json()

    assert corpo["tratamento"] == "Alíquota reduzida em 60%"
    assert Decimal(corpo["reducao_cbs"]) == Decimal(60)


def test_sem_data_consulta_hoje() -> None:
    caso = CasoDeUsoFalso()

    obter(cliente(caso), "ncm", codigo="61091000")

    assert caso.datas == [date.today()]


def test_codigo_recusado_vira_422_com_a_mensagem() -> None:
    caso = CasoDeUsoFalso(OperacaoInvalida("A NCM deve ter de 4 a 8 dígitos"))

    resposta = obter(cliente(caso), "ncm", codigo="12")

    assert resposta.status_code == 422
    assert "4 a 8 dígitos" in resposta.json()["erro"]


def test_codigo_que_o_motor_nao_conhece_vira_422() -> None:
    caso = CasoDeUsoFalso(MotorRejeitouOperacao("NCM de código 99999999 não encontrada"))

    resposta = obter(cliente(caso), "ncm", codigo="99999999")

    assert resposta.status_code == 422
    assert "não encontrada" in resposta.json()["erro"]


def test_codigo_e_obrigatorio() -> None:
    assert obter(cliente(CasoDeUsoFalso()), "ncm").status_code == 422
