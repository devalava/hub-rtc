"""Rotas do Simples Nacional. Traduzem JSON para o domínio e o resultado para JSON."""

from datetime import date
from decimal import Decimal
from typing import Protocol

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from hub_rtc.dominio.catalogo import AtividadeSimples
from hub_rtc.dominio.historico import CalculoFeito, TipoDeCalculo
from hub_rtc.dominio.resultado_simples import ResultadoSimples
from hub_rtc.dominio.simples_nacional import (
    NFSE,
    AliquotasEfetivas,
    AnexoAliquotas,
    IssNfse,
    ItemSimples,
    OperacaoSimples,
    ParAliquotas,
    RegimeNfse,
)
from hub_rtc.entrada.api import MemoriaResposta
from hub_rtc.entrada.limites import ITENS_MAXIMOS, Numero, Pedido
from hub_rtc.entrada.registro import Registrador, anotar, reais

# Compatibilidade: antes da NFS-e o CRT era sempre informado, com 1 por padrão.
CRT_PADRAO = 1


class CasoDeUsoCalcularSimples(Protocol):
    def executar(self, operacao: OperacaoSimples) -> ResultadoSimples: ...


class ConsultaAtividades(Protocol):
    def executar(self, data: date) -> tuple[AtividadeSimples, ...]: ...


class ParPedido(Pedido):
    cbs: Numero | None = None
    ibs: Numero | None = None

    def para_dominio(self) -> ParAliquotas:
        return ParAliquotas(cbs=self.cbs, ibs=self.ibs)


class AnexoPedido(ParPedido):
    sem_redistribuicao_iss: ParPedido | None = None

    def para_anexo(self) -> AnexoAliquotas:
        sem_redistribuicao = self.sem_redistribuicao_iss
        return AnexoAliquotas(
            par=self.para_dominio(),
            sem_redistribuicao_iss=sem_redistribuicao.para_dominio()
            if sem_redistribuicao
            else None,
        )


class AliquotasEfetivasPedido(Pedido):
    anexos: dict[str, AnexoPedido] = Field(max_length=10)
    fator_r: bool | None = None
    impedimento_sublimite: bool = False

    def para_dominio(self) -> AliquotasEfetivas:
        return AliquotasEfetivas(
            anexos={nome: anexo.para_anexo() for nome, anexo in self.anexos.items()},
            fator_r=self.fator_r,
            impedimento_sublimite=self.impedimento_sublimite,
        )


class IssPedido(Pedido):
    """NFS-e. tributacao: 1 tributável, 2 imunidade, 3 exportação, 4 não incidência.
    retencao: 1 não retido, 2 pelo tomador, 3 pelo intermediário.
    beneficio_municipal: 1 isenção, 2 redução em %, 3 redução em R$, 4 alíquota diferenciada."""

    tributacao: int | None = None
    retencao: int | None = None
    beneficio_municipal: int | None = None


class RegimeNfsePedido(Pedido):
    """NFS-e. situacao_simples: 1 não optante, 2 MEI, 3 ME/EPP, 4 opção pendente.
    regime_ibs_cbs: 1 ambos pelo Simples, 2 IBS pelo regime regular, 3 ambos pelo regular.
    regime_tributos: 1 federais e ISS pelo Simples, 2 só os federais, 3 nenhum."""

    situacao_simples: int
    regime_ibs_cbs: int | None = None
    regime_tributos: int | None = None


class ItemSimplesPedido(Pedido):
    numero: int
    atividade: str
    classificacao_tributaria: str
    base_calculo: Numero
    valor_imposto_seletivo: Numero = Decimal(0)
    ncm: str | None = None
    nbs: str | None = None
    iss: IssPedido | None = None

    def para_dominio(self) -> ItemSimples:
        return ItemSimples(
            **self.model_dump(exclude={"iss"}),
            iss=IssNfse(**self.iss.model_dump()) if self.iss else None,
        )


class PedidoSimples(Pedido):
    data: date
    tipo_documento: int = 55
    # Só nos documentos com CRT; na NFS-e (91) vale o regime_nfse.
    crt: int | None = None
    regime_nfse: RegimeNfsePedido | None = None
    # Dispensadas quando IBS e CBS são apurados pelo regime regular.
    aliquotas_efetivas: AliquotasEfetivasPedido | None = None
    itens: list[ItemSimplesPedido] = Field(max_length=ITENS_MAXIMOS)

    def _crt(self) -> int | None:
        if self.crt is None and self.tipo_documento != NFSE:
            return CRT_PADRAO
        return self.crt

    def para_dominio(self) -> OperacaoSimples:
        aliquotas = self.aliquotas_efetivas
        regime = self.regime_nfse
        return OperacaoSimples(
            data=self.data,
            tipo_documento=self.tipo_documento,
            crt=self._crt(),
            aliquotas_efetivas=aliquotas.para_dominio() if aliquotas else None,
            itens=tuple(item.para_dominio() for item in self.itens),
            regime_nfse=RegimeNfse(**regime.model_dump()) if regime else None,
        )


class ItemSimplesResposta(BaseModel):
    numero: int
    situacao: str
    receita_bruta: Decimal
    base_calculo: Decimal
    aliquota_cbs: Decimal
    aliquota_ibs: Decimal
    cbs: Decimal
    ibs: Decimal
    imposto_seletivo: Decimal
    total: Decimal
    cbs_pendente: Decimal
    ibs_pendente: Decimal
    anexo: str | None
    mensagens: list[str]
    memorias: list[MemoriaResposta]


class TotaisSimplesResposta(BaseModel):
    cbs: Decimal
    ibs: Decimal
    imposto_seletivo: Decimal
    tributos: Decimal


class TotaisPendentesResposta(BaseModel):
    """Opção pelo Simples pendente: valores pendentes/suspensos, fora do devido."""

    cbs: Decimal
    ibs: Decimal


class RespostaSimples(BaseModel):
    itens: list[ItemSimplesResposta]
    totais: TotaisSimplesResposta
    totais_pendentes: TotaisPendentesResposta
    regime_apuracao: str | None
    avisos: list[str]

    @classmethod
    def do_dominio(cls, resultado: ResultadoSimples) -> "RespostaSimples":
        return cls(
            itens=[
                ItemSimplesResposta(
                    numero=item.numero,
                    situacao=item.situacao,
                    receita_bruta=item.receita_bruta,
                    base_calculo=item.base_calculo,
                    aliquota_cbs=item.aliquota_cbs,
                    aliquota_ibs=item.aliquota_ibs,
                    cbs=item.cbs,
                    ibs=item.ibs,
                    imposto_seletivo=item.imposto_seletivo,
                    total=item.total,
                    cbs_pendente=item.cbs_pendente,
                    ibs_pendente=item.ibs_pendente,
                    anexo=item.anexo,
                    mensagens=list(item.mensagens),
                    memorias=[
                        MemoriaResposta(tributos=m.tributos, texto=m.texto)
                        for m in item.memorias_de_calculo
                    ],
                )
                for item in resultado.itens
            ],
            totais=TotaisSimplesResposta(
                cbs=resultado.total_cbs,
                ibs=resultado.total_ibs,
                imposto_seletivo=resultado.total_imposto_seletivo,
                tributos=resultado.total_tributos,
            ),
            totais_pendentes=TotaisPendentesResposta(
                cbs=resultado.total_cbs_pendente, ibs=resultado.total_ibs_pendente
            ),
            regime_apuracao=resultado.regime_apuracao,
            avisos=list(resultado.avisos),
        )


class AtividadeResposta(BaseModel):
    codigo: str
    descricao: str
    anexo: str
    disponivel: bool
    tipos_de_documento: list[int]


def _resumo_simples(resposta: RespostaSimples) -> str:
    return (
        f"{len(resposta.itens)} item(ns) · "
        f"CBS {reais(resposta.totais.cbs)} · IBS {reais(resposta.totais.ibs)}"
    )


def criar_roteador_simples(
    caso_de_uso: CasoDeUsoCalcularSimples,
    consulta_atividades: ConsultaAtividades,
    registrador: Registrador | None = None,
) -> APIRouter:
    roteador = APIRouter()

    @roteador.post("/api/calculos/simples-nacional")
    def calcular(pedido: PedidoSimples, request: Request) -> RespostaSimples:
        resposta = RespostaSimples.do_dominio(caso_de_uso.executar(pedido.para_dominio()))
        calculo = CalculoFeito(
            TipoDeCalculo.SIMPLES_NACIONAL,
            _resumo_simples(resposta),
            pedido.model_dump_json(),
            resposta.model_dump_json(),
        )
        anotar(registrador, request, calculo)
        return resposta

    @roteador.get("/api/atividades-simples")
    def atividades(data: date | None = None) -> list[AtividadeResposta]:
        encontradas = consulta_atividades.executar(data or date.today())
        return [
            AtividadeResposta(
                codigo=a.codigo,
                descricao=a.descricao,
                anexo=a.anexo,
                disponivel=a.disponivel,
                tipos_de_documento=list(a.tipos_de_documento),
            )
            for a in encontradas
        ]

    return roteador
