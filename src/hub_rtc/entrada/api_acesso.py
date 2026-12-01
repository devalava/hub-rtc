"""Rotas de acesso: entrar e saber quem está logado. O resto da API exige o token."""

from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Protocol

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from hub_rtc.dominio.acesso import TAMANHO_MAXIMO_SENHA, Sessao

_esquema = HTTPBearer(auto_error=False, description="Token devolvido por POST /api/entrar")


class CasoDeUsoEntrar(Protocol):
    def executar(self, nome: str, senha: str) -> Sessao: ...


class CasoDeUsoIdentificar(Protocol):
    def executar(self, token: str) -> str: ...


class PedidoEntrada(BaseModel):
    usuario: str = Field(max_length=64)
    senha: str = Field(max_length=TAMANHO_MAXIMO_SENHA)


class RespostaSessao(BaseModel):
    usuario: str
    token: str
    expira_em: datetime


class RespostaEu(BaseModel):
    usuario: str


def criar_exigir_login(identificar: CasoDeUsoIdentificar) -> Callable[..., str]:
    """Dependência do FastAPI: recusa com 401 quem não manda um token válido."""

    def exigir_login(
        credenciais: Annotated[HTTPAuthorizationCredentials | None, Depends(_esquema)],
    ) -> str:
        return identificar.executar(credenciais.credentials if credenciais else "")

    return exigir_login


def criar_roteador_acesso(entrar: CasoDeUsoEntrar, exigir_login: Callable[..., str]) -> APIRouter:
    roteador = APIRouter()

    @roteador.post("/api/entrar")
    def fazer_login(pedido: PedidoEntrada) -> RespostaSessao:
        sessao = entrar.executar(pedido.usuario, pedido.senha)
        return RespostaSessao(
            usuario=sessao.usuario, token=sessao.token, expira_em=sessao.expira_em
        )

    @roteador.get("/api/eu")
    def quem_sou_eu(usuario: Annotated[str, Depends(exigir_login)]) -> RespostaEu:
        return RespostaEu(usuario=usuario)

    return roteador
