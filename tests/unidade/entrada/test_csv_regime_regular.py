"""CSV do cálculo do Regime Regular, no formato que o Excel em português abre direto."""

import csv
from datetime import datetime
from decimal import Decimal
from io import StringIO

from hub_rtc.dominio.operacao import ItemOperacao, Operacao
from hub_rtc.dominio.resultado import ResultadoCalculo, TributosDoItem
from hub_rtc.entrada.csv_regime_regular import nome_do_arquivo, resultado_em_csv

OPERACAO = Operacao(
    fato_gerador=datetime.fromisoformat("2026-10-20T10:00:00-03:00"),
    municipio=3304557,
    uf="RJ",
    itens=(
        ItemOperacao(1, "000", "000001", Decimal("100.00"), ncm="84713012"),
        ItemOperacao(2, "200", "200032", Decimal("80.00"), nbs="109052100"),
    ),
)
RESULTADO = ResultadoCalculo(
    itens=(
        TributosDoItem(
            numero=1,
            base_calculo_ibs_cbs=Decimal("100.00"),
            cbs=Decimal("0.90"),
            ibs_uf=Decimal("0.10"),
            ibs_municipal=Decimal("0.00"),
            imposto_seletivo=Decimal("0"),
            aliquota_cbs=Decimal("0.90"),
            aliquota_ibs_uf=Decimal("0.10"),
        ),
        TributosDoItem(
            numero=2,
            base_calculo_ibs_cbs=Decimal("80.00"),
            cbs=Decimal("0.29"),
            ibs_uf=Decimal("0.03"),
            ibs_municipal=Decimal("0.00"),
            imposto_seletivo=Decimal("0"),
            aliquota_cbs=Decimal("0.36"),
            aliquota_ibs_uf=Decimal("0.04"),
        ),
    ),
)


def linhas(texto: str) -> list[list[str]]:
    return list(csv.reader(StringIO(texto.removeprefix("﻿")), delimiter=";"))


def test_comeca_com_bom_para_o_excel_reconhecer_os_acentos() -> None:
    assert resultado_em_csv(OPERACAO, RESULTADO).startswith("﻿")


def test_cabecalho_identifica_a_operacao() -> None:
    cabecalho = linhas(resultado_em_csv(OPERACAO, RESULTADO))[:5]

    assert cabecalho == [
        ["Alava RTC · Cálculo do Regime Regular"],
        ["Fato gerador", "20/10/2026"],
        ["UF", "RJ"],
        ["Município (IBGE)", "3304557"],
        ["Simulação", "Não"],
    ]


def test_um_item_por_linha_com_os_dados_do_pedido_e_os_tributos() -> None:
    tabela = linhas(resultado_em_csv(OPERACAO, RESULTADO))[6:]

    assert tabela[0][:6] == ["Item", "CST", "Classificação tributária", "NCM", "NBS", "Base (R$)"]
    assert tabela[1] == [
        "1", "000", "000001", "84713012", "", "100,00",
        "0,90", "0,90", "0,10", "0,10", "0", "0,00", "0,10", "0",
    ]  # fmt: skip
    assert tabela[2][:5] == ["2", "200", "200032", "", "109052100"]


def test_ultima_linha_traz_os_totais() -> None:
    total = linhas(resultado_em_csv(OPERACAO, RESULTADO))[-1]

    assert total == [
        "Total",
        "",
        "",
        "",
        "",
        "180,00",
        "",
        "1,19",
        "",
        "0,13",
        "",
        "0,00",
        "0,13",
        "0",
    ]


def test_simulacao_aparece_no_cabecalho() -> None:
    simulado = ResultadoCalculo(itens=RESULTADO.itens, simulado=True)

    assert ["Simulação", "Sim, com as alíquotas nominais informadas"] in linhas(
        resultado_em_csv(OPERACAO, simulado)
    )


def test_nome_do_arquivo_leva_a_data_do_fato_gerador() -> None:
    assert nome_do_arquivo(OPERACAO) == "calculo-regime-regular-2026-10-20.csv"
