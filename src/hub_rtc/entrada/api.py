"""API HTTP do Hub (FastAPI). Traduz JSON para o domínio e erros do domínio para HTTP."""

from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Protocol

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from hub_rtc.dominio.catalogo import SituacaoTributaria
from hub_rtc.dominio.erros import (
    AcessoNegado,
    ErroDoHub,
    MotorIndisponivel,
    NaoAutenticado,
    RegistroNaoEncontrado,
    TentativasDemais,
)
from hub_rtc.dominio.historico import CalculoFeito, TipoDeCalculo
from hub_rtc.dominio.operacao import (
    AliquotasNominais,
    AliquotasSeletivo,
    ImpostoSeletivoItem,
    ItemOperacao,
    Operacao,
)
from hub_rtc.dominio.resultado import ResultadoCalculo
from hub_rtc.entrada.csv_regime_regular import nome_do_arquivo, resultado_em_csv
from hub_rtc.entrada.limite_de_pedidos import LimiteDePedidos
from hub_rtc.entrada.limites import ITENS_MAXIMOS, Numero, Pedido
from hub_rtc.entrada.protecao import Protecao
from hub_rtc.entrada.registro import Registrador, anotar, reais

DIRETORIO_WEB = Path(__file__).parent / "web"
STATUS_ENTIDADE_INVALIDA = 422
STATUS_INDISPONIVEL = 503
STATUS_NAO_AUTENTICADO = 401
STATUS_NEGADO = 403
STATUS_NAO_ENCONTRADO = 404
STATUS_TENTATIVAS_DEMAIS = 429
STATUS_POR_ERRO: dict[type[Exception], int] = {
    MotorIndisponivel: STATUS_INDISPONIVEL,
    NaoAutenticado: STATUS_NAO_AUTENTICADO,
    TentativasDemais: STATUS_TENTATIVAS_DEMAIS,
    AcessoNegado: STATUS_NEGADO,
    RegistroNaoEncontrado: STATUS_NAO_ENCONTRADO,
}


class CasoDeUsoCalcular(Protocol):
    def executar(self, operacao: Operacao) -> ResultadoCalculo: ...


class ConsultaSituacoes(Protocol):
    def executar(self, data: date) -> tuple[SituacaoTributaria, ...]: ...


class ImpostoSeletivoPedido(Pedido):
    cst: str
    classificacao_tributaria: str
    base_calculo: Numero
    quantidade: Numero | None = None
    unidade: str | None = None


class ItemPedido(Pedido):
    numero: int
    cst: str
    classificacao_tributaria: str
    base_calculo: Numero | None = None
    ncm: str | None = None
    nbs: str | None = None
    imposto_seletivo: ImpostoSeletivoPedido | None = None

    def para_dominio(self) -> ItemOperacao:
        seletivo = self.imposto_seletivo
        return ItemOperacao(
            numero=self.numero,
            cst=self.cst,
            classificacao_tributaria=self.classificacao_tributaria,
            base_calculo=self.base_calculo,
            ncm=self.ncm,
            nbs=self.nbs,
            imposto_seletivo=ImpostoSeletivoItem(**seletivo.model_dump()) if seletivo else None,
        )


class AliquotasSeletivoPedido(Pedido):
    ad_valorem: Numero
    ad_rem: Numero


class AliquotasNominaisPedido(Pedido):
    cbs: Numero
    ibs_estadual: Numero
    ibs_municipal: Numero
    imposto_seletivo: AliquotasSeletivoPedido | None = None

    def para_dominio(self) -> AliquotasNominais:
        seletivo = self.imposto_seletivo
        return AliquotasNominais(
            cbs=self.cbs,
            ibs_estadual=self.ibs_estadual,
            ibs_municipal=self.ibs_municipal,
            imposto_seletivo=AliquotasSeletivo(**seletivo.model_dump()) if seletivo else None,
        )


class PedidoCalculo(Pedido):
    fato_gerador: datetime
    municipio: int
    uf: str
    tipo_documento: int | None = None
    aliquotas_nominais: AliquotasNominaisPedido | None = None
    itens: list[ItemPedido] = Field(max_length=ITENS_MAXIMOS)

    def para_dominio(self) -> Operacao:
        aliquotas = self.aliquotas_nominais
        return Operacao(
            fato_gerador=self.fato_gerador,
            municipio=self.municipio,
            uf=self.uf,
            tipo_documento=self.tipo_documento,
            aliquotas_nominais=aliquotas.para_dominio() if aliquotas else None,
            itens=tuple(item.para_dominio() for item in self.itens),
        )


class MemoriaResposta(BaseModel):
    tributos: str
    texto: str


class ItemResposta(BaseModel):
    numero: int
    base_calculo: Decimal
    cbs: Decimal
    ibs: Decimal
    ibs_uf: Decimal
    ibs_municipal: Decimal
    imposto_seletivo: Decimal
    aliquota_cbs: Decimal
    aliquota_ibs_uf: Decimal
    aliquota_ibs_municipal: Decimal
    memorias: list[MemoriaResposta]
    diferido_cbs: Decimal
    diferido_ibs: Decimal


class ClassificacaoResposta(BaseModel):
    codigo: str
    descricao: str


class SituacaoResposta(BaseModel):
    codigo: str
    descricao: str
    classificacoes: list[ClassificacaoResposta]

    @classmethod
    def do_dominio(cls, situacao: SituacaoTributaria) -> "SituacaoResposta":
        return cls(
            codigo=situacao.codigo,
            descricao=situacao.descricao,
            classificacoes=[
                ClassificacaoResposta(codigo=c.codigo, descricao=c.descricao)
                for c in situacao.classificacoes
            ],
        )


class TotaisResposta(BaseModel):
    cbs: Decimal
    ibs: Decimal
    imposto_seletivo: Decimal
    diferido_cbs: Decimal
    diferido_ibs: Decimal


class RespostaCalculo(BaseModel):
    itens: list[ItemResposta]
    totais: TotaisResposta
    simulado: bool

    @classmethod
    def do_dominio(cls, resultado: ResultadoCalculo) -> "RespostaCalculo":
        return cls(
            itens=[
                ItemResposta(
                    numero=item.numero,
                    base_calculo=item.base_calculo_ibs_cbs,
                    cbs=item.cbs,
                    ibs=item.ibs,
                    ibs_uf=item.ibs_uf,
                    ibs_municipal=item.ibs_municipal,
                    imposto_seletivo=item.imposto_seletivo,
                    aliquota_cbs=item.aliquota_cbs,
                    aliquota_ibs_uf=item.aliquota_ibs_uf,
                    aliquota_ibs_municipal=item.aliquota_ibs_municipal,
                    diferido_cbs=item.diferido_cbs,
                    diferido_ibs=item.diferido_ibs,
                    memorias=[
                        MemoriaResposta(tributos=m.tributos, texto=m.texto)
                        for m in item.memorias_de_calculo
                    ],
                )
                for item in resultado.itens
            ],
            totais=TotaisResposta(
                cbs=resultado.total_cbs,
                ibs=resultado.total_ibs,
                imposto_seletivo=resultado.total_imposto_seletivo,
                diferido_cbs=resultado.total_diferido_cbs,
                diferido_ibs=resultado.total_diferido_ibs,
            ),
            simulado=resultado.simulado,
        )


def _responder_erro_do_hub(_: Request, erro: Exception) -> JSONResponse:
    status = STATUS_POR_ERRO.get(type(erro), STATUS_ENTIDADE_INVALIDA)
    cabecalhos = {"WWW-Authenticate": "Bearer"} if status == STATUS_NAO_AUTENTICADO else None
    return JSONResponse(status_code=status, content={"erro": str(erro)}, headers=cabecalhos)


def _resumo_regime_regular(resposta: RespostaCalculo) -> str:
    base = sum((item.base_calculo for item in resposta.itens), Decimal(0))
    return (
        f"{len(resposta.itens)} item(ns) · base {reais(base)} · "
        f"CBS {reais(resposta.totais.cbs)} · IBS {reais(resposta.totais.ibs)}"
    )


def criar_roteador_regime_regular(
    caso_de_uso: CasoDeUsoCalcular,
    consulta_situacoes: ConsultaSituacoes,
    registrador: Registrador | None = None,
) -> APIRouter:
    roteador = APIRouter()

    @roteador.post("/api/calculos/regime-regular")
    def calcular(pedido: PedidoCalculo, request: Request) -> RespostaCalculo:
        resposta = RespostaCalculo.do_dominio(caso_de_uso.executar(pedido.para_dominio()))
        calculo = CalculoFeito(
            TipoDeCalculo.REGIME_REGULAR,
            _resumo_regime_regular(resposta),
            pedido.model_dump_json(),
            resposta.model_dump_json(),
        )
        anotar(registrador, request, calculo)
        return resposta

    @roteador.post("/api/calculos/regime-regular/csv", response_class=Response)
    def calcular_em_csv(pedido: PedidoCalculo) -> Response:
        """Mesmo cálculo, devolvido como planilha CSV para baixar."""
        operacao = pedido.para_dominio()
        conteudo = resultado_em_csv(operacao, caso_de_uso.executar(operacao))
        return Response(
            content=conteudo.encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{nome_do_arquivo(operacao)}"'},
        )

    @roteador.get("/api/situacoes-tributarias")
    def situacoes_tributarias(data: date | None = None) -> list[SituacaoResposta]:
        situacoes = consulta_situacoes.executar(data or date.today())
        return [SituacaoResposta.do_dominio(s) for s in situacoes]

    return roteador


class TelaSemCache(StaticFiles):
    """Arquivos da tela com "no-cache": o navegador confere a versão (ETag) a cada carga.

    Sem isso ele reaproveita um comum.js antigo depois de uma atualização do Hub, e a tela
    nova roda com o código velho. Quando nada mudou, a conferência custa só um 304.
    """

    def file_response(self, *args: Any, **kwargs: Any) -> Response:  # noqa: ANN401 (repasse ao Starlette)
        resposta = super().file_response(*args, **kwargs)
        resposta.headers["Cache-Control"] = "no-cache"
        return resposta


class SaudeResposta(BaseModel):
    status: str = "ok"
    versao: str = "desconhecida"
    build_em: str | None = None


def criar_app(  # noqa: PLR0913, PLR0917 (opções da aplicação)
    roteadores: Sequence[APIRouter],
    origens_permitidas: tuple[str, ...] = (),
    saude: SaudeResposta = SaudeResposta(),  # noqa: B008 (modelo imutável na prática)
    documentacao: bool = False,
) -> FastAPI:
    # /docs carrega script de um CDN na mesma origem da sessão: só liga quem pedir.
    app = FastAPI(
        title="Hub RTC",
        version=saude.versao,
        docs_url="/docs" if documentacao else None,
        redoc_url=None,
        openapi_url="/openapi.json" if documentacao else None,
    )
    # Antes do CORS (que assim fica por fora): a recusa por tamanho também leva os cabeçalhos dele.
    app.add_middleware(Protecao)
    app.add_middleware(LimiteDePedidos)
    if origens_permitidas:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(origens_permitidas),
            allow_methods=["GET", "POST", "PUT", "DELETE"],
            allow_headers=["Content-Type", "Authorization"],
        )
    app.add_exception_handler(ErroDoHub, _responder_erro_do_hub)

    @app.get("/api/saude")
    def conferir_saude() -> SaudeResposta:
        return saude

    for roteador in roteadores:
        app.include_router(roteador)

    # Por último: as rotas /api têm prioridade sobre os arquivos da tela.
    app.mount("/", TelaSemCache(directory=DIRETORIO_WEB, html=True), name="web")
    return app
