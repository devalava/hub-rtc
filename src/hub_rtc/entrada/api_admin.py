"""Administração de usuários, só para administradores e só pelo próprio Hub."""

from collections.abc import Callable
from typing import Annotated, Protocol

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from hub_rtc.dominio.acesso import TAMANHO_MAXIMO_SENHA, Usuario


class CasoDeUsoAdministrar(Protocol):
    def listar(self) -> tuple[Usuario, ...]: ...

    def criar(self, nome: str, senha: str, admin: bool) -> Usuario: ...

    def trocar_senha(self, nome: str, senha: str) -> None: ...

    def definir_admin(self, nome: str, admin: bool) -> None: ...

    def remover(self, nome: str, quem_pede: str) -> None: ...


class UsuarioResposta(BaseModel):
    usuario: str
    admin: bool


class PedidoNovoUsuario(BaseModel):
    usuario: str = Field(max_length=64)
    senha: str = Field(max_length=TAMANHO_MAXIMO_SENHA)
    admin: bool = False


class PedidoNovaSenha(BaseModel):
    senha: str = Field(max_length=TAMANHO_MAXIMO_SENHA)


class PedidoPapel(BaseModel):
    admin: bool


def _resposta(usuario: Usuario) -> UsuarioResposta:
    return UsuarioResposta(usuario=usuario.nome, admin=usuario.admin)


def criar_roteador_admin(
    administrar: CasoDeUsoAdministrar, exigir_admin: Callable[..., Usuario]
) -> APIRouter:
    roteador = APIRouter(prefix="/api/admin/usuarios", dependencies=[Depends(exigir_admin)])

    @roteador.get("")
    def listar() -> list[UsuarioResposta]:
        return [_resposta(u) for u in administrar.listar()]

    @roteador.post("", status_code=201)
    def criar(pedido: PedidoNovoUsuario) -> UsuarioResposta:
        return _resposta(administrar.criar(pedido.usuario, pedido.senha, pedido.admin))

    @roteador.put("/{nome}/senha", status_code=204)
    def trocar_senha(nome: str, pedido: PedidoNovaSenha) -> Response:
        administrar.trocar_senha(nome, pedido.senha)
        return Response(status_code=204)

    @roteador.put("/{nome}/admin", status_code=204)
    def definir_papel(nome: str, pedido: PedidoPapel) -> Response:
        administrar.definir_admin(nome, pedido.admin)
        return Response(status_code=204)

    @roteador.delete("/{nome}", status_code=204)
    def remover(nome: str, quem_pede: Annotated[Usuario, Depends(exigir_admin)]) -> Response:
        administrar.remover(nome, quem_pede.nome)
        return Response(status_code=204)

    return roteador
