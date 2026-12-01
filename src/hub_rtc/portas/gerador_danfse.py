from typing import Protocol

from hub_rtc.dominio.danfse import PedidoDanfse


class GeradorDanfse(Protocol):
    """Quem sabe desenhar o DANFSe (PDF) de uma NFS-e."""

    def gerar(self, pedido: PedidoDanfse) -> bytes: ...
