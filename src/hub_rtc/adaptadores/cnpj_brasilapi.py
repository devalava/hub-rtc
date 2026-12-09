"""Consulta de CNPJ na BrasilAPI (dados públicos da Receita). Só o CNPJ digitado sai do Hub."""

from typing import Any

import httpx

from hub_rtc.dominio.empresa import DadosDaEmpresa, normalizar_cnpj, regime_cadastral
from hub_rtc.dominio.erros import MotorIndisponivel, OperacaoInvalida, RegistroNaoEncontrado

CAMINHO = "/api/cnpj/v1/{cnpj}"
STATUS_CNPJ_INVALIDO = 400
STATUS_NAO_ENCONTRADO = 404
PRIMEIRO_ERRO = 400
MENSAGEM_INDISPONIVEL = (
    "a BrasilAPI não respondeu ou limitou as consultas: tente de novo em instantes"
)


def _texto(valor: object) -> str | None:
    return valor.strip() if isinstance(valor, str) and valor.strip() else None


def _inteiro(valor: object) -> int | None:
    return valor if isinstance(valor, int) and not isinstance(valor, bool) else None


def _formas_por_ano(bruto: object) -> list[tuple[int, str]]:
    formas: list[tuple[int, str]] = []
    for linha in bruto if isinstance(bruto, list) else []:
        ano, forma = _inteiro(linha.get("ano")), _texto(linha.get("forma_de_tributacao"))
        if ano is not None and forma is not None:
            formas.append((ano, forma))
    return formas


def _empresa(cnpj: str, corpo: dict[str, Any]) -> DadosDaEmpresa:
    regime, ano = regime_cadastral(
        corpo.get("opcao_pelo_simples"),
        corpo.get("opcao_pelo_mei"),
        _formas_por_ano(corpo.get("regime_tributario")),
    )
    return DadosDaEmpresa(
        cnpj=cnpj,
        razao_social=_texto(corpo.get("razao_social")) or cnpj,
        uf=_texto(corpo.get("uf")),
        municipio_ibge=_inteiro(corpo.get("codigo_municipio_ibge")),
        situacao=_texto(corpo.get("descricao_situacao_cadastral")),
        cnae_descricao=_texto(corpo.get("cnae_fiscal_descricao")),
        regime=regime,
        ano_do_regime=ano,
    )


def _conferir_status(resposta: httpx.Response) -> None:
    if resposta.status_code == STATUS_NAO_ENCONTRADO:
        raise RegistroNaoEncontrado("CNPJ não encontrado na base da Receita (BrasilAPI)")
    if resposta.status_code == STATUS_CNPJ_INVALIDO:
        raise OperacaoInvalida("a BrasilAPI recusou o CNPJ informado")
    if resposta.status_code >= PRIMEIRO_ERRO:
        raise MotorIndisponivel(MENSAGEM_INDISPONIVEL)


def _corpo(resposta: httpx.Response) -> dict[str, Any]:
    try:
        corpo = resposta.json()
    except ValueError as erro:
        raise MotorIndisponivel("a BrasilAPI devolveu uma resposta ilegível") from erro
    if not isinstance(corpo, dict):
        raise MotorIndisponivel("a BrasilAPI devolveu uma resposta inesperada")
    return corpo


class CnpjBrasilApi:
    def __init__(self, cliente: httpx.Client) -> None:
        self._cliente = cliente

    def consultar(self, cnpj: str) -> DadosDaEmpresa:
        cnpj = normalizar_cnpj(cnpj)
        try:
            resposta = self._cliente.get(CAMINHO.format(cnpj=cnpj))
        except httpx.TransportError as erro:
            raise MotorIndisponivel(MENSAGEM_INDISPONIVEL) from erro
        _conferir_status(resposta)
        return _empresa(cnpj, _corpo(resposta))
