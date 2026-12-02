"""Versão de um motor da Receita (e da base de dados dele), lida do próprio motor."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from time import monotonic

import httpx

VALIDADE_PADRAO = timedelta(minutes=10)
TEMPO_LIMITE_SEGUNDOS = 5


@dataclass(frozen=True)
class FonteDaVersao:
    cliente: httpx.Client
    caminho: str  # onde o motor diz a versão
    nome: str  # como o motor aparece no texto


class VersaoDoMotorHttp:
    """Guarda a resposta por um tempo: a versão muda só quando o motor é trocado."""

    def __init__(self, fonte: FonteDaVersao, relogio: Callable[[], float] = monotonic) -> None:
        self._cliente = fonte.cliente
        self._caminho = fonte.caminho
        self._nome = fonte.nome
        self._relogio = relogio
        self._guardada: tuple[float, str] | None = None

    def versao(self) -> str:
        agora = self._relogio()
        if self._guardada and agora - self._guardada[0] < VALIDADE_PADRAO.total_seconds():
            return self._guardada[1]
        try:
            resposta = self._cliente.get(self._caminho, timeout=TEMPO_LIMITE_SEGUNDOS)
            resposta.raise_for_status()
            corpo = resposta.json()
            texto = (
                f"{self._nome} {corpo['versaoApp']} · base {corpo['versaoDb']}"
                f" ({corpo['dataVersaoDb']})"
            )
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return f"{self._nome} (versão desconhecida)"  # não guarda: tenta de novo na próxima
        self._guardada = (agora, texto)
        return texto
