"""Teto de pedidos por minuto, contra cliques e envios repetidos em excesso."""

import json
import time
from collections.abc import Callable

from hub_rtc.entrada.protecao import App, Enviar, Mensagem, Receber

PEDIDOS_POR_MINUTO = 600
JANELA_SEGUNDOS = 60
MAXIMO_DE_CHAVES = 10_000
MENSAGEM = "Muitos pedidos em pouco tempo. Aguarde um minuto e tente de novo."
CORPO = json.dumps({"erro": MENSAGEM}).encode()


def _chave(scope: Mensagem) -> str:
    cabecalhos: dict[bytes, bytes] = dict(scope["headers"])
    sessao = cabecalhos.get(b"authorization")
    if sessao:
        return sessao.decode("latin-1")
    repassado = cabecalhos.get(b"cf-connecting-ip") or cabecalhos.get(b"x-forwarded-for")
    if repassado:
        return repassado.decode("latin-1").split(",")[0].strip()[:64]
    cliente = scope.get("client") or ("", 0)
    return str(cliente[0])


class LimiteDePedidos:
    def __init__(
        self,
        app: App,
        por_minuto: int = PEDIDOS_POR_MINUTO,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        self._app = app
        self._por_minuto = por_minuto
        self._relogio = relogio
        self._pedidos: dict[str, list[float]] = {}

    def _permite(self, chave: str) -> bool:
        agora = self._relogio()
        if len(self._pedidos) > MAXIMO_DE_CHAVES:
            self._pedidos = {
                k: v for k, v in self._pedidos.items() if v and agora - v[-1] < JANELA_SEGUNDOS
            }
        recentes = [t for t in self._pedidos.get(chave, []) if agora - t < JANELA_SEGUNDOS]
        permitido = len(recentes) < self._por_minuto
        if permitido:
            recentes.append(agora)
        self._pedidos[chave] = recentes
        return permitido

    async def __call__(self, scope: Mensagem, receive: Receber, send: Enviar) -> None:
        dentro = scope["type"] == "http" and scope["path"].startswith("/api/")
        if dentro and not self._permite(_chave(scope)):
            cabecalhos = [
                (b"content-type", b"application/json; charset=utf-8"),
                (b"retry-after", str(JANELA_SEGUNDOS).encode()),
                (b"content-length", str(len(CORPO)).encode()),
            ]
            await send({"type": "http.response.start", "status": 429, "headers": cabecalhos})
            await send({"type": "http.response.body", "body": CORPO})
            return
        await self._app(scope, receive, send)
