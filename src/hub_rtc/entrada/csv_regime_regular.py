"""Cálculo do Regime Regular em CSV, no formato que o Excel em português abre direto.

Separador ";" e vírgula decimal (padrão brasileiro) e BOM no início, para o Excel
reconhecer o UTF-8 e mostrar os acentos. Junta os dados do pedido (CST, classificação,
NCM, NBS) com os tributos que o motor calculou para cada item.
"""

import csv
from collections.abc import Iterable
from decimal import Decimal
from io import StringIO

from hub_rtc.dominio.operacao import ItemOperacao, Operacao
from hub_rtc.dominio.resultado import ResultadoCalculo, TributosDoItem

BOM = "﻿"
SEPARADOR = ";"
TITULO = "Alava RTC · Cálculo do Regime Regular"
SIMULACAO_SIM = "Sim, com as alíquotas nominais informadas"
COLUNAS = (
    "Item",
    "CST",
    "Classificação tributária",
    "NCM",
    "NBS",
    "Base (R$)",
    "Alíquota CBS (%)",
    "CBS (R$)",
    "Alíquota IBS UF (%)",
    "IBS UF (R$)",
    "Alíquota IBS municipal (%)",
    "IBS municipal (R$)",
    "IBS (R$)",
    "Imposto Seletivo (R$)",
)


def _numero(valor: Decimal) -> str:
    """Decimal com vírgula, sem perder casas: 0.90 vira "0,90"."""
    return format(valor, "f").replace(".", ",")


def _soma(valores: Iterable[Decimal]) -> Decimal:
    return sum(valores, Decimal(0))


def _cabecalho(operacao: Operacao, resultado: ResultadoCalculo) -> list[list[str]]:
    return [
        [TITULO],
        ["Fato gerador", operacao.fato_gerador.strftime("%d/%m/%Y")],
        ["UF", operacao.uf],
        ["Município (IBGE)", str(operacao.municipio)],
        ["Simulação", SIMULACAO_SIM if resultado.simulado else "Não"],
        [],
    ]


def _linha_do_item(pedido: ItemOperacao | None, item: TributosDoItem) -> list[str]:
    return [
        str(item.numero),
        pedido.cst if pedido else "",
        pedido.classificacao_tributaria if pedido else "",
        (pedido.ncm or "") if pedido else "",
        (pedido.nbs or "") if pedido else "",
        _numero(item.base_calculo_ibs_cbs),
        _numero(item.aliquota_cbs),
        _numero(item.cbs),
        _numero(item.aliquota_ibs_uf),
        _numero(item.ibs_uf),
        _numero(item.aliquota_ibs_municipal),
        _numero(item.ibs_municipal),
        _numero(item.ibs),
        _numero(item.imposto_seletivo),
    ]


def _linha_de_total(resultado: ResultadoCalculo) -> list[str]:
    itens = resultado.itens
    return [
        "Total",
        *([""] * 4),
        _numero(_soma(i.base_calculo_ibs_cbs for i in itens)),
        "",
        _numero(resultado.total_cbs),
        "",
        _numero(_soma(i.ibs_uf for i in itens)),
        "",
        _numero(_soma(i.ibs_municipal for i in itens)),
        _numero(resultado.total_ibs),
        _numero(resultado.total_imposto_seletivo),
    ]


def resultado_em_csv(operacao: Operacao, resultado: ResultadoCalculo) -> str:
    pedidos = {item.numero: item for item in operacao.itens}
    saida = StringIO()
    escritor = csv.writer(saida, delimiter=SEPARADOR, lineterminator="\r\n")
    escritor.writerows(_cabecalho(operacao, resultado))
    escritor.writerow(COLUNAS)
    escritor.writerows(_linha_do_item(pedidos.get(i.numero), i) for i in resultado.itens)
    escritor.writerow(_linha_de_total(resultado))
    return BOM + saida.getvalue()


def nome_do_arquivo(operacao: Operacao) -> str:
    return f"calculo-regime-regular-{operacao.fato_gerador.date().isoformat()}.csv"
