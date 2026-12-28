"""Rotas de acesso: entrar e saber quem está logado. O resto da API exige o token."""

import asyncio
from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Protocol
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from hub_rtc.dominio.acesso import TAMANHO_MAXIMO_SENHA, Sessao, Usuario
from hub_rtc.dominio.erros import AcessoNegado

# Cada conferência de senha custa memória e processador.
LOGINS_SIMULTANEOS = 4
_esquema = HTTPBearer(auto_error=False, description="Token devolvido por POST /api/entrar")


class CasoDeUsoEntrar(Protocol):
    def executar(self, nome: str, senha: str) -> Sessao: ...


class CasoDeUsoIdentificar(Protocol):
    def executar(self, token: str) -> Usuario: ...


class PedidoEntrada(BaseModel):
    usuario: str = Field(max_length=64)
    senha: str = Field(max_length=TAMANHO_MAXIMO_SENHA)


class CasoDeUsoTrocarSenha(Protocol):
    def executar(self, nome: str, senha_atual: str, senha_nova: str) -> Sessao: ...


class PedidoTrocaDeSenha(BaseModel):
    senha_atual: str = Field(max_length=TAMANHO_MAXIMO_SENHA)
    senha_nova: str = Field(max_length=TAMANHO_MAXIMO_SENHA)


class RespostaSessao(BaseModel):
    usuario: str
    token: str
    expira_em: datetime


class RespostaEu(BaseModel):
    usuario: str
    admin: bool


def criar_exigir_login(identificar: CasoDeUsoIdentificar) -> Callable[..., Usuario]:
    """Dependência do FastAPI: recusa com 401 quem não manda um token válido."""

    def exigir_login(
        request: Request,
        credenciais: Annotated[HTTPAuthorizationCredentials | None, Depends(_esquema)],
    ) -> Usuario:
        usuario = identificar.executar(credenciais.credentials if credenciais else "")
        request.state.usuario = usuario.nome  # o histórico guarda quem fez o cálculo
        return usuario

    return exigir_login


def _conferir_origem(request: Request) -> None:
    """A administração só vale vinda do próprio Hub, não de outro site (ex.: GitHub Pages)."""
    origem = request.headers.get("origin")
    if origem is None:
        return  # não é um navegador numa página de outro site (ex.: curl, o próprio comando)
    destinos = {request.headers.get("host"), request.headers.get("x-forwarded-host")}
    if urlparse(origem).netloc not in destinos:
        raise AcessoNegado(
            "A administração só funciona pelo endereço do próprio sistema, não pelo GitHub Pages."
        )


def criar_exigir_admin(exigir_login: Callable[..., Usuario]) -> Callable[..., Usuario]:
    """Dependência do FastAPI: só administrador, e só vindo do próprio Hub."""

    def exigir_admin(
        request: Request, usuario: Annotated[Usuario, Depends(exigir_login)]
    ) -> Usuario:
        _conferir_origem(request)
        if not usuario.admin:
            raise AcessoNegado("Só administradores podem fazer isso.")
        return usuario

    return exigir_admin


def criar_roteador_acesso(
    entrar: CasoDeUsoEntrar,
    exigir_login: Callable[..., Usuario],
    trocar_senha: CasoDeUsoTrocarSenha | None = None,
) -> APIRouter:
    roteador = APIRouter()
    vagas = asyncio.Semaphore(LOGINS_SIMULTANEOS)

    @roteador.post("/api/entrar")
    async def fazer_login(pedido: PedidoEntrada) -> RespostaSessao:
        # A fila espera aqui, sem ocupar as threads que atendem o resto do Hub.
        async with vagas:
            sessao = await run_in_threadpool(entrar.executar, pedido.usuario, pedido.senha)
        return RespostaSessao(
            usuario=sessao.usuario, token=sessao.token, expira_em=sessao.expira_em
        )

    @roteador.get("/api/eu")
    def quem_sou_eu(usuario: Annotated[Usuario, Depends(exigir_login)]) -> RespostaEu:
        return RespostaEu(usuario=usuario.nome, admin=usuario.admin)

    if trocar_senha is not None:

        @roteador.post("/api/eu/senha")
        def trocar_a_minha_senha(
            pedido: PedidoTrocaDeSenha, usuario: Annotated[Usuario, Depends(exigir_login)]
        ) -> RespostaSessao:
            sessao = trocar_senha.executar(usuario.nome, pedido.senha_atual, pedido.senha_nova)
            return RespostaSessao(
                usuario=sessao.usuario, token=sessao.token, expira_em=sessao.expira_em
            )

    return roteador
