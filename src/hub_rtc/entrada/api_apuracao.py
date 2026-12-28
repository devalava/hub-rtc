"""Rota da apuração do mês de IBS e CBS por lançamentos (prestados, tomados e compras)."""

from decimal import Decimal
from typing import Protocol

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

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
from hub_rtc.dominio.historico import CalculoFeito, TipoDeCalculo
from hub_rtc.dominio.operacao import AliquotasNominais
from hub_rtc.dominio.regime_atual import (
    ComparacaoComHoje,
    RegimeAtual,
    RegimeDeHoje,
    TributosDeHoje,
)
from hub_rtc.entrada.api_comparativo import IvaResposta
from hub_rtc.entrada.limites import ITENS_MAXIMOS, Numero, Pedido
from hub_rtc.entrada.registro import Registrador, anotar, reais


class CasoDeUsoApurar(Protocol):
    def executar(self, pedido: PedidoApuracao) -> ResultadoApuracao: ...


class LancamentoPedido(Pedido):
    """prestado: débito · tomado e compra: crédito (gera_credito falso para uso pessoal)."""

    tipo: TipoDeLancamento
    valor: Numero
    descricao: str = ""
    classificacao_tributaria: str = CLASSIFICACAO_INTEGRAL
    fornecedor_do_simples: bool = False
    gera_credito: bool = True
    mercadoria: bool = False

    def para_dominio(self) -> Lancamento:
        return Lancamento(
            tipo=self.tipo,
            valor=self.valor,
            descricao=self.descricao.strip(),
            classificacao_tributaria=self.classificacao_tributaria.strip(),
            fornecedor_do_simples=self.fornecedor_do_simples,
            gera_credito=self.gera_credito,
            mercadoria=self.mercadoria,
        )


class HojePedido(Pedido):
    """Regime de hoje, para comparar: alíquotas em %; ISS fixo em R$ no mês (substitui a
    alíquota); ICMS efetivo, já descontado o crédito das entradas."""

    regime: RegimeAtual
    aliquota_iss: Numero = Decimal(0)
    iss_fixo_mensal: Numero | None = None
    aliquota_icms: Numero = Decimal(0)

    def para_dominio(self) -> RegimeDeHoje:
        return RegimeDeHoje(
            self.regime, self.aliquota_iss, self.iss_fixo_mensal, self.aliquota_icms
        )


class AnoApuracaoPedido(Pedido):
    """Alíquotas nominais do ano (%) e as efetivas dos fornecedores do Simples no DAS (%)."""

    ano: int
    cbs: Numero
    ibs_estadual: Numero
    ibs_municipal: Numero
    fornecedor_simples_cbs: Numero = Decimal(0)
    fornecedor_simples_ibs: Numero = Decimal(0)

    def para_dominio(self) -> AnoDaApuracao:
        return AnoDaApuracao(
            ano=self.ano,
            nominais=AliquotasNominais(self.cbs, self.ibs_estadual, self.ibs_municipal),
            fornecedor_simples_cbs=self.fornecedor_simples_cbs,
            fornecedor_simples_ibs=self.fornecedor_simples_ibs,
        )


class PedidoApuracaoCorpo(Pedido):
    """empresa e cnpj só identificam a apuração no histórico: não entram na conta."""

    empresa: str = Field("", max_length=120)
    cnpj: str = Field("", max_length=18)
    uf: str = "RJ"
    municipio: int = 3304557
    lancamentos: list[LancamentoPedido] = Field(max_length=ITENS_MAXIMOS + 1)
    anos: list[AnoApuracaoPedido] = Field(max_length=20)
    hoje: HojePedido | None = None

    def para_dominio(self) -> PedidoApuracao:
        return PedidoApuracao(
            uf=self.uf.strip().upper(),
            municipio=self.municipio,
            lancamentos=tuple(x.para_dominio() for x in self.lancamentos),
            anos=tuple(a.para_dominio() for a in self.anos),
            hoje=self.hoje.para_dominio() if self.hoje else None,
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


class TributosDeHojeResposta(BaseModel):
    pis: Decimal
    cofins: Decimal
    iss: Decimal
    icms: Decimal
    total: Decimal

    @classmethod
    def do_dominio(cls, t: TributosDeHoje) -> "TributosDeHojeResposta":
        return cls(pis=t.pis, cofins=t.cofins, iss=t.iss, icms=t.icms, total=t.total)


class ComparacaoResposta(BaseModel):
    """hoje: tributos de hoje no mês · restantes: o ISS e o ICMS que ainda se pagam no ano ·
    reforma_total: restantes mais IBS e CBS a recolher."""

    hoje: TributosDeHojeResposta
    restantes: TributosDeHojeResposta
    ibs_cbs_a_recolher: Decimal
    reforma_total: Decimal
    diferenca: Decimal
    diferenca_percentual: Decimal | None

    @classmethod
    def do_dominio(cls, c: ComparacaoComHoje) -> "ComparacaoResposta":
        return cls(
            hoje=TributosDeHojeResposta.do_dominio(c.hoje),
            restantes=TributosDeHojeResposta.do_dominio(c.restantes),
            ibs_cbs_a_recolher=c.ibs_cbs_a_recolher,
            reforma_total=c.reforma_total,
            diferenca=c.diferenca,
            diferenca_percentual=c.diferenca_percentual,
        )


class AnoApuracaoResposta(BaseModel):
    ano: int
    valor_por_tipo: dict[str, Decimal]
    iva: IvaResposta
    lancamentos: list[LancamentoResposta]
    comparacao: ComparacaoResposta | None

    @classmethod
    def do_dominio(cls, ano: ApuracaoDoAno) -> "AnoApuracaoResposta":
        return cls(
            ano=ano.ano,
            valor_por_tipo={t.value: ano.valor_por_tipo(t) for t in TipoDeLancamento},
            iva=IvaResposta.do_dominio(ano.iva),
            lancamentos=[LancamentoResposta.do_dominio(x) for x in ano.lancamentos],
            comparacao=ComparacaoResposta.do_dominio(ano.comparacao) if ano.comparacao else None,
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


def _resumo(pedido: PedidoApuracaoCorpo, resposta: RespostaApuracao) -> str:
    """Ex.: 'Construtora · 4 lançamento(s) · 2029: a recolher R$ 1.234,00'."""
    partes = [
        pedido.empresa.strip() or pedido.cnpj.strip(),
        f"{len(pedido.lancamentos)} lançamento(s)",
    ]
    if resposta.anos:
        ano = resposta.anos[len(resposta.anos) // 2]  # o ano do meio da transição
        partes.append(f"{ano.ano}: a recolher {reais(ano.iva.a_recolher.total)}")
    return " · ".join(p for p in partes if p)


def _calculo_da_apuracao(pedido: PedidoApuracaoCorpo, resposta: RespostaApuracao) -> CalculoFeito:
    return CalculoFeito(
        TipoDeCalculo.APURACAO,
        _resumo(pedido, resposta),
        pedido.model_dump_json(),
        resposta.model_dump_json(),
    )


def criar_roteador_apuracao(
    caso_de_uso: CasoDeUsoApurar, registrador: Registrador | None = None
) -> APIRouter:
    roteador = APIRouter()

    @roteador.post("/api/apuracoes/ibs-cbs")
    def apurar(pedido: PedidoApuracaoCorpo, request: Request) -> RespostaApuracao:
        """Apuração do mês: débito dos serviços prestados menos crédito dos tomados e compras.
        Com "hoje" (Lucro Presumido ou Real), compara cada ano com os tributos de hoje.
        Fica guardada no histórico, com a empresa e o CNPJ informados."""
        resposta = RespostaApuracao.do_dominio(caso_de_uso.executar(pedido.para_dominio()))
        anotar(registrador, request, _calculo_da_apuracao(pedido, resposta))
        return resposta

    return roteador
