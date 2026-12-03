from hub_rtc.dominio.comparativo import (
    AliquotasDoAno,
    ComparativoDoAno,
    PedidoComparativo,
    ResultadoComparativo,
    apurar_iva,
    avisos_do_pedido,
    comparar_ano,
    enquadramentos_do_pedido,
    operacao_do_mes,
)
from hub_rtc.portas.calculadora_regime_regular import CalculadoraRegimeRegular


class CompararRegimes:
    """Optante do Simples: tributos de hoje x reforma (no Simples ou com IBS e CBS por fora).

    O DAS sai das tabelas da LC 123; o débito e o crédito de IBS e CBS do regime regular saem
    do motor oficial, uma chamada por ano comparado.
    """

    def __init__(self, calculadora: CalculadoraRegimeRegular) -> None:
        self._calculadora = calculadora

    def executar(self, pedido: PedidoComparativo) -> ResultadoComparativo:
        enquadramentos = enquadramentos_do_pedido(pedido)
        return ResultadoComparativo(
            enquadramentos=enquadramentos,
            anos=tuple(self._comparar(pedido, aliquotas) for aliquotas in pedido.anos),
            avisos=avisos_do_pedido(enquadramentos),
        )

    def _comparar(self, pedido: PedidoComparativo, aliquotas: AliquotasDoAno) -> ComparativoDoAno:
        calculado = self._calculadora.calcular(operacao_do_mes(pedido, aliquotas))
        return comparar_ano(pedido, aliquotas, apurar_iva(pedido, aliquotas, calculado))
