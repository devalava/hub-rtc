from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient

from hub_rtc.casos_de_uso.comparar_regimes import CompararRegimes
from hub_rtc.dominio.operacao import Operacao
from hub_rtc.dominio.resultado import ResultadoCalculo, TributosDoItem
from hub_rtc.entrada.api import criar_app
from hub_rtc.entrada.api_comparativo import criar_roteador_comparativo

D = Decimal

# O caso do relatório do Domínio: escritório de contabilidade, Anexo III, ISS fixo.
PEDIDO: dict[str, Any] = {
    "receita_bruta_12_meses": "216670",
    "receitas": [
        {
            "anexo": "III",
            "valor": "19012.73",
            "classificacao_tributaria": "200052",
            "tributo_local_fora_do_das": True,
        }
    ],
    "compras": [{"valor": "26874.94"}, {"valor": "1095.00", "fornecedor_do_simples": True}],
    "anos": [
        {"ano": 2027, "cbs": "8.8", "ibs_estadual": "0.05", "ibs_municipal": "0.05"},
        {"ano": 2033, "cbs": "8.8", "ibs_estadual": "8.85", "ibs_municipal": "8.85"},
    ],
}


class MotorFalso:
    """10% de CBS e 1% de IBS sobre a base de cada item."""

    def calcular(self, operacao: Operacao) -> ResultadoCalculo:
        return ResultadoCalculo(
            tuple(
                TributosDoItem(i.numero, D(0), (i.base_calculo or D(0)) / 10, D(0), D(0), D(0))
                for i in operacao.itens
            )
        )


def cliente() -> TestClient:
    roteador = criar_roteador_comparativo(CompararRegimes(MotorFalso()))
    return TestClient(criar_app([roteador]))


def test_compara_os_tres_cenarios_de_cada_ano() -> None:
    resposta = cliente().post("/api/comparativos/simples-reforma", json=PEDIDO)

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["enquadramentos"] == [
        {
            "anexo": "III",
            "faixa": 2,
            "aliquota_nominal": "11.20",
            "deducao": "9360",
            "aliquota_efetiva": "6.8801",
        }
    ]
    ano = corpo["anos"][0]
    assert [c["cenario"] for c in ano["cenarios"]] == ["atual", "simples", "hibrido"]
    atual, _, hibrido = ano["cenarios"]
    assert atual["total"] == "889.50"
    assert atual["iva"] is None
    assert hibrido["das_total"] == "665.81"
    # Crédito (2.687,49 + 12,72 do fornecedor do Simples) maior que o débito (1.901,27).
    assert hibrido["iva"]["a_recolher"]["cbs"] == "0"
    assert hibrido["diferenca"] == "-223.69"
    assert hibrido["diferenca_percentual"] == "-25.15"


def test_ano_da_transicao_e_simulado() -> None:
    pedido = {**PEDIDO, "anos": [{**PEDIDO["anos"][0], "ano": 2030}]}

    resposta = cliente().post("/api/comparativos/simples-reforma", json=pedido)

    assert resposta.status_code == 200
    assert resposta.json()["anos"][0]["fase"] == "transicao"


def test_ano_anterior_a_2027_e_recusado_com_mensagem() -> None:
    pedido = {**PEDIDO, "anos": [{**PEDIDO["anos"][0], "ano": 2026}]}

    resposta = cliente().post("/api/comparativos/simples-reforma", json=pedido)

    assert resposta.status_code == 422
    assert "2027" in resposta.json()["erro"]
