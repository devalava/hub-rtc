"""Adaptador HTTP do Gerador de DANFSe (motor oficial da Receita Federal)."""

import httpx

from hub_rtc.adaptadores.http_motor import requisitar
from hub_rtc.dominio.danfse import PedidoDanfse
from hub_rtc.dominio.erros import MotorIndisponivel

CAMINHO = "/api/danfse"
NOME_DO_MOTOR = "Gerador de DANFSe"
ASSINATURA_PDF = b"%PDF"


class GeradorDanfseHttp:
    def __init__(self, cliente: httpx.Client) -> None:
        self._cliente = cliente

    def gerar(self, pedido: PedidoDanfse) -> bytes:
        resposta = requisitar(
            lambda: self._cliente.post(
                CAMINHO,
                params={"stc": int(pedido.situacao), "canhoto": str(pedido.canhoto).lower()},
                content=pedido.xml,
                headers={"Content-Type": "application/xml"},
            ),
            NOME_DO_MOTOR,
        )
        if not resposta.content.startswith(ASSINATURA_PDF):
            raise MotorIndisponivel("o gerador de DANFSe devolveu algo que não é um PDF")
        return resposta.content
