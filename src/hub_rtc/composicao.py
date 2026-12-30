"""Único ponto que liga portas a adaptadores.

Uso: uvicorn hub_rtc.composicao:criar_aplicacao --factory
"""

import os
from collections.abc import Mapping

import httpx
from fastapi import APIRouter, Depends, FastAPI

from hub_rtc.adaptadores.cnpj_brasilapi import CnpjBrasilApi
from hub_rtc.adaptadores.consulta_regime_regular import ConsultaRegimeRegular
from hub_rtc.adaptadores.estimativa_em_arquivo import EstimativaEmArquivo
from hub_rtc.adaptadores.gerador_danfse_http import GeradorDanfseHttp
from hub_rtc.adaptadores.historico_sqlite import HistoricoEmSqlite
from hub_rtc.adaptadores.motor_regime_regular import MotorRegimeRegular
from hub_rtc.adaptadores.motor_simples_nacional import MotorSimplesNacional
from hub_rtc.adaptadores.sessoes_hmac import SessoesHmac, segredo_do_arquivo
from hub_rtc.adaptadores.tentativas_sqlite import TentativasEmSqlite
from hub_rtc.adaptadores.usuarios_em_arquivo import UsuariosEmArquivo
from hub_rtc.adaptadores.versao_do_motor_http import FonteDaVersao, VersaoDoMotorHttp
from hub_rtc.casos_de_uso.administrar_usuarios import AdministrarUsuarios
from hub_rtc.casos_de_uso.apurar_ibs_cbs import ApurarIbsCbs
from hub_rtc.casos_de_uso.calcular_lote import CalcularLote
from hub_rtc.casos_de_uso.calcular_regime_regular import CalcularRegimeRegular
from hub_rtc.casos_de_uso.calcular_simples_nacional import CalcularSimplesNacional
from hub_rtc.casos_de_uso.comparar_regimes import CompararRegimes
from hub_rtc.casos_de_uso.consultar_atividades_simples import ConsultarAtividadesSimples
from hub_rtc.casos_de_uso.consultar_codigos import ConsultarCodigos
from hub_rtc.casos_de_uso.consultar_empresa import ConsultarEmpresa
from hub_rtc.casos_de_uso.consultar_situacoes_tributarias import ConsultarSituacoesTributarias
from hub_rtc.casos_de_uso.entrar import Entrar
from hub_rtc.casos_de_uso.gerar_danfse import GerarDanfse
from hub_rtc.casos_de_uso.gerenciar_perfil import GerenciarPerfil
from hub_rtc.casos_de_uso.historico import ConsultarHistorico, RegistrarNoHistorico
from hub_rtc.casos_de_uso.identificar import Identificar
from hub_rtc.casos_de_uso.ler_documento_fiscal import LerDocumentoFiscal
from hub_rtc.casos_de_uso.trocar_propria_senha import TrocarPropriaSenha
from hub_rtc.configuracao import (
    EnderecosMotores,
    diretorio_de_dados,
    origens_permitidas,
    validade_da_sessao,
)
from hub_rtc.dominio.historico import TipoDeCalculo
from hub_rtc.entrada.api import SaudeResposta, criar_app, criar_roteador_regime_regular
from hub_rtc.entrada.api_acesso import (
    criar_exigir_admin,
    criar_exigir_login,
    criar_roteador_acesso,
    criar_roteador_saida,
)
from hub_rtc.entrada.api_admin import criar_roteador_admin
from hub_rtc.entrada.api_apuracao import criar_roteador_apuracao
from hub_rtc.entrada.api_comparativo import criar_roteador_comparativo
from hub_rtc.entrada.api_consulta import criar_roteador_consulta
from hub_rtc.entrada.api_danfse import criar_roteador_danfse
from hub_rtc.entrada.api_documento import criar_roteador_documento
from hub_rtc.entrada.api_empresa import criar_roteador_empresa
from hub_rtc.entrada.api_estimativa import criar_roteador_estimativa
from hub_rtc.entrada.api_historico import criar_roteador_historico
from hub_rtc.entrada.api_lote import criar_roteador_lote
from hub_rtc.entrada.api_perfil import criar_roteador_perfil
from hub_rtc.entrada.api_simples import criar_roteador_simples
from hub_rtc.versao import versao_do_hub

TEMPO_LIMITE_MOTOR_SEGUNDOS = 30
TEMPO_LIMITE_BRASILAPI_SEGUNDOS = 10
URL_PADRAO_BRASILAPI = "https://brasilapi.com.br"
CAMINHO_VERSAO_REGIME_REGULAR = "/api/calculadora/dados-abertos/versao"
CAMINHO_VERSAO_SIMPLES_NACIONAL = "/api/versao"


def _cliente(endereco: str) -> httpx.Client:
    return httpx.Client(base_url=endereco, timeout=TEMPO_LIMITE_MOTOR_SEGUNDOS)


def _consulta_de_cnpj(ambiente: Mapping[str, str]) -> CnpjBrasilApi:
    cliente = httpx.Client(
        base_url=ambiente.get("URL_BRASILAPI", URL_PADRAO_BRASILAPI),
        timeout=TEMPO_LIMITE_BRASILAPI_SEGUNDOS,
        headers={"User-Agent": "hub-rtc"},
    )
    return CnpjBrasilApi(cliente)


def _com_acesso(
    calculos: list[APIRouter], ambiente: Mapping[str, str], historico: HistoricoEmSqlite
) -> list[APIRouter]:
    """Põe o login na frente de tudo, menos de /api/saude e /api/entrar."""
    diretorio = diretorio_de_dados(ambiente)
    usuarios = UsuariosEmArquivo(diretorio / "usuarios.json")
    segredo = segredo_do_arquivo(diretorio / "segredo")
    sessoes = SessoesHmac(segredo, validade_da_sessao(ambiente))
    sessoes.guardar_encerradas_em(diretorio / "sessoes_encerradas.json")
    exigir_login = criar_exigir_login(Identificar(usuarios, sessoes))
    exigir_admin = criar_exigir_admin(exigir_login)
    protegidos = APIRouter(dependencies=[Depends(exigir_login)])
    for roteador in calculos:
        protegidos.include_router(roteador)
    tentativas = TentativasEmSqlite(diretorio / "tentativas.sqlite3", segredo)
    entrar = Entrar(usuarios, sessoes, tentativas)
    administrar = AdministrarUsuarios(usuarios, tentativas)
    return [
        protegidos,
        criar_roteador_acesso(
            entrar, exigir_login, TrocarPropriaSenha(usuarios, sessoes, tentativas)
        ),
        criar_roteador_saida(sessoes, exigir_login),
        criar_roteador_admin(administrar, exigir_admin),
        criar_roteador_estimativa(
            EstimativaEmArquivo(diretorio / "estimativa_ibs.txt"), exigir_login, exigir_admin
        ),
        criar_roteador_perfil(GerenciarPerfil(usuarios), exigir_login),
        criar_roteador_historico(ConsultarHistorico(historico), exigir_login),
    ]


def criar_aplicacao() -> FastAPI:
    enderecos = EnderecosMotores.do_ambiente(os.environ)
    cliente_regime_regular = _cliente(enderecos.regime_regular)
    regime_regular = MotorRegimeRegular(cliente_regime_regular)
    cliente_simples_nacional = _cliente(enderecos.simples_nacional)
    simples_nacional = MotorSimplesNacional(cliente_simples_nacional)
    gerador_danfse = GeradorDanfseHttp(_cliente(enderecos.gerador_danfse))
    versao_regime_regular = VersaoDoMotorHttp(
        FonteDaVersao(cliente_regime_regular, CAMINHO_VERSAO_REGIME_REGULAR, "Regime Regular")
    )
    versao_simples_nacional = VersaoDoMotorHttp(
        FonteDaVersao(cliente_simples_nacional, CAMINHO_VERSAO_SIMPLES_NACIONAL, "Simples Nacional")
    )
    historico = HistoricoEmSqlite(diretorio_de_dados(os.environ) / "historico.sqlite3")
    registrar = RegistrarNoHistorico(
        historico,
        {
            TipoDeCalculo.REGIME_REGULAR: versao_regime_regular,
            TipoDeCalculo.LOTE: versao_regime_regular,
            TipoDeCalculo.SIMPLES_NACIONAL: versao_simples_nacional,
            TipoDeCalculo.APURACAO: versao_regime_regular,
        },
    )
    calculos = [
        criar_roteador_regime_regular(
            CalcularRegimeRegular(regime_regular),
            ConsultarSituacoesTributarias(regime_regular),
            registrar,
        ),
        criar_roteador_simples(
            CalcularSimplesNacional(simples_nacional),
            ConsultarAtividadesSimples(simples_nacional),
            registrar,
        ),
        criar_roteador_lote(CalcularLote(regime_regular), registrar),
        criar_roteador_comparativo(CompararRegimes(regime_regular)),
        criar_roteador_apuracao(ApurarIbsCbs(regime_regular), registrar),
        criar_roteador_consulta(
            ConsultarCodigos(ConsultaRegimeRegular(cliente_regime_regular), regime_regular)
        ),
        criar_roteador_danfse(GerarDanfse(gerador_danfse)),
        criar_roteador_documento(LerDocumentoFiscal()),
        criar_roteador_empresa(ConsultarEmpresa(_consulta_de_cnpj(os.environ))),
    ]
    roteadores = _com_acesso(calculos, os.environ, historico)
    versao = versao_do_hub()
    saude = SaudeResposta(versao=versao.versao, build_em=versao.build_em)
    return criar_app(
        roteadores,
        origens_permitidas(os.environ),
        saude,
        documentacao=os.environ.get("HUB_RTC_DOCS") == "1",
    )
