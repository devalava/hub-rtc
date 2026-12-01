"""Rota do DANFSe: recebe o XML da NFS-e e devolve o PDF."""

from typing import Annotated, Protocol

from fastapi import APIRouter, Query, Request, Response
from fastapi.concurrency import run_in_threadpool

from hub_rtc.dominio.danfse import (
    MENSAGEM_XML_GRANDE,
    TAMANHO_MAXIMO_XML,
    PedidoDanfse,
    SituacaoNota,
)
from hub_rtc.dominio.erros import OperacaoInvalida


class CasoDeUsoGerarDanfse(Protocol):
    def executar(self, pedido: PedidoDanfse) -> bytes: ...


async def _ler_xml(request: Request) -> bytes:
    """Lê o corpo aos poucos e para no limite, sem encher a memória com um envio gigante."""
    corpo = bytearray()
    async for pedaco in request.stream():
        corpo += pedaco
        if len(corpo) > TAMANHO_MAXIMO_XML:
            raise OperacaoInvalida(MENSAGEM_XML_GRANDE)
    return bytes(corpo)


def criar_roteador_danfse(caso_de_uso: CasoDeUsoGerarDanfse) -> APIRouter:
    roteador = APIRouter()

    @roteador.post(
        "/api/danfse",
        response_class=Response,
        responses={200: {"content": {"application/pdf": {}}, "description": "DANFSe em PDF"}},
    )
    async def gerar_danfse(
        request: Request,
        situacao: Annotated[
            SituacaoNota, Query(description="0 válida, 1 substituída, 2 cancelada")
        ] = SituacaoNota.VALIDA,
        canhoto: Annotated[bool, Query(description="Imprime o canhoto (recibo)")] = True,
    ) -> Response:
        """Gera o PDF do DANFSe. Corpo: o XML completo da NFS-e nacional (application/xml)."""
        pedido = PedidoDanfse(await _ler_xml(request), situacao, canhoto)
        pdf = await run_in_threadpool(caso_de_uso.executar, pedido)
        return Response(
            content=pdf,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="danfse.pdf"'},
        )

    return roteador
