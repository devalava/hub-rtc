"""Perfil de quem está logado. O nome vem sempre do token: ninguém mexe no perfil de outro."""

from collections.abc import Callable
from typing import Annotated, Protocol

from fastapi import APIRouter, Depends, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from hub_rtc.dominio.acesso import Usuario
from hub_rtc.dominio.perfil import Perfil


class CasoDeUsoPerfil(Protocol):
    def obter(self, nome: str) -> Perfil: ...

    def foto(self, nome: str) -> tuple[bytes, str]: ...

    def salvar_foto(self, nome: str, dados: bytes) -> Perfil: ...

    def apagar_foto(self, nome: str) -> Perfil: ...

    def trocar_cor(self, nome: str) -> int: ...


class PerfilResposta(BaseModel):
    cor: int | None
    tem_foto: bool
    foto_versao: str | None


class CorResposta(BaseModel):
    cor: int


def _resposta(perfil: Perfil) -> PerfilResposta:
    return PerfilResposta(
        cor=perfil.cor, tem_foto=perfil.foto_versao is not None, foto_versao=perfil.foto_versao
    )


def criar_roteador_perfil(
    perfis: CasoDeUsoPerfil, exigir_login: Callable[..., Usuario]
) -> APIRouter:
    roteador = APIRouter(prefix="/api/eu")
    logado = Annotated[Usuario, Depends(exigir_login)]

    @roteador.get("/perfil")
    def meu_perfil(usuario: logado) -> PerfilResposta:
        return _resposta(perfis.obter(usuario.nome))

    @roteador.get("/foto", response_class=Response)
    def minha_foto(usuario: logado) -> Response:
        dados, tipo = perfis.foto(usuario.nome)
        return Response(content=dados, media_type=tipo)

    @roteador.put("/foto")
    async def enviar_foto(request: Request, usuario: logado) -> PerfilResposta:
        dados = await request.body()  # o tamanho já foi limitado em protecao.py
        return _resposta(await run_in_threadpool(perfis.salvar_foto, usuario.nome, dados))

    @roteador.delete("/foto")
    def apagar_foto(usuario: logado) -> PerfilResposta:
        return _resposta(perfis.apagar_foto(usuario.nome))

    @roteador.post("/cor")
    def trocar_cor(usuario: logado) -> CorResposta:
        return CorResposta(cor=perfis.trocar_cor(usuario.nome))

    return roteador
