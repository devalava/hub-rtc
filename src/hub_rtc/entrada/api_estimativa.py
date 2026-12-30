"""Estimativa do IBS (2029 em diante): todos leem; só o administrador escolhe, pelo próprio Hub."""

from collections.abc import Callable
from typing import Literal, Protocol

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from hub_rtc.dominio.acesso import Usuario


class GuardaDaEstimativa(Protocol):
    def ler(self) -> str: ...

    def guardar(self, valor: str) -> None: ...


class Estimativa(BaseModel):
    ibs_cheio: Literal["17.7", "18.7"]


def criar_roteador_estimativa(
    guarda: GuardaDaEstimativa,
    exigir_login: Callable[..., Usuario],
    exigir_admin: Callable[..., Usuario],
) -> APIRouter:
    roteador = APIRouter()

    @roteador.get("/api/estimativa-ibs", dependencies=[Depends(exigir_login)])
    def ler() -> Estimativa:
        return Estimativa.model_validate({"ibs_cheio": guarda.ler()})

    @roteador.put("/api/admin/estimativa-ibs", dependencies=[Depends(exigir_admin)])
    def escolher(pedido: Estimativa) -> Estimativa:
        guarda.guardar(pedido.ibs_cheio)
        return pedido

    return roteador
