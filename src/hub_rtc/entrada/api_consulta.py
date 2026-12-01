"""Rotas de consulta: NCM, NBS e classificação tributária, direto dos dados abertos do motor."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Protocol

from fastapi import APIRouter, Query
from pydantic import BaseModel

from hub_rtc.dominio.consulta import (
    ConsultaDeNbs,
    DetalheDaClassificacao,
    Nomenclatura,
)


class CasoDeUsoConsultar(Protocol):
    def ncm(self, codigo: str, data: date) -> Nomenclatura: ...

    def nbs(self, codigo: str, data: date) -> ConsultaDeNbs: ...

    def classificacao(self, codigo: str, data: date) -> DetalheDaClassificacao: ...


class NomenclaturaResposta(BaseModel):
    codigo: str
    descricoes: list[str]
    imposto_seletivo: bool

    @classmethod
    def do_dominio(cls, nomenclatura: Nomenclatura) -> "NomenclaturaResposta":
        return cls(
            codigo=nomenclatura.codigo,
            descricoes=list(nomenclatura.descricoes),
            imposto_seletivo=nomenclatura.tributada_pelo_imposto_seletivo,
        )


class ClassificacaoDaNbsResposta(BaseModel):
    codigo: str
    descricao: str
    cst: str


class NbsResposta(NomenclaturaResposta):
    classificacoes: list[ClassificacaoDaNbsResposta]


class ClassificacaoResposta(BaseModel):
    codigo: str
    descricao: str
    tratamento: str
    nomenclatura: str
    reducao_cbs: Decimal
    reducao_ibs_uf: Decimal
    reducao_ibs_municipal: Decimal


Codigo = Annotated[str, Query(min_length=1, max_length=20)]
Data = Annotated[date | None, Query(description="Padrão: hoje")]


def criar_roteador_consulta(caso_de_uso: CasoDeUsoConsultar) -> APIRouter:
    roteador = APIRouter(prefix="/api/consulta")

    @roteador.get("/ncm")
    def ncm(codigo: Codigo, data: Data = None) -> NomenclaturaResposta:
        """Descrição da NCM (4 a 8 dígitos) e se o Imposto Seletivo incide."""
        return NomenclaturaResposta.do_dominio(caso_de_uso.ncm(codigo, data or date.today()))

    @roteador.get("/nbs")
    def nbs(codigo: Codigo, data: Data = None) -> NbsResposta:
        """Descrição da NBS (9 dígitos) e as classificações tributárias que o motor aceita nela."""
        consulta = caso_de_uso.nbs(codigo, data or date.today())
        return NbsResposta(
            **NomenclaturaResposta.do_dominio(consulta.nomenclatura).model_dump(),
            classificacoes=[
                ClassificacaoDaNbsResposta(codigo=c.codigo, descricao=c.descricao, cst=c.cst)
                for c in consulta.classificacoes
            ],
        )

    @roteador.get("/classificacao")
    def classificacao(codigo: Codigo, data: Data = None) -> ClassificacaoResposta:
        """Tratamento tributário e reduções de uma classificação (cClassTrib)."""
        detalhe = caso_de_uso.classificacao(codigo, data or date.today())
        return ClassificacaoResposta(
            codigo=detalhe.codigo,
            descricao=detalhe.descricao,
            tratamento=detalhe.tratamento,
            nomenclatura=detalhe.nomenclatura,
            reducao_cbs=detalhe.reducao_cbs,
            reducao_ibs_uf=detalhe.reducao_ibs_uf,
            reducao_ibs_municipal=detalhe.reducao_ibs_municipal,
        )

    return roteador
