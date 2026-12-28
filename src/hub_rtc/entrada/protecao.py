"""Proteções que valem para todo pedido: cabeçalhos de segurança e tamanho máximo do envio."""

import asyncio
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from fastapi.responses import JSONResponse

from hub_rtc.dominio.perfil import TAMANHO_MAXIMO_DA_FOTO

Mensagem = MutableMapping[str, Any]
Receber = Callable[[], Awaitable[Mensagem]]
Enviar = Callable[[Mensagem], Awaitable[None]]
App = Callable[[MutableMapping[str, Any], Receber, Enviar], Awaitable[None]]

# Pedidos comuns são pequenos (500 lançamentos ficam perto de 200 KB). Só o envio de arquivo é
# maior: o XML de 5 MB em base64 (cerca de 6,7 MB), e poucos de cada vez.
TAMANHO_MAXIMO_DO_ENVIO = 512 * 1024
TAMANHO_MAXIMO_DE_ARQUIVO = 8 * 1024 * 1024
ENVIOS_DE_ARQUIVO_SIMULTANEOS = 4
PRAZO_DE_LEITURA_SEGUNDOS = 60
ROTAS_DE_ARQUIVO = ("/api/documentos/xml", "/api/danfse", "/api/calculos/regime-regular/lote")
# Fora das rotas de arquivo: a foto tem teto próprio, menor, e não disputa as vagas do XML.
ROTA_DA_FOTO = "/api/eu/foto"
# As telas têm script e estilo na própria página; o PDF do DANFSe abre por um endereço blob.
POLITICA_DE_CONTEUDO = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; connect-src 'self'; frame-src 'self' blob:; "
    "object-src 'self' blob:; base-uri 'none'; form-action 'self'; frame-ancestors 'self'"
)
CABECALHOS = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"SAMEORIGIN"),
    (b"referrer-policy", b"no-referrer"),
    (b"strict-transport-security", b"max-age=31536000"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
)
# A documentação automática (/docs) carrega a tela de um CDN.
SEM_POLITICA = ("/docs",)


def _com_cabecalhos(caminho: str, send: Enviar) -> Enviar:
    extras = list(CABECALHOS)
    if not caminho.startswith(SEM_POLITICA):
        extras.append((b"content-security-policy", POLITICA_DE_CONTEUDO.encode()))
    if caminho.startswith("/api/"):
        extras.append((b"cache-control", b"no-store"))

    async def enviar(mensagem: Mensagem) -> None:
        if mensagem["type"] == "http.response.start":
            mensagem["headers"] = [*mensagem.get("headers", []), *extras]
        await send(mensagem)

    return enviar


async def _ler_ate(receive: Receber, limite: int) -> list[Mensagem] | None:
    """Lê o corpo antes da rota; None se passar do limite, sem encher a memória."""
    partes: list[Mensagem] = []
    total = 0
    while True:
        parte = await receive()
        partes.append(parte)
        total += len(parte.get("body", b""))
        if total > limite:
            return None
        if parte["type"] != "http.request" or not parte.get("more_body", False):
            return partes


def _recusa(status: int, erro: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"erro": erro})


class Protecao:
    def __init__(self, app: App) -> None:
        self._app = app
        self._vagas = asyncio.Semaphore(ENVIOS_DE_ARQUIVO_SIMULTANEOS)

    async def __call__(
        self, scope: MutableMapping[str, Any], receive: Receber, send: Enviar
    ) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        enviar = _com_cabecalhos(scope["path"], send)
        if scope["path"] in ROTAS_DE_ARQUIVO:
            async with self._vagas:
                await self._limitar(scope, receive, enviar, TAMANHO_MAXIMO_DE_ARQUIVO)
        else:
            na_foto = scope["path"] == ROTA_DA_FOTO
            limite = TAMANHO_MAXIMO_DA_FOTO if na_foto else TAMANHO_MAXIMO_DO_ENVIO
            await self._limitar(scope, receive, enviar, limite)

    async def _limitar(  # noqa: PLR0913, PLR0917 (os três do ASGI mais o limite)
        self, scope: MutableMapping[str, Any], receive: Receber, enviar: Enviar, limite: int
    ) -> None:
        try:
            partes = await asyncio.wait_for(_ler_ate(receive, limite), PRAZO_DE_LEITURA_SEGUNDOS)
        except TimeoutError:
            await _recusa(408, "O envio demorou demais.")(scope, receive, enviar)
            return
        if partes is None:
            await _recusa(413, "O envio é grande demais.")(scope, receive, enviar)
            return

        async def receber() -> Mensagem:
            return partes.pop(0) if partes else await receive()

        await self._app(scope, receber, enviar)
