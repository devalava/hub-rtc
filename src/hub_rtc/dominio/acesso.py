"""Regras de acesso: nome de usuário, senha mínima, sessão e limite de tentativas."""

import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from hub_rtc.dominio.erros import DadosDeAcessoInvalidos, TentativasDemais

TAMANHO_MINIMO_SENHA = 10
TAMANHO_MAXIMO_SENHA = 256
JANELA_DAS_FALHAS_SEGUNDOS = 900
_NOME_VALIDO = re.compile(r"[a-z0-9][a-z0-9._-]{2,31}")


@dataclass(frozen=True)
class Usuario:
    nome: str
    admin: bool = False


@dataclass(frozen=True)
class Sessao:
    usuario: str
    token: str
    expira_em: datetime


def normalizar_nome(nome: str) -> str:
    """Nome de usuário em minúsculas, sem espaços nas pontas (3 a 32 caracteres)."""
    normalizado = nome.strip().lower()
    if not _NOME_VALIDO.fullmatch(normalizado):
        raise DadosDeAcessoInvalidos(
            "O usuário deve ter de 3 a 32 caracteres: letras, números, ponto, hífen ou sublinhado."
        )
    return normalizado


def validar_senha(senha: str) -> None:
    if not TAMANHO_MINIMO_SENHA <= len(senha) <= TAMANHO_MAXIMO_SENHA:
        raise DadosDeAcessoInvalidos(
            f"A senha deve ter de {TAMANHO_MINIMO_SENHA} a {TAMANHO_MAXIMO_SENHA} caracteres."
        )


class LimiteDeTentativas:
    """Bloqueia um usuário por um tempo depois de várias senhas erradas seguidas.

    Fica na memória: reiniciar o Hub zera a contagem. O bloqueio vale para qualquer nome
    digitado, existente ou não, para não revelar quais usuários existem.
    """

    def __init__(
        self,
        maximo: int = 5,
        bloqueio_segundos: float = 300,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        self._maximo = maximo
        self._bloqueio = bloqueio_segundos
        self._relogio = relogio
        self._falhas: dict[str, list[float]] = {}
        self._bloqueado_ate: dict[str, float] = {}

    def verificar(self, chave: str) -> None:
        ate = self._bloqueado_ate.get(chave)
        if ate is None:
            return
        restante = ate - self._relogio()
        if restante > 0:
            minutos = max(1, round(restante / 60))
            raise TentativasDemais(
                f"Muitas tentativas erradas. Tente de novo em cerca de {minutos} min."
            )
        del self._bloqueado_ate[chave]

    def registrar_falha(self, chave: str) -> None:
        agora = self._relogio()
        recentes = [
            t for t in self._falhas.get(chave, []) if agora - t < JANELA_DAS_FALHAS_SEGUNDOS
        ]
        recentes.append(agora)
        self._falhas[chave] = recentes
        if len(recentes) >= self._maximo:
            self._bloqueado_ate[chave] = agora + self._bloqueio
            del self._falhas[chave]

    def registrar_sucesso(self, chave: str) -> None:
        self._falhas.pop(chave, None)
