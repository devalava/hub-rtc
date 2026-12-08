"""Rota da apuração do mês de IBS e CBS por lançamentos (prestados, tomados e compras)."""

from decimal import Decimal
from typing import Protocol

from fastapi import APIRouter
from pydantic import BaseModel

from hub_rtc.dominio.apuracao import (
    CLASSIFICACAO_INTEGRAL,
    AnoDaApuracao,
    ApuracaoDoAno,
    Lancamento,
    LancamentoApurado,
    PedidoApuracao,
    ResultadoApuracao,
    TipoDeLancamento,
)
from hub_rtc.dominio.operacao import AliquotasNominais
from hub_rtc.entrada.api_comparativo import IvaResposta


class CasoDeUsoApurar(Protocol):
    def executar(self, pedido: PedidoApuracao) -> ResultadoApuracao: ...


class LancamentoPedido(BaseModel):
    """prestado: débito · tomado e compra: crédito (gera_credito falso para uso pessoal)."""

    tipo: TipoDeLancamento
    valor: Decimal
    descricao: str = ""
    classificacao_tributaria: str = CLASSIFICACAO_INTEGRAL
    fornecedor_do_simples: bool = False
    gera_credito: bool = True

    def para_dominio(self) -> Lancamento:
        return Lancamento(
            tipo=self.tipo,
            valor=self.valor,
            descricao=self.descricao.strip(),
            classificacao_tributaria=self.classificacao_tributaria.strip(),
            fornecedor_do_simples=self.fornecedor_do_simples,
            gera_credito=self.gera_credito,
        )


class AnoApuracaoPedido(BaseModel):
    """Alíquotas nominais do ano (%) e as efetivas dos fornecedores do Simples no DAS (%)."""

    ano: int
    cbs: Decimal
    ibs_estadual: Decimal
    ibs_municipal: Decimal
    fornecedor_simples_cbs: Decimal = Decimal(0)
    fornecedor_simples_ibs: Decimal = Decimal(0)

    def para_dominio(self) -> AnoDaApuracao:
        return AnoDaApuracao(
            ano=self.ano,
            nominais=AliquotasNominais(self.cbs, self.ibs_estadual, self.ibs_municipal),
            fornecedor_simples_cbs=self.fornecedor_simples_cbs,
            fornecedor_simples_ibs=self.fornecedor_simples_ibs,
        )


class PedidoApuracaoCorpo(BaseModel):
    uf: str = "RJ"
    municipio: int = 3304557
    lancamentos: list[LancamentoPedido]
    anos: list[AnoApuracaoPedido]

    def para_dominio(self) -> PedidoApuracao:
        return PedidoApuracao(
            uf=self.uf.strip().upper(),
            municipio=self.municipio,
            lancamentos=tuple(x.para_dominio() for x in self.lancamentos),
            anos=tuple(a.para_dominio() for a in self.anos),
        )


class LancamentoResposta(BaseModel):
    """efeito: debito, credito, credito_simples (o que o fornecedor pagou no DAS) ou
    sem_credito."""

    tipo: str
    descricao: str
    valor: Decimal
    classificacao_tributaria: str
    efeito: str
    cbs: Decimal
    ibs: Decimal
    total: Decimal

    @classmethod
    def do_dominio(cls, apurado: LancamentoApurado) -> "LancamentoResposta":
        lanc = apurado.lancamento
        return cls(
            tipo=lanc.tipo.value,
            descricao=lanc.descricao,
            valor=lanc.valor,
            classificacao_tributaria=lanc.classificacao_tributaria,
            efeito=apurado.efeito.value,
            cbs=apurado.tributos.cbs,
            ibs=apurado.tributos.ibs,
            total=apurado.tributos.total,
        )


class AnoApuracaoResposta(BaseModel):
    ano: int
    valor_por_tipo: dict[str, Decimal]
    iva: IvaResposta
    lancamentos: list[LancamentoResposta]

    @classmethod
    def do_dominio(cls, ano: ApuracaoDoAno) -> "AnoApuracaoResposta":
        return cls(
            ano=ano.ano,
            valor_por_tipo={t.value: ano.valor_por_tipo(t) for t in TipoDeLancamento},
            iva=IvaResposta.do_dominio(ano.iva),
            lancamentos=[LancamentoResposta.do_dominio(x) for x in ano.lancamentos],
        )


class RespostaApuracao(BaseModel):
    anos: list[AnoApuracaoResposta]
    avisos: list[str]

    @classmethod
    def do_dominio(cls, resultado: ResultadoApuracao) -> "RespostaApuracao":
        return cls(
            anos=[AnoApuracaoResposta.do_dominio(a) for a in resultado.anos],
            avisos=list(resultado.avisos),
        )


def criar_roteador_apuracao(caso_de_uso: CasoDeUsoApurar) -> APIRouter:
    roteador = APIRouter()

    @roteador.post("/api/apuracoes/ibs-cbs")
    def apurar(pedido: PedidoApuracaoCorpo) -> RespostaApuracao:
        """Apuração do mês: débito dos serviços prestados menos crédito dos tomados e compras."""
        return RespostaApuracao.do_dominio(caso_de_uso.executar(pedido.para_dominio()))

    return roteador
