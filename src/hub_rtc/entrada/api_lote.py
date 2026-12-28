"""Rota do lote: recebe a planilha em CSV e devolve cada linha calculada (ou o erro dela)."""

import json
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Annotated, Protocol

from fastapi import APIRouter, Query, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from hub_rtc.dominio.historico import CalculoFeito, TipoDeCalculo
from hub_rtc.dominio.lote import LinhaCalculada, LinhaDoLote
from hub_rtc.dominio.operacao import AliquotasNominais
from hub_rtc.entrada.corpo import ler_corpo
from hub_rtc.entrada.csv_lote import PadroesDoLote, decodificar, ler_lote
from hub_rtc.entrada.limites import Numero, Pedido
from hub_rtc.entrada.registro import Registrador, anotar, reais

TAMANHO_MAXIMO_CSV = 2 * 1024 * 1024
MENSAGEM_CSV_GRANDE = "A planilha passa de 2 MB. Divida em partes menores."


class CasoDeUsoCalcularLote(Protocol):
    def executar(self, linhas: Sequence[LinhaDoLote]) -> tuple[LinhaCalculada, ...]: ...


class PadroesQuery(Pedido):
    """Valores para quando a planilha não traz a coluna (ou a célula vem vazia)."""

    data: date | None = None
    uf: str | None = None
    municipio: int | None = None
    aliq_cbs: Numero | None = None
    aliq_ibs_uf: Numero | None = None
    aliq_ibs_municipal: Numero | None = None

    def para_dominio(self) -> PadroesDoLote:
        cbs, ibs_uf, ibs_municipal = self.aliq_cbs, self.aliq_ibs_uf, self.aliq_ibs_municipal
        aliquotas = (
            AliquotasNominais(cbs, ibs_uf, ibs_municipal)
            if cbs is not None and ibs_uf is not None and ibs_municipal is not None
            else None
        )
        return PadroesDoLote(
            self.data, self.uf.strip().upper() if self.uf else None, self.municipio, aliquotas
        )


class LinhaResposta(BaseModel):
    linha: int
    referencia: str
    ok: bool
    erro: str | None
    data: date | None = None
    uf: str | None = None
    municipio: int | None = None
    cst: str | None = None
    classificacao_tributaria: str | None = None
    ncm: str | None = None
    nbs: str | None = None
    documento: int | None = None
    base_calculo: Decimal | None = None
    aliquota_cbs: Decimal | None = None
    cbs: Decimal | None = None
    aliquota_ibs_uf: Decimal | None = None
    ibs_uf: Decimal | None = None
    aliquota_ibs_municipal: Decimal | None = None
    ibs_municipal: Decimal | None = None
    ibs: Decimal | None = None
    imposto_seletivo: Decimal | None = None
    simulado: bool | None = None


class TotaisLote(BaseModel):
    base_calculo: Decimal
    cbs: Decimal
    ibs: Decimal
    imposto_seletivo: Decimal


class RespostaLote(BaseModel):
    total_linhas: int
    calculadas: int
    com_erro: int
    totais: TotaisLote
    linhas: list[LinhaResposta]


def _linha_resposta(calculada: LinhaCalculada) -> LinhaResposta:
    linha, operacao = calculada.linha, calculada.linha.operacao
    dados = LinhaResposta(
        linha=linha.numero,
        referencia=linha.referencia,
        ok=calculada.erro is None,
        erro=calculada.erro,
    )
    if operacao is None:
        dados.cst = linha.brutos.get("cst") or None
        dados.classificacao_tributaria = linha.brutos.get("classificacao") or None
        dados.ncm = linha.brutos.get("ncm") or None
        dados.nbs = linha.brutos.get("nbs") or None
        return dados
    item = operacao.itens[0]
    dados.data = operacao.fato_gerador.date()
    dados.uf, dados.municipio = operacao.uf, operacao.municipio
    dados.cst, dados.classificacao_tributaria = item.cst, item.classificacao_tributaria
    dados.ncm, dados.nbs, dados.documento = item.ncm, item.nbs, operacao.tipo_documento
    dados.base_calculo = item.base_calculo
    if calculada.resultado is not None:
        tributos = calculada.resultado.itens[0]
        dados.base_calculo = tributos.base_calculo_ibs_cbs
        dados.aliquota_cbs, dados.cbs = tributos.aliquota_cbs, tributos.cbs
        dados.aliquota_ibs_uf, dados.ibs_uf = tributos.aliquota_ibs_uf, tributos.ibs_uf
        dados.aliquota_ibs_municipal = tributos.aliquota_ibs_municipal
        dados.ibs_municipal, dados.ibs = tributos.ibs_municipal, tributos.ibs
        dados.imposto_seletivo = tributos.imposto_seletivo
        dados.simulado = calculada.resultado.simulado
    return dados


def _soma(linhas: list[LinhaResposta], campo: str) -> Decimal:
    return sum((getattr(linha, campo) or Decimal(0) for linha in linhas if linha.ok), Decimal(0))


def _resposta(calculadas: tuple[LinhaCalculada, ...]) -> RespostaLote:
    linhas = [_linha_resposta(calculada) for calculada in calculadas]
    com_erro = sum(1 for linha in linhas if not linha.ok)
    return RespostaLote(
        total_linhas=len(linhas),
        calculadas=len(linhas) - com_erro,
        com_erro=com_erro,
        totais=TotaisLote(
            base_calculo=_soma(linhas, "base_calculo"),
            cbs=_soma(linhas, "cbs"),
            ibs=_soma(linhas, "ibs"),
            imposto_seletivo=_soma(linhas, "imposto_seletivo"),
        ),
        linhas=linhas,
    )


def _calculo_do_lote(
    padroes: PadroesQuery, conteudo: bytes, resposta: RespostaLote
) -> CalculoFeito:
    # O histórico guarda a planilha (como texto) e os valores padrão, para refazer o lote depois.
    pedido = {
        "parametros": padroes.model_dump(mode="json", exclude_none=True),
        "csv": decodificar(conteudo),
    }
    resumo = (
        f"{resposta.total_linhas} linha(s), {resposta.com_erro} com erro · "
        f"CBS {reais(resposta.totais.cbs)} · IBS {reais(resposta.totais.ibs)}"
    )
    return CalculoFeito(
        TipoDeCalculo.LOTE,
        resumo,
        json.dumps(pedido, ensure_ascii=False),
        resposta.model_dump_json(),
    )


def criar_roteador_lote(
    caso_de_uso: CasoDeUsoCalcularLote, registrador: Registrador | None = None
) -> APIRouter:
    roteador = APIRouter()

    @roteador.post("/api/calculos/regime-regular/lote")
    async def calcular_lote(
        request: Request, padroes: Annotated[PadroesQuery, Query()]
    ) -> RespostaLote:
        """Corpo: a planilha em CSV (uma linha por item). Cada linha é calculada à parte."""
        conteudo = await ler_corpo(request, TAMANHO_MAXIMO_CSV, MENSAGEM_CSV_GRANDE)
        linhas = ler_lote(conteudo, padroes.para_dominio())
        resposta = _resposta(await run_in_threadpool(caso_de_uso.executar, linhas))
        anotar(registrador, request, _calculo_do_lote(padroes, conteudo, resposta))
        return resposta

    return roteador
