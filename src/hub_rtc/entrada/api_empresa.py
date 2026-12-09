"""Rota de consulta de empresa pelo CNPJ: nome, UF, município e regime informado à Receita."""

from typing import Protocol

from fastapi import APIRouter
from pydantic import BaseModel

from hub_rtc.dominio.empresa import DadosDaEmpresa


class CasoDeUsoConsultarEmpresa(Protocol):
    def executar(self, cnpj: str) -> DadosDaEmpresa: ...


class EmpresaResposta(BaseModel):
    """regime: simples, mei, presumido, real, outro ou nao_informado (último ano informado)."""

    cnpj: str
    razao_social: str
    uf: str | None
    municipio_ibge: int | None
    situacao: str | None
    cnae_descricao: str | None
    regime: str
    ano_do_regime: int | None
    orientacao: str

    @classmethod
    def do_dominio(cls, empresa: DadosDaEmpresa) -> "EmpresaResposta":
        return cls(
            cnpj=empresa.cnpj,
            razao_social=empresa.razao_social,
            uf=empresa.uf,
            municipio_ibge=empresa.municipio_ibge,
            situacao=empresa.situacao,
            cnae_descricao=empresa.cnae_descricao,
            regime=empresa.regime.value,
            ano_do_regime=empresa.ano_do_regime,
            orientacao=empresa.orientacao,
        )


def criar_roteador_empresa(caso_de_uso: CasoDeUsoConsultarEmpresa) -> APIRouter:
    roteador = APIRouter()

    @roteador.get("/api/empresas/{cnpj}")
    def consultar(cnpj: str) -> EmpresaResposta:
        """Consulta o CNPJ na BrasilAPI (dados públicos da Receita). Só o CNPJ sai do Hub."""
        return EmpresaResposta.do_dominio(caso_de_uso.executar(cnpj))

    return roteador
