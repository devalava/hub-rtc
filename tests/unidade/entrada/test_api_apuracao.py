import json
from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient

from hub_rtc.casos_de_uso.apurar_ibs_cbs import ApurarIbsCbs
from hub_rtc.dominio.historico import CalculoFeito, TipoDeCalculo
from hub_rtc.dominio.operacao import Operacao
from hub_rtc.dominio.resultado import ResultadoCalculo, TributosDoItem
from hub_rtc.entrada.api import criar_app
from hub_rtc.entrada.api_apuracao import criar_roteador_apuracao

D = Decimal

PEDIDO: dict[str, Any] = {
    "lancamentos": [
        {
            "tipo": "prestado",
            "descricao": "Honorários contábeis",
            "valor": "20000",
            "classificacao_tributaria": "200052",
        },
        {"tipo": "tomado", "descricao": "Advogado", "valor": "4000"},
        {"tipo": "compra", "descricao": "Material", "valor": "1000", "fornecedor_do_simples": True},
        {"tipo": "tomado", "descricao": "Despesa pessoal", "valor": "500", "gera_credito": False},
    ],
    "anos": [
        {
            "ano": 2027,
            "cbs": "8.8",
            "ibs_estadual": "0.05",
            "ibs_municipal": "0.05",
            "fornecedor_simples_cbs": "1.1612",
            "fornecedor_simples_ibs": "0.0129",
        }
    ],
}


class MotorFalso:
    """10% de CBS e nada de IBS sobre a base de cada item."""

    def calcular(self, operacao: Operacao) -> ResultadoCalculo:
        return ResultadoCalculo(
            tuple(
                TributosDoItem(i.numero, D(0), (i.base_calculo or D(0)) / 10, D(0), D(0), D(0))
                for i in operacao.itens
            )
        )


def cliente() -> TestClient:
    return TestClient(criar_app([criar_roteador_apuracao(ApurarIbsCbs(MotorFalso()))]))


def test_apura_debito_credito_e_lista_cada_lancamento() -> None:
    resposta = cliente().post("/api/apuracoes/ibs-cbs", json=PEDIDO)

    assert resposta.status_code == 200
    corpo = resposta.json()
    ano = corpo["anos"][0]
    assert ano["ano"] == 2027
    assert ano["valor_por_tipo"] == {"prestado": "20000", "tomado": "4500", "compra": "1000"}
    assert ano["iva"]["debito"]["cbs"] == "2000"
    assert D(ano["iva"]["credito_fornecedor_regular"]["cbs"]) == D(400)
    assert D(ano["iva"]["credito_fornecedor_simples"]["cbs"]) == D("11.61")
    assert D(ano["iva"]["a_recolher"]["cbs"]) == D("1588.39")
    assert [x["efeito"] for x in ano["lancamentos"]] == [
        "debito",
        "credito",
        "credito_simples",
        "sem_credito",
    ]
    assert ano["lancamentos"][0]["descricao"] == "Honorários contábeis"
    assert len(corpo["avisos"]) == 1


def test_tipo_desconhecido_e_recusado() -> None:
    pedido = {**PEDIDO, "lancamentos": [{"tipo": "outro", "valor": "1"}]}

    assert cliente().post("/api/apuracoes/ibs-cbs", json=pedido).status_code == 422


def test_prestado_com_fornecedor_do_simples_e_recusado_com_mensagem() -> None:
    pedido = {
        **PEDIDO,
        "lancamentos": [{"tipo": "prestado", "valor": "1", "fornecedor_do_simples": True}],
    }

    resposta = cliente().post("/api/apuracoes/ibs-cbs", json=pedido)

    assert resposta.status_code == 422
    assert "tomados e compras" in resposta.json()["erro"]


def test_com_regime_de_hoje_compara_hoje_x_reforma() -> None:
    pedido = {**PEDIDO, "hoje": {"regime": "presumido", "aliquota_iss": "5"}}

    corpo = cliente().post("/api/apuracoes/ibs-cbs", json=pedido).json()

    comparacao = corpo["anos"][0]["comparacao"]
    assert comparacao["hoje"] == {
        "pis": "130.00",
        "cofins": "600.00",
        "iss": "1000.00",
        "icms": "0.00",
        "total": "1730.00",
    }
    assert comparacao["restantes"]["iss"] == "1000.00"
    assert D(comparacao["reforma_total"]) == D("2588.39")  # 1.588,39 de CBS + 1.000 de ISS
    assert D(comparacao["diferenca"]) == D("858.39")


def test_sem_regime_de_hoje_nao_ha_comparacao() -> None:
    corpo = cliente().post("/api/apuracoes/ibs-cbs", json=PEDIDO).json()

    assert corpo["anos"][0]["comparacao"] is None


class RegistradorFalso:
    def __init__(self) -> None:
        self.gravados: list[tuple[str, CalculoFeito]] = []

    def executar(self, usuario: str, calculo: CalculoFeito) -> None:
        self.gravados.append((usuario, calculo))


def test_apuracao_fica_no_historico_com_empresa_e_pedido_completo() -> None:
    registrador = RegistradorFalso()
    app = criar_app([criar_roteador_apuracao(ApurarIbsCbs(MotorFalso()), registrador)])
    pedido = {**PEDIDO, "empresa": "Construtora Exemplo", "cnpj": "00.000.000/0001-91"}

    resposta = TestClient(app).post("/api/apuracoes/ibs-cbs", json=pedido)

    assert resposta.status_code == 200
    ((_, calculo),) = registrador.gravados
    assert calculo.tipo is TipoDeCalculo.APURACAO
    assert calculo.resumo.startswith("Construtora Exemplo · 4 lançamento(s) · 2027: a recolher R$ ")
    assert json.loads(calculo.pedido)["cnpj"] == "00.000.000/0001-91"
    assert json.loads(calculo.resposta)["anos"][0]["ano"] == 2027


def test_resumo_usa_o_cnpj_quando_nao_ha_nome() -> None:
    registrador = RegistradorFalso()
    app = criar_app([criar_roteador_apuracao(ApurarIbsCbs(MotorFalso()), registrador)])

    TestClient(app).post("/api/apuracoes/ibs-cbs", json={**PEDIDO, "cnpj": "00000000000191"})

    assert registrador.gravados[0][1].resumo.startswith("00000000000191 · ")
