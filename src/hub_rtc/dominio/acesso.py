"""Regras de acesso: nome de usuário, senha mínima, sessão e limite de tentativas."""

import re
from dataclasses import dataclass
from datetime import datetime

from hub_rtc.dominio.erros import DadosDeAcessoInvalidos

TAMANHO_MINIMO_SENHA = 10
# Senha NOVA tem no máximo 24 caracteres. Para CONFERIR uma que já existe vale o limite maior.
TAMANHO_MAXIMO_SENHA_NOVA = 24
TAMANHO_MAXIMO_SENHA = 256
# Depois de tantas senhas erradas dentro da janela, o acesso fica bloqueado por um tempo.
# São três contagens: o nome vindo de um endereço, o endereço (vários nomes) e o nome no total.
MAXIMO_DE_FALHAS = 5
MAXIMO_DE_FALHAS_POR_ORIGEM = 20
MAXIMO_DE_FALHAS_POR_NOME = 30
BLOQUEIO_SEGUNDOS = 300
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
    if not TAMANHO_MINIMO_SENHA <= len(senha) <= TAMANHO_MAXIMO_SENHA_NOVA:
        raise DadosDeAcessoInvalidos(
            f"A senha deve ter de {TAMANHO_MINIMO_SENHA} a {TAMANHO_MAXIMO_SENHA_NOVA} caracteres."
        )
