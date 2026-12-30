"""Teste de fumaça da Fase 0: os três motores oficiais respondem.

Precisa dos contêineres no ar (`docker compose up -d`). Por padrão testa o
Docker local; com HUB_RTC_HOST testa o servidor da empresa.
Rodar com: pytest -m fumaca
"""

import os
from decimal import Decimal
from functools import cache
from pathlib import Path
from typing import Any

import httpx
import pytest

from hub_rtc.configuracao import EnderecosMotores

pytestmark = pytest.mark.fumaca

TEMPO_LIMITE_SEGUNDOS = 10
ENDERECOS = EnderecosMotores.do_ambiente(os.environ)


@cache
def _cabecalho_de_login() -> dict[str, str]:
    """Entra no Hub uma vez com HUB_RTC_USUARIO e HUB_RTC_SENHA (usuário criado só para teste)."""
    usuario, senha = os.environ.get("HUB_RTC_USUARIO"), os.environ.get("HUB_RTC_SENHA")
    if not usuario or not senha:
        pytest.fail(
            "O Hub exige login: defina HUB_RTC_USUARIO e HUB_RTC_SENHA "
            "(crie o usuário com: docker compose exec hub "
            "python -m hub_rtc.gerir_usuarios criar NOME)."
        )
    resposta = httpx.post(
        f"{ENDERECOS.hub}/api/entrar",
        json={"usuario": usuario, "senha": senha},
        timeout=TEMPO_LIMITE_SEGUNDOS,
    )
    assert resposta.status_code == httpx.codes.OK, resposta.text
    return {"Authorization": f"Bearer {resposta.json()['token']}"}


def _hub_get(url: str, **opcoes: Any) -> httpx.Response:
    return httpx.get(url, headers=_cabecalho_de_login(), **opcoes)


def _hub_post(url: str, **opcoes: Any) -> httpx.Response:
    cabecalhos = {**_cabecalho_de_login(), **opcoes.pop("headers", {})}
    return httpx.post(url, headers=cabecalhos, **opcoes)


def test_hub_recusa_quem_nao_entrou() -> None:
    sem_token = httpx.get(
        f"{ENDERECOS.hub}/api/situacoes-tributarias", timeout=TEMPO_LIMITE_SEGUNDOS
    )
    token_falso = httpx.get(
        f"{ENDERECOS.hub}/api/situacoes-tributarias",
        headers={"Authorization": "Bearer falso.falso"},
        timeout=TEMPO_LIMITE_SEGUNDOS,
    )

    assert sem_token.status_code == httpx.codes.UNAUTHORIZED
    assert token_falso.status_code == httpx.codes.UNAUTHORIZED


def test_hub_diz_quem_entrou() -> None:
    resposta = _hub_get(f"{ENDERECOS.hub}/api/eu", timeout=TEMPO_LIMITE_SEGUNDOS)

    assert resposta.status_code == httpx.codes.OK
    assert resposta.json()["usuario"] == os.environ["HUB_RTC_USUARIO"].lower()


@pytest.mark.parametrize(
    "url",
    [
        pytest.param(f"{ENDERECOS.regime_regular}/api/swagger-ui.html", id="regime-regular"),
        pytest.param(f"{ENDERECOS.simples_nacional}/api/versao", id="simples-nacional"),
        pytest.param(f"{ENDERECOS.gerador_danfse}/health/ready", id="gerador-danfse"),
    ],
)
def test_motor_responde(url: str) -> None:
    resposta = httpx.get(url, timeout=TEMPO_LIMITE_SEGUNDOS, follow_redirects=True)

    assert resposta.status_code == httpx.codes.OK


def test_regime_regular_consulta_o_banco_oficial() -> None:
    """Prova que o banco gerado pelo Flyway foi montado e é lido."""
    url = f"{ENDERECOS.regime_regular}/api/calculadora/dados-abertos/situacoes-tributarias/cbs-ibs"

    resposta = httpx.get(url, params={"data": "2027-01-01"}, timeout=TEMPO_LIMITE_SEGUNDOS)

    assert resposta.status_code == httpx.codes.OK
    assert resposta.json(), "a lista de CST veio vazia: o banco oficial não foi carregado"


def test_hub_calcula_com_o_motor_real() -> None:
    """Ponta a ponta: Hub -> motor oficial. Os totais do Hub fecham com a soma dos itens."""
    pedido = {
        "fato_gerador": "2026-10-20T10:00:00-03:00",
        "municipio": 3550308,
        "uf": "SP",
        "itens": [
            {
                "numero": 1,
                "cst": "000",
                "classificacao_tributaria": "000001",
                "base_calculo": "100.00",
                "ncm": "84713012",
            }
        ],
    }

    resposta = _hub_post(
        f"{ENDERECOS.hub}/api/calculos/regime-regular", json=pedido, timeout=TEMPO_LIMITE_SEGUNDOS
    )

    assert resposta.status_code == httpx.codes.OK, resposta.text
    corpo = resposta.json()
    assert Decimal(corpo["totais"]["cbs"]) > 0
    assert corpo["totais"]["cbs"] == corpo["itens"][0]["cbs"]


def test_hub_lista_situacoes_tributarias_com_classificacoes() -> None:
    resposta = _hub_get(
        f"{ENDERECOS.hub}/api/situacoes-tributarias",
        params={"data": "2026-10-20"},
        timeout=TEMPO_LIMITE_SEGUNDOS,
    )

    assert resposta.status_code == httpx.codes.OK
    integral = next(s for s in resposta.json() if s["codigo"] == "000")
    assert "000001" in [c["codigo"] for c in integral["classificacoes"]]


def test_hub_calcula_a_partir_de_2027_com_aliquotas_nominais() -> None:
    pedido = {
        "fato_gerador": "2027-01-05T12:00:00-03:00",
        "municipio": 3304557,
        "uf": "RJ",
        "aliquotas_nominais": {"cbs": "8.8", "ibs_estadual": "8.85", "ibs_municipal": "8.85"},
        "itens": [
            {
                "numero": 1,
                "cst": "000",
                "classificacao_tributaria": "000001",
                "base_calculo": "100.00",
            }
        ],
    }

    resposta = _hub_post(
        f"{ENDERECOS.hub}/api/calculos/regime-regular", json=pedido, timeout=TEMPO_LIMITE_SEGUNDOS
    )

    assert resposta.status_code == httpx.codes.OK, resposta.text
    corpo = resposta.json()
    assert corpo["simulado"] is True
    assert corpo["totais"] == {
        "cbs": "8.80",
        "ibs": "17.70",
        "imposto_seletivo": "0",
        "diferido_cbs": "0",
        "diferido_ibs": "0",
    }


def test_hub_calcula_o_imposto_seletivo_com_o_motor_real() -> None:
    """188 x 10% + 0,50 x 1 unidade = 19,30; a base de CBS/IBS vira 188 + 19,30."""
    pedido = {
        "fato_gerador": "2027-01-05T12:00:00-03:00",
        "municipio": 3304557,
        "uf": "RJ",
        "aliquotas_nominais": {
            "cbs": "8.8",
            "ibs_estadual": "8.85",
            "ibs_municipal": "8.85",
            "imposto_seletivo": {"ad_valorem": "10", "ad_rem": "0.5"},
        },
        "itens": [
            {
                "numero": 1,
                "cst": "000",
                "classificacao_tributaria": "000001",
                "ncm": "24021000",
                "imposto_seletivo": {
                    "cst": "000",
                    "classificacao_tributaria": "000001",
                    "base_calculo": "188.00",
                    "quantidade": "1",
                    "unidade": "UN",
                },
            }
        ],
    }

    resposta = _hub_post(
        f"{ENDERECOS.hub}/api/calculos/regime-regular", json=pedido, timeout=TEMPO_LIMITE_SEGUNDOS
    )

    assert resposta.status_code == httpx.codes.OK, resposta.text
    corpo = resposta.json()
    assert corpo["totais"]["imposto_seletivo"] == "19.30"
    assert corpo["itens"][0]["base_calculo"] == "207.30"
    assert "Imposto Seletivo" in [m["tributos"] for m in corpo["itens"][0]["memorias"]]


def test_hub_envia_nbs_e_tipo_de_documento_e_repassa_as_regras_do_motor() -> None:
    item = {
        "numero": 1,
        "cst": "000",
        "classificacao_tributaria": "000001",
        "base_calculo": "100.00",
    }
    pedido = {
        "fato_gerador": "2026-10-20T10:00:00-03:00",
        "municipio": 3304557,
        "uf": "RJ",
        "itens": [item],
    }
    url = f"{ENDERECOS.hub}/api/calculos/regime-regular"

    def calcular(**alteracoes: object) -> httpx.Response:
        corpo = {**pedido, **alteracoes}
        return _hub_post(url, json=corpo, timeout=TEMPO_LIMITE_SEGUNDOS)

    com_nbs = [{**item, "nbs": "109052100"}]
    com_ncm = [{**item, "ncm": "84713012"}]

    assert calcular(itens=com_nbs).status_code == httpx.codes.OK
    nfe_com_ncm = calcular(tipo_documento=55, itens=com_ncm)
    assert nfe_com_ncm.status_code == httpx.codes.OK, nfe_com_ncm.text
    assert nfe_com_ncm.json()["totais"]["cbs"] == "0.90"
    nfe_com_nbs = calcular(tipo_documento=55, itens=com_nbs)
    assert nfe_com_nbs.status_code == httpx.codes.UNPROCESSABLE_ENTITY
    assert "NBS não permitida" in nfe_com_nbs.json()["erro"]
    desconhecido = calcular(tipo_documento=99)
    assert desconhecido.status_code == httpx.codes.UNPROCESSABLE_ENTITY
    assert "tpDoc" in desconhecido.json()["erro"]


ALIQUOTAS_SIMPLES = {
    "fator_r": False,
    "anexos": {
        "I": {"cbs": "1.1612", "ibs": "0.0129"},
        "II": {"cbs": "1.2", "ibs": "0.02"},
        "III": {
            "cbs": "2.3874",
            "ibs": "0.0263",
            "sem_redistribuicao_iss": {"cbs": "2.3591", "ibs": "0.0260"},
        },
    },
}


def _simples(itens: list[dict[str, object]], **alteracoes: object) -> httpx.Response:
    pedido = {
        "data": "2027-03-15",
        "tipo_documento": 55,
        "crt": 1,
        "aliquotas_efetivas": ALIQUOTAS_SIMPLES,
        "itens": itens,
        **alteracoes,
    }
    return _hub_post(
        f"{ENDERECOS.hub}/api/calculos/simples-nacional", json=pedido, timeout=TEMPO_LIMITE_SEGUNDOS
    )


def _item_simples(**alteracoes: object) -> dict[str, object]:
    item = {
        "numero": 1,
        "atividade": "01",
        "classificacao_tributaria": "000001",
        "base_calculo": "1000.00",
        "ncm": "22030000",
    }
    return {**item, **alteracoes}


def test_hub_calcula_o_simples_nacional_com_o_motor_real() -> None:
    """Anexo I: R$ 1.000 x 1,1612% de CBS = 11,61 e x 0,0129% de IBS = 0,13."""
    resposta = _simples([_item_simples()])

    assert resposta.status_code == httpx.codes.OK, resposta.text
    corpo = resposta.json()
    assert corpo["regime_apuracao"] == "SN_PLENO"
    assert corpo["itens"][0]["situacao"] == "CALCULADO"
    assert corpo["itens"][0]["anexo"] == "I"
    assert corpo["totais"] == {
        "cbs": "11.61",
        "ibs": "0.13",
        "imposto_seletivo": "0.00",
        "tributos": "11.74",
    }


def test_simples_com_crt_2_nao_calcula_ibs() -> None:
    corpo = _simples([_item_simples()], crt=2).json()

    assert corpo["totais"]["ibs"] == "0"
    assert corpo["totais"]["cbs"] == "11.61"


def test_simples_item_recusado_pelo_motor_traz_a_mensagem_e_nao_derruba_o_resto() -> None:
    itens = [_item_simples(), _item_simples(numero=2, atividade="99")]

    corpo = _simples(itens).json()

    assert [i["situacao"] for i in corpo["itens"]] == ["CALCULADO", "NAO_CALCULADO"]
    assert "99" in corpo["itens"][1]["mensagens"][0]
    assert corpo["totais"]["cbs"] == "11.61"


def test_simples_sem_a_aliquota_do_anexo_marca_o_item_como_inconsistente() -> None:
    corpo = _simples([_item_simples()], aliquotas_efetivas={"anexos": {}}).json()

    item = corpo["itens"][0]
    assert item["situacao"] == "INCONSISTENCIA_ENTRADA"
    assert "pCBSSN do anexo I" in item["mensagens"][0]
    assert corpo["totais"]["tributos"] == "0"


def test_simples_antes_da_vigencia_devolve_422_com_o_motivo_do_motor() -> None:
    resposta = _simples([_item_simples()], data="2026-03-15")

    assert resposta.status_code == httpx.codes.UNPROCESSABLE_ENTITY
    assert "não suportado" in resposta.json()["erro"]


def test_hub_lista_as_atividades_do_simples_nacional() -> None:
    resposta = _hub_get(
        f"{ENDERECOS.hub}/api/atividades-simples",
        params={"data": "2027-03-15"},
        timeout=TEMPO_LIMITE_SEGUNDOS,
    )

    assert resposta.status_code == httpx.codes.OK
    primeira = resposta.json()[0]
    assert primeira["codigo"] == "01"
    assert primeira["anexo"] == "I"
    assert 55 in primeira["tipos_de_documento"]


def _nfse(regime: dict[str, int] | None = None, **iss: int) -> httpx.Response:
    """NFS-e de ME/EPP, atividade 07 (Anexo III), R$ 1.000 de serviço."""
    item = _item_simples(
        atividade="07", ncm=None, nbs="109052100", iss={"tributacao": 1, "retencao": 1, **iss}
    )
    return _simples(
        [item],
        tipo_documento=91,
        crt=None,
        regime_nfse=regime or {"situacao_simples": 3, "regime_ibs_cbs": 1, "regime_tributos": 1},
    )


def test_nfse_do_simples_com_o_motor_real() -> None:
    """Anexo III com redistribuição do ISS: 2,3874% de CBS = 23,90 e 0,0263% de IBS = 0,30."""
    resposta = _nfse()

    assert resposta.status_code == httpx.codes.OK, resposta.text
    corpo = resposta.json()
    assert corpo["regime_apuracao"] == "SN_PLENO"
    assert corpo["itens"][0]["anexo"] == "III"
    assert (corpo["totais"]["cbs"], corpo["totais"]["ibs"]) == ("23.90", "0.30")


def test_nfse_com_iss_retido_usa_o_par_sem_redistribuicao() -> None:
    """Retenção pelo tomador: 2,3591% de CBS = 23,59, arredondado pelo motor a 23,60."""
    corpo = _nfse(retencao=2).json()

    assert corpo["totais"]["cbs"] == "23.60"


def test_nfse_com_opcao_pendente_devolve_o_valor_pendente() -> None:
    regime = {"situacao_simples": 4, "regime_ibs_cbs": 1, "regime_tributos": 1}

    corpo = _nfse(regime).json()

    assert corpo["regime_apuracao"] == "PENDENTE"
    assert corpo["totais"]["tributos"] == "0.00"
    assert Decimal(corpo["totais_pendentes"]["cbs"]) > 0


def test_nfse_pelo_regime_regular_nao_calcula_e_explica() -> None:
    regime = {"situacao_simples": 3, "regime_ibs_cbs": 3, "regime_tributos": 1}

    corpo = _nfse(regime).json()

    assert corpo["regime_apuracao"] == "SOMENTE_RECEITA"
    assert corpo["itens"][0]["situacao"] == "NAO_CALCULADO"
    assert "regime regular" in corpo["itens"][0]["mensagens"][0]


def test_nfse_de_mei_e_recusada_com_o_motivo_do_motor() -> None:
    resposta = _nfse({"situacao_simples": 2})

    assert resposta.status_code == httpx.codes.UNPROCESSABLE_ENTITY
    assert "MEI" in resposta.json()["erro"]


def test_hub_baixa_o_calculo_do_regime_regular_em_csv() -> None:
    """Ponta a ponta: o CSV traz os mesmos tributos do cálculo em JSON."""
    pedido = {
        "fato_gerador": "2026-10-20T10:00:00-03:00",
        "municipio": 3550308,
        "uf": "SP",
        "itens": [
            {
                "numero": 1,
                "cst": "000",
                "classificacao_tributaria": "000001",
                "base_calculo": "100.00",
                "ncm": "84713012",
            }
        ],
    }
    url = f"{ENDERECOS.hub}/api/calculos/regime-regular"

    json_ = _hub_post(url, json=pedido, timeout=TEMPO_LIMITE_SEGUNDOS).json()
    csv_ = _hub_post(f"{url}/csv", json=pedido, timeout=TEMPO_LIMITE_SEGUNDOS)

    assert csv_.status_code == httpx.codes.OK
    assert csv_.content.startswith(b"\xef\xbb\xbf")
    total = csv_.content.decode("utf-8-sig").splitlines()[-1].split(";")
    assert total[0] == "Total"
    assert total[7] == json_["totais"]["cbs"].replace(".", ",")


# NFS-e mínima, de homologação, que o gerador oficial aceita (a mesma dos testes dele).
XML_DANFSE = """<?xml version="1.0" encoding="UTF-8"?>
<NFSe versao="1.00">
  <infNFSe Id="NFS900" dhProc="2026-07-14T10:00:00-03:00">
    <nNFSe>10</nNFSe>
    <ambGer>2</ambGer>
    <DPS>
      <infDPS>
        <nDPS>10</nDPS>
        <serie>1</serie>
        <dhEmi>2026-07-14T10:00:00-03:00</dhEmi>
        <dCompet>2026-07-14</dCompet>
        <tpEmit>1</tpEmit>
        <tpAmb>2</tpAmb>
        <prest><regTrib><opSimpNac>1</opSimpNac></regTrib></prest>
        <serv>
          <cServ><cTribNac>010101</cTribNac><xDescServ>Servico</xDescServ></cServ>
        </serv>
        <valores>
          <vServPrest><vServ>100</vServ></vServPrest>
          <trib></trib>
        </valores>
      </infDPS>
    </DPS>
    <emit>
      <CNPJ>12345678000195</CNPJ>
      <xNome>Prestador</xNome>
      <enderNac><cMun>3550308</cMun><CEP>01001000</CEP></enderNac>
    </emit>
    <valores><vLiq>100</vLiq></valores>
  </infNFSe>
</NFSe>"""


def _danfse(xml: str = XML_DANFSE, **parametros: object) -> httpx.Response:
    return _hub_post(
        f"{ENDERECOS.hub}/api/danfse",
        params=parametros,
        content=xml.encode(),
        headers={"Content-Type": "application/xml"},
        timeout=TEMPO_LIMITE_SEGUNDOS,
    )


def test_hub_gera_o_danfse_em_pdf_com_o_motor_real() -> None:
    resposta = _danfse()

    assert resposta.status_code == httpx.codes.OK, resposta.text
    assert resposta.headers["Content-Type"] == "application/pdf"
    assert resposta.content.startswith(b"%PDF")


def test_danfse_aceita_cada_situacao_com_e_sem_canhoto() -> None:
    for situacao in (0, 1, 2):
        for canhoto in ("true", "false"):
            resposta = _danfse(situacao=situacao, canhoto=canhoto)

            assert resposta.status_code == httpx.codes.OK, resposta.text
            assert resposta.content.startswith(b"%PDF")


def test_danfse_com_situacao_invalida_devolve_422() -> None:
    assert _danfse(situacao=7).status_code == httpx.codes.UNPROCESSABLE_ENTITY


def test_danfse_com_xml_invalido_devolve_422_com_a_mensagem_do_motor() -> None:
    resposta = _danfse("<NFSe><Id></Id></NFSe>")

    assert resposta.status_code == httpx.codes.UNPROCESSABLE_ENTITY
    assert "Id" in resposta.json()["erro"]


def test_danfse_exige_login() -> None:
    resposta = httpx.post(
        f"{ENDERECOS.hub}/api/danfse", content=XML_DANFSE.encode(), timeout=TEMPO_LIMITE_SEGUNDOS
    )

    assert resposta.status_code == httpx.codes.UNAUTHORIZED


MODELO_DO_LOTE = Path(__file__).resolve().parents[2] / "src/hub_rtc/entrada/web/modelo-lote.csv"


def _lote(planilha: bytes, **parametros: object) -> httpx.Response:
    return _hub_post(
        f"{ENDERECOS.hub}/api/calculos/regime-regular/lote",
        params=parametros,
        content=planilha,
        headers={"Content-Type": "text/csv"},
        timeout=60,
    )


def test_lote_calcula_o_modelo_da_planilha_e_confere_com_o_calculo_individual() -> None:
    resposta = _lote(MODELO_DO_LOTE.read_bytes())

    assert resposta.status_code == httpx.codes.OK, resposta.text
    corpo = resposta.json()
    assert (corpo["total_linhas"], corpo["calculadas"], corpo["com_erro"]) == (6, 6, 0)
    camiseta = corpo["linhas"][0]  # 49,90 x 3, tributação integral
    direto = _hub_post(
        f"{ENDERECOS.hub}/api/calculos/regime-regular",
        json={
            "fato_gerador": "2026-10-20T12:00:00-03:00",
            "municipio": 3304557,
            "uf": "RJ",
            "itens": [
                {
                    "numero": 1,
                    "cst": "000",
                    "classificacao_tributaria": "000001",
                    "base_calculo": "149.70",
                    "ncm": "61091000",
                }
            ],
        },
        timeout=TEMPO_LIMITE_SEGUNDOS,
    ).json()["itens"][0]
    assert Decimal(camiseta["cbs"]) == Decimal(direto["cbs"])
    assert Decimal(camiseta["ibs"]) == Decimal(direto["ibs"])
    assert Decimal(camiseta["base_calculo"]) == Decimal("149.70")
    assert Decimal(corpo["totais"]["cbs"]) == sum(
        Decimal(linha["cbs"]) for linha in corpo["linhas"]
    )


def test_lote_linha_com_erro_do_motor_nao_derruba_as_outras() -> None:
    planilha = MODELO_DO_LOTE.read_text(encoding="utf-8-sig").replace("410;410001", "999;410001")

    corpo = _lote(planilha.encode("utf-8")).json()

    assert (corpo["calculadas"], corpo["com_erro"]) == (5, 1)
    ruim = next(linha for linha in corpo["linhas"] if not linha["ok"])
    assert ruim["linha"] == 7
    assert "999" in ruim["erro"]


def test_lote_usa_os_valores_padrao_e_calcula_varias_linhas_em_paralelo() -> None:
    linhas = "\n".join(f"000;000001;{n + 1},00" for n in range(300))

    resposta = _lote(
        f"CST;Classificação;Base\n{linhas}".encode(), data="2026-10-20", uf="RJ", municipio=3304557
    )

    corpo = resposta.json()
    assert (corpo["calculadas"], corpo["com_erro"]) == (300, 0)
    assert Decimal(corpo["totais"]["base_calculo"]) == sum(Decimal(n + 1) for n in range(300))


def test_lote_exige_login() -> None:
    resposta = httpx.post(
        f"{ENDERECOS.hub}/api/calculos/regime-regular/lote",
        content=MODELO_DO_LOTE.read_bytes(),
        timeout=TEMPO_LIMITE_SEGUNDOS,
    )

    assert resposta.status_code == httpx.codes.UNAUTHORIZED


def _consulta(caminho: str, **parametros: str) -> httpx.Response:
    return _hub_get(
        f"{ENDERECOS.hub}/api/consulta/{caminho}",
        params={"data": "2026-10-20", **parametros},
        timeout=TEMPO_LIMITE_SEGUNDOS,
    )


def test_consulta_de_ncm_descreve_e_diz_se_ha_imposto_seletivo() -> None:
    corpo = _consulta("ncm", codigo="6109.10.00").json()

    assert corpo["codigo"] == "61091000"
    assert any("malha" in descricao for descricao in corpo["descricoes"])
    assert corpo["imposto_seletivo"] is False


def test_consulta_de_nbs_lista_as_classificacoes_com_o_cst_do_catalogo() -> None:
    corpo = _consulta("nbs", codigo="1.1506.90.00").json()

    integral = next(c for c in corpo["classificacoes"] if c["codigo"] == "000001")
    assert integral["cst"] == "000"
    assert integral["descricao"]


def test_consulta_de_classificacao_traz_a_reducao_de_medicamentos() -> None:
    corpo = _consulta("classificacao", codigo="200032").json()

    assert Decimal(corpo["reducao_cbs"]) == Decimal(60)
    assert "60%" in corpo["tratamento"]


def test_consulta_de_ncm_inexistente_e_recusada_com_a_mensagem_do_motor() -> None:
    resposta = _consulta("ncm", codigo="99999999")

    assert resposta.status_code == httpx.codes.UNPROCESSABLE_ENTITY
    assert "não encontrada" in resposta.json()["erro"]


def test_historico_guarda_o_calculo_com_a_versao_do_motor_e_deixa_refazer() -> None:
    pedido = {
        "fato_gerador": "2026-10-20T12:00:00-03:00",
        "municipio": 3304557,
        "uf": "RJ",
        "itens": [
            {
                "numero": 1,
                "cst": "200",
                "classificacao_tributaria": "200032",
                "base_calculo": "123.45",
            }
        ],
    }
    calculo = _hub_post(
        f"{ENDERECOS.hub}/api/calculos/regime-regular", json=pedido, timeout=TEMPO_LIMITE_SEGUNDOS
    ).json()

    lista = _hub_get(
        f"{ENDERECOS.hub}/api/historico?limite=1&tipo=regime-regular", timeout=TEMPO_LIMITE_SEGUNDOS
    ).json()
    recente = lista["itens"][0]
    detalhe = _hub_get(
        f"{ENDERECOS.hub}/api/historico/{recente['id']}", timeout=TEMPO_LIMITE_SEGUNDOS
    ).json()

    assert "Regime Regular 1." in recente["versao_do_motor"]
    assert "R$ 123,45" in recente["resumo"]
    assert detalhe["resposta"] == calculo
    refeito = _hub_post(
        f"{ENDERECOS.hub}/api/calculos/regime-regular",
        json=detalhe["pedido"],
        timeout=TEMPO_LIMITE_SEGUNDOS,
    ).json()
    assert refeito["totais"] == calculo["totais"]


def test_historico_do_lote_guarda_a_planilha_para_refazer() -> None:
    corpo = _lote(MODELO_DO_LOTE.read_bytes()).json()

    lista = _hub_get(
        f"{ENDERECOS.hub}/api/historico?limite=1&tipo=lote", timeout=TEMPO_LIMITE_SEGUNDOS
    ).json()
    detalhe = _hub_get(
        f"{ENDERECOS.hub}/api/historico/{lista['itens'][0]['id']}", timeout=TEMPO_LIMITE_SEGUNDOS
    ).json()

    assert detalhe["pedido"]["csv"].startswith("Referência;Data")
    assert detalhe["resposta"]["totais"] == corpo["totais"]
