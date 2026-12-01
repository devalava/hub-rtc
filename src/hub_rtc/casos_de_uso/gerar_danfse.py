from hub_rtc.dominio.danfse import PedidoDanfse
from hub_rtc.portas.gerador_danfse import GeradorDanfse


class GerarDanfse:
    def __init__(self, gerador: GeradorDanfse) -> None:
        self._gerador = gerador

    def executar(self, pedido: PedidoDanfse) -> bytes:
        return self._gerador.gerar(pedido)
