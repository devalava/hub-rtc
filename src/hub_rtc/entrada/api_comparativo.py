"""Rota do comparativo regime atual x reforma (optante do Simples Nacional)."""

from decimal import ROUND_HALF_EVEN, Decimal
from typing import Protocol

from fastapi import APIRouter
from pydantic import BaseModel, Field

from hub_rtc.dominio.comparativo import (
    AliquotasDoAno,
    CenarioDoAno,
    ComparativoDoAno,
    Compra,
    Iva,
    ParDeTributos,
    PedidoComparativo,
    Receita,
    ResultadoComparativo,
)
from hub_rtc.dominio.operacao import AliquotasNominais
from hub_rtc.dominio.simples_lc123 import Enquadramento
from hub_rtc.entrada.limites import ITENS_MAXIMOS, Numero, Pedido

QUATRO_CASAS = Decimal("0.0001")
CEM = Decimal(100)


class CasoDeUsoComparar(Protocol):
    def executar(self, pedido: PedidoComparativo) -> ResultadoComparativo: ...


class ReceitaPedido(Pedido):
    """Receita do mês de uma atividade. A classificação é a do regime regular (ex.: 200052)."""

    anexo: str
    valor: Numero
    classificacao_tributaria: str = "000001"
    tributo_local_fora_do_das: bool = False
    descricao: str = ""

    def para_dominio(self) -> Receita:
        return Receita(
            self.anexo.strip().upper(),
            self.valor,
            self.classificacao_tributaria,
            self.tributo_local_fora_do_das,
            self.descricao.strip(),
        )


class CompraPedido(Pedido):
    """Compra ou serviço tomado. gera_credito falso: uso ou consumo pessoal (sem crédito)."""

    valor: Numero
    fornecedor_do_simples: bool = False
    classificacao_tributaria: str = "000001"
    descricao: str = ""
    gera_credito: bool = True

    def para_dominio(self) -> Compra:
        return Compra(
            self.valor,
            self.fornecedor_do_simples,
            self.classificacao_tributaria,
            self.descricao.strip(),
            self.gera_credito,
        )


class AnoPedido(Pedido):
    """Alíquotas nominais do regime regular no ano e as efetivas dos fornecedores do Simples."""

    ano: int
    cbs: Numero
    ibs_estadual: Numero
    ibs_municipal: Numero
    fornecedor_simples_cbs: Numero = Decimal(0)
    fornecedor_simples_ibs: Numero = Decimal(0)

    def para_dominio(self) -> AliquotasDoAno:
        return AliquotasDoAno(
            ano=self.ano,
            nominais=AliquotasNominais(self.cbs, self.ibs_estadual, self.ibs_municipal),
            fornecedor_simples_cbs=self.fornecedor_simples_cbs,
            fornecedor_simples_ibs=self.fornecedor_simples_ibs,
        )


class PedidoComparativoCorpo(Pedido):
    receita_bruta_12_meses: Numero
    uf: str = "RJ"
    municipio: int = 3304557
    receitas: list[ReceitaPedido] = Field(max_length=ITENS_MAXIMOS)
    compras: list[CompraPedido] = Field(default=[], max_length=ITENS_MAXIMOS)
    anos: list[AnoPedido] = Field(max_length=20)
    fora_do_das: Numero = Decimal(0)

    def para_dominio(self) -> PedidoComparativo:
        return PedidoComparativo(
            receita_bruta_12_meses=self.receita_bruta_12_meses,
            uf=self.uf.strip().upper(),
            municipio=self.municipio,
            receitas=tuple(r.para_dominio() for r in self.receitas),
            anos=tuple(a.para_dominio() for a in self.anos),
            compras=tuple(c.para_dominio() for c in self.compras),
            fora_do_das=self.fora_do_das,
        )


class EnquadramentoResposta(BaseModel):
    anexo: str
    faixa: int
    aliquota_nominal: Decimal
    deducao: Decimal
    aliquota_efetiva: Decimal

    @classmethod
    def do_dominio(cls, e: Enquadramento) -> "EnquadramentoResposta":
        efetiva = e.aliquota_efetiva.quantize(QUATRO_CASAS, rounding=ROUND_HALF_EVEN)
        return cls(
            anexo=e.anexo,
            faixa=e.faixa,
            aliquota_nominal=e.aliquota_nominal,
            deducao=e.deducao,
            aliquota_efetiva=efetiva,
        )


class ParResposta(BaseModel):
    cbs: Decimal
    ibs: Decimal
    total: Decimal

    @classmethod
    def do_dominio(cls, par: ParDeTributos) -> "ParResposta":
        return cls(cbs=par.cbs, ibs=par.ibs, total=par.total)


class IvaResposta(BaseModel):
    debito: ParResposta
    credito_fornecedor_regular: ParResposta
    credito_fornecedor_simples: ParResposta
    credito: ParResposta
    a_recolher: ParResposta
    saldo_credor: ParResposta

    @classmethod
    def do_dominio(cls, iva: Iva) -> "IvaResposta":
        return cls(
            debito=ParResposta.do_dominio(iva.debito),
            credito_fornecedor_regular=ParResposta.do_dominio(iva.credito_fornecedor_regular),
            credito_fornecedor_simples=ParResposta.do_dominio(iva.credito_fornecedor_simples),
            credito=ParResposta.do_dominio(iva.credito),
            a_recolher=ParResposta.do_dominio(iva.a_recolher),
            saldo_credor=ParResposta.do_dominio(iva.saldo_credor),
        )


class CenarioResposta(BaseModel):
    """atual: DAS de hoje · simples: reforma com tudo no DAS · hibrido: IBS e CBS por fora."""

    cenario: str
    das: dict[str, Decimal]
    das_total: Decimal
    fora_do_das: Decimal
    iva: IvaResposta | None
    total: Decimal
    diferenca: Decimal
    diferenca_percentual: Decimal | None

    @classmethod
    def do_dominio(cls, cenario: CenarioDoAno, atual: CenarioDoAno) -> "CenarioResposta":
        diferenca = cenario.total - atual.total
        percentual = (
            (diferenca / atual.total * CEM).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
            if atual.total
            else None
        )
        return cls(
            cenario=cenario.cenario.value,
            das=cenario.das,
            das_total=cenario.das_total,
            fora_do_das=cenario.fora_do_das,
            iva=IvaResposta.do_dominio(cenario.iva) if cenario.iva else None,
            total=cenario.total,
            diferenca=diferenca,
            diferenca_percentual=percentual,
        )


class AnoResposta(BaseModel):
    ano: int
    fase: str
    cenarios: list[CenarioResposta]

    @classmethod
    def do_dominio(cls, ano: ComparativoDoAno) -> "AnoResposta":
        return cls(
            ano=ano.ano,
            fase=ano.fase.value,
            cenarios=[CenarioResposta.do_dominio(c, ano.atual) for c in ano.cenarios],
        )


class RespostaComparativo(BaseModel):
    enquadramentos: list[EnquadramentoResposta]
    anos: list[AnoResposta]
    avisos: list[str]

    @classmethod
    def do_dominio(cls, resultado: ResultadoComparativo) -> "RespostaComparativo":
        return cls(
            enquadramentos=[EnquadramentoResposta.do_dominio(e) for e in resultado.enquadramentos],
            anos=[AnoResposta.do_dominio(a) for a in resultado.anos],
            avisos=list(resultado.avisos),
        )


def criar_roteador_comparativo(caso_de_uso: CasoDeUsoComparar) -> APIRouter:
    roteador = APIRouter()

    @roteador.post("/api/comparativos/simples-reforma")
    def comparar(pedido: PedidoComparativoCorpo) -> RespostaComparativo:
        """Um mês do optante do Simples: tributos de hoje x reforma, de 2027 em diante (inclui a
        transição de 2029 a 2032)."""
        return RespostaComparativo.do_dominio(caso_de_uso.executar(pedido.para_dominio()))

    return roteador
