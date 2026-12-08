from hub_rtc.dominio.apuracao import (
    AnoDaApuracao,
    ApuracaoDoAno,
    PedidoApuracao,
    ResultadoApuracao,
    apurar_ano,
    avisos_do_pedido,
    operacao_do_ano,
)
from hub_rtc.portas.calculadora_regime_regular import CalculadoraRegimeRegular


class ApurarIbsCbs:
    """Apuração do mês por lançamentos: débito dos prestados menos crédito dos tomados e
    compras, com o motor oficial do Regime Regular (uma chamada por ano)."""

    def __init__(self, calculadora: CalculadoraRegimeRegular) -> None:
        self._calculadora = calculadora

    def executar(self, pedido: PedidoApuracao) -> ResultadoApuracao:
        return ResultadoApuracao(
            anos=tuple(self._apurar(pedido, ano) for ano in pedido.anos),
            avisos=avisos_do_pedido(pedido),
        )

    def _apurar(self, pedido: PedidoApuracao, ano: AnoDaApuracao) -> ApuracaoDoAno:
        operacao = operacao_do_ano(pedido, ano)
        calculado = self._calculadora.calcular(operacao) if operacao else None
        return apurar_ano(pedido, ano, calculado)
