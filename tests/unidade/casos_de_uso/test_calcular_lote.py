import threading
from datetime import datetime
from decimal import Decimal

import pytest

from hub_rtc.casos_de_uso.calcular_lote import CalcularLote
from hub_rtc.dominio.erros import MotorIndisponivel, MotorRejeitouOperacao
from hub_rtc.dominio.lote import LinhaDoLote
from hub_rtc.dominio.operacao import ItemOperacao, Operacao
from hub_rtc.dominio.resultado import ResultadoCalculo, TributosDoItem


def operacao(base: str, cst: str = "000") -> Operacao:
    item = ItemOperacao(1, cst, "000001", Decimal(base))
    return Operacao(datetime(2026, 10, 20, 12), 3304557, "RJ", (item,))


def linha(numero: int, base: str = "100", cst: str = "000") -> LinhaDoLote:
    return LinhaDoLote(numero, f"ref{numero}", operacao(base, cst))


class CalculadoraFalsa:
    def __init__(self) -> None:
        self.chamadas: list[Operacao] = []
        self.travas = threading.Lock()

    def calcular(self, operacao: Operacao) -> ResultadoCalculo:
        with self.travas:
            self.chamadas.append(operacao)
        item = operacao.itens[0]
        if item.cst == "999":
            raise MotorRejeitouOperacao("CST 999 não encontrado")
        if item.cst == "888":
            raise MotorIndisponivel("o motor não respondeu")
        base = item.base_calculo or Decimal(0)
        tributos = TributosDoItem(1, base, base / 10, Decimal(0), Decimal(0), Decimal(0))
        return ResultadoCalculo((tributos,))


def test_calcula_cada_linha_e_mantem_a_ordem() -> None:
    linhas = [linha(n, str(n * 10)) for n in range(2, 12)]

    calculadas = CalcularLote(CalculadoraFalsa()).executar(linhas)

    assert [c.linha.numero for c in calculadas] == list(range(2, 12))
    assert [c.resultado.itens[0].cbs for c in calculadas if c.resultado] == [
        Decimal(n) for n in range(2, 12)
    ]


def test_erro_de_uma_linha_nao_derruba_as_outras() -> None:
    calculadas = CalcularLote(CalculadoraFalsa()).executar(
        [linha(2), linha(3, cst="999"), linha(4)]
    )

    assert [c.erro for c in calculadas] == [None, "CST 999 não encontrado", None]
    assert calculadas[1].resultado is None


def test_linha_que_ja_veio_com_erro_nao_vai_ao_motor() -> None:
    calculadora = CalculadoraFalsa()
    problema = LinhaDoLote(3, "x", None, "CST deve ter 3 dígitos")

    calculadas = CalcularLote(calculadora).executar([linha(2), problema])

    assert calculadas[1].erro == "CST deve ter 3 dígitos"
    assert len(calculadora.chamadas) == 1


def test_motor_fora_do_ar_derruba_o_lote_inteiro() -> None:
    with pytest.raises(MotorIndisponivel):
        CalcularLote(CalculadoraFalsa(), trabalhadores=1).executar(
            [linha(2), linha(3, cst="888"), linha(4)]
        )


def test_depois_que_o_motor_cai_as_linhas_seguintes_nem_tentam() -> None:
    calculadora = CalculadoraFalsa()

    with pytest.raises(MotorIndisponivel):
        CalcularLote(calculadora, trabalhadores=1).executar(
            [linha(2, cst="888")] + [linha(n) for n in range(3, 50)]
        )

    assert len(calculadora.chamadas) == 1
