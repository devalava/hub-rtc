"""Rotas do histórico: lista e detalhe dos cálculos já feitos (cada um vê os seus)."""

import json
from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Any, Protocol

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from hub_rtc.dominio.acesso import Usuario
from hub_rtc.dominio.historico import (
    TAMANHO_DA_PAGINA,
    TAMANHO_MAXIMO_DA_PAGINA,
    FiltroDoHistorico,
    ItemDoHistorico,
    PaginaDoHistorico,
    RegistroCompleto,
    TipoDeCalculo,
)


class CasoDeUsoConsultarHistorico(Protocol):
    def listar(self, quem: Usuario, filtro: FiltroDoHistorico) -> PaginaDoHistorico: ...

    def obter(self, quem: Usuario, identificador: int) -> RegistroCompleto: ...


class ItemResposta(BaseModel):
    id: int
    feito_em: datetime
    usuario: str
    tipo: TipoDeCalculo
    resumo: str
    versao_do_motor: str

    @classmethod
    def do_dominio(cls, item: ItemDoHistorico) -> "ItemResposta":
        return cls(
            id=item.id,
            feito_em=item.feito_em,
            usuario=item.usuario,
            tipo=item.tipo,
            resumo=item.resumo,
            versao_do_motor=item.versao_do_motor,
        )


class FiltroQuery(BaseModel):
    tipo: TipoDeCalculo | None = None
    usuario: str | None = Field(None, description="Só para administradores")
    antes_do_id: int | None = Field(None, description="Continua depois deste id")
    limite: int = Field(TAMANHO_DA_PAGINA, ge=1, le=TAMANHO_MAXIMO_DA_PAGINA)

    def para_dominio(self) -> FiltroDoHistorico:
        return FiltroDoHistorico(self.usuario or None, self.tipo, self.antes_do_id, self.limite)


class PaginaResposta(BaseModel):
    itens: list[ItemResposta]
    proximo: int | None


class DetalheResposta(ItemResposta):
    pedido: Any
    resposta: Any


def criar_roteador_historico(
    consultar: CasoDeUsoConsultarHistorico, exigir_login: Callable[..., Usuario]
) -> APIRouter:
    roteador = APIRouter(prefix="/api/historico")

    @roteador.get("")
    def listar(
        quem: Annotated[Usuario, Depends(exigir_login)], filtro: Annotated[FiltroQuery, Query()]
    ) -> PaginaResposta:
        pagina = consultar.listar(quem, filtro.para_dominio())
        return PaginaResposta(
            itens=[ItemResposta.do_dominio(i) for i in pagina.itens], proximo=pagina.proximo
        )

    @roteador.get("/{identificador}")
    def detalhar(
        identificador: int, quem: Annotated[Usuario, Depends(exigir_login)]
    ) -> DetalheResposta:
        """O pedido e a resposta exatamente como foram, para conferir ou refazer o cálculo."""
        registro = consultar.obter(quem, identificador)
        return DetalheResposta(
            **ItemResposta.do_dominio(registro.item).model_dump(),
            pedido=json.loads(registro.pedido),
            resposta=json.loads(registro.resposta),
        )

    return roteador
