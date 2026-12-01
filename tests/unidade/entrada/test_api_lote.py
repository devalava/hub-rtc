from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient

from hub_rtc.dominio.erros import MotorIndisponivel
from hub_rtc.dominio.lote import LinhaCalculada, LinhaDoLote
from hub_rtc.dominio.resultado import ResultadoCalculo, TributosDoItem
from hub_rtc.entrada.api import criar_app
from hub_rtc.entrada.api_lote import TAMANHO_MAXIMO_CSV, criar_roteador_lote

CSV = (
    "Referência;Data;UF;Município;CST;Classificação;Preço;Quantidade\n"
    "Camiseta;2026-10-20;RJ;3304557;000;000001;50,00;2\n"
    "Ruim;2026-10-20;RJ;3304557;9999;000001;10,00;1\n"
)


class CasoDeUsoFalso:
    def __init__(self, falha: Exception | None = None) -> None:
        self.falha = falha
        self.recebidas: Sequence[LinhaDoLote] = ()

    def executar(self, linhas: Sequence[LinhaDoLote]) -> tuple[LinhaCalculada, ...]:
        self.recebidas = linhas
        if self.falha:
            raise self.falha
        calculadas = []
        for linha in linhas:
            if linha.operacao is None:
                calculadas.append(LinhaCalculada(linha, erro=linha.erro))
                continue
            base = linha.operacao.itens[0].base_calculo or Decimal(0)
            tributos = TributosDoItem(
                1,
                base,
                cbs=Decimal("0.90"),
                ibs_uf=Decimal("0.05"),
                ibs_municipal=Decimal("0.05"),
                imposto_seletivo=Decimal(0),
                aliquota_cbs=Decimal("0.9"),
            )
            calculadas.append(LinhaCalculada(linha, resultado=ResultadoCalculo((tributos,))))
        return tuple(calculadas)


def enviar(caso: CasoDeUsoFalso, corpo: str | bytes = CSV, **parametros: Any) -> Any:
    cliente = TestClient(criar_app([criar_roteador_lote(caso)]))
    conteudo = corpo.encode() if isinstance(corpo, str) else corpo
    return cliente.post(
        "/api/calculos/regime-regular/lote",
        content=conteudo,
        params=parametros,
        headers={"Content-Type": "text/csv"},
    )


def test_devolve_cada_linha_calculada_ou_com_o_erro_dela() -> None:
    resposta = enviar(CasoDeUsoFalso())

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert (corpo["total_linhas"], corpo["calculadas"], corpo["com_erro"]) == (2, 1, 1)
    boa, ruim = corpo["linhas"]
    assert boa["ok"] is True and boa["referencia"] == "Camiseta" and boa["linha"] == 2
    assert (boa["base_calculo"], boa["cbs"], boa["ibs"]) == ("100.00", "0.90", "0.10")
    assert (boa["cst"], boa["data"], boa["uf"]) == ("000", "2026-10-20", "RJ")
    assert ruim["ok"] is False and "CST deve ter 3" in ruim["erro"]
    assert ruim["cbs"] is None


def test_totais_somam_so_as_linhas_calculadas() -> None:
    totais = enviar(CasoDeUsoFalso()).json()["totais"]

    assert totais == {
        "base_calculo": "100.00",
        "cbs": "0.90",
        "ibs": "0.10",
        "imposto_seletivo": "0",
    }


def test_valores_padrao_vem_da_query() -> None:
    caso = CasoDeUsoFalso()

    resposta = enviar(
        caso,
        "CST;Classificação;Base\n000;000001;10\n",
        data="2026-10-20",
        uf="sp",
        municipio=3550308,
        aliq_cbs="8.8",
        aliq_ibs_uf="10",
        aliq_ibs_municipal="7",
    )

    assert resposta.status_code == 200
    operacao = caso.recebidas[0].operacao
    assert operacao is not None
    assert (operacao.uf, operacao.municipio) == ("SP", 3550308)
    assert operacao.aliquotas_nominais is not None
    assert operacao.aliquotas_nominais.cbs == Decimal("8.8")
    assert operacao.fato_gerador == datetime.fromisoformat("2026-10-20T12:00:00-03:00")


def test_planilha_sem_colunas_obrigatorias_devolve_422_dizendo_quais() -> None:
    resposta = enviar(CasoDeUsoFalso(), "Referência;Preço\nx;10\n")

    assert resposta.status_code == 422
    assert "Faltam colunas" in resposta.json()["erro"]


def test_planilha_acima_de_2_mb_e_recusada() -> None:
    resposta = enviar(CasoDeUsoFalso(), b"a" * (TAMANHO_MAXIMO_CSV + 1))

    assert resposta.status_code == 422
    assert "2 MB" in resposta.json()["erro"]


def test_motor_fora_do_ar_devolve_503() -> None:
    resposta = enviar(CasoDeUsoFalso(MotorIndisponivel("o motor não respondeu")))

    assert resposta.status_code == 503


def test_linha_recusada_na_leitura_devolve_o_que_foi_digitado() -> None:
    corpo = enviar(CasoDeUsoFalso()).json()

    ruim = corpo["linhas"][1]
    assert ruim["ok"] is False
    assert (ruim["cst"], ruim["classificacao_tributaria"]) == ("9999", "000001")
