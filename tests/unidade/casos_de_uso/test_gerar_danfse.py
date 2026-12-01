from hub_rtc.casos_de_uso.gerar_danfse import GerarDanfse
from hub_rtc.dominio.danfse import PedidoDanfse


class GeradorFalso:
    def __init__(self) -> None:
        self.recebido: PedidoDanfse | None = None

    def gerar(self, pedido: PedidoDanfse) -> bytes:
        self.recebido = pedido
        return b"%PDF-falso"


def test_entrega_o_pedido_ao_gerador_e_devolve_o_pdf() -> None:
    gerador = GeradorFalso()
    pedido = PedidoDanfse(b"<NFSe/>")

    assert GerarDanfse(gerador).executar(pedido) == b"%PDF-falso"
    assert gerador.recebido is pedido
