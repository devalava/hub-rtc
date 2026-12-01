"""Leitura do corpo de um pedido HTTP com limite de tamanho."""

from fastapi import Request

from hub_rtc.dominio.erros import OperacaoInvalida


async def ler_corpo(request: Request, limite: int, mensagem_se_passar: str) -> bytes:
    """Lê o corpo aos poucos e para no limite, sem encher a memória com um envio gigante."""
    corpo = bytearray()
    async for pedaco in request.stream():
        corpo += pedaco
        if len(corpo) > limite:
            raise OperacaoInvalida(mensagem_se_passar)
    return bytes(corpo)
