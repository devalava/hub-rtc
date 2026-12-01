from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from hub_rtc.dominio.erros import MotorIndisponivel, MotorRejeitouOperacao
from hub_rtc.dominio.lote import LinhaCalculada, LinhaDoLote
from hub_rtc.portas.calculadora_regime_regular import CalculadoraRegimeRegular

TRABALHADORES = 8  # chamadas ao motor ao mesmo tempo


class CalcularLote:
    """Calcula cada linha como uma operação própria, então o erro de uma não afeta as outras.

    Se o motor sair do ar, o lote inteiro falha (MotorIndisponivel): continuar só
    encheria o resultado de erros iguais, e cada tentativa espera o tempo limite.
    """

    def __init__(self, calculadora: CalculadoraRegimeRegular, trabalhadores: int = TRABALHADORES):
        self._calculadora = calculadora
        self._trabalhadores = trabalhadores

    def executar(self, linhas: Sequence[LinhaDoLote]) -> tuple[LinhaCalculada, ...]:
        motor_caiu = Event()

        def calcular(linha: LinhaDoLote) -> LinhaCalculada:
            if linha.operacao is None:
                return LinhaCalculada(linha, erro=linha.erro)
            if motor_caiu.is_set():
                raise MotorIndisponivel("o motor ficou indisponível durante o lote")
            try:
                return LinhaCalculada(linha, resultado=self._calculadora.calcular(linha.operacao))
            except MotorRejeitouOperacao as erro:
                return LinhaCalculada(linha, erro=str(erro))
            except MotorIndisponivel:
                motor_caiu.set()
                raise

        with ThreadPoolExecutor(self._trabalhadores) as pool:
            return tuple(pool.map(calcular, linhas))
