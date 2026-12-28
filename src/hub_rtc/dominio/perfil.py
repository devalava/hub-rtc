"""Perfil do usuário: a foto opcional e a cor do avatar de quem não tem foto."""

import secrets
from dataclasses import dataclass

from hub_rtc.dominio.erros import OperacaoInvalida

TAMANHO_MAXIMO_DA_FOTO = 1024 * 1024
PRIMEIRA_COR = 100
QUANTAS_CORES = 360  # a tela usa hsl(cor - 100 ...)


@dataclass(frozen=True)
class Perfil:
    cor: int | None = None
    foto_versao: str | None = None


def tipo_da_imagem(dados: bytes) -> str:
    """O tipo pela assinatura do conteúdo: nome e cabeçalho vêm de quem envia e podem mentir."""
    if dados.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if dados.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP":
        return "image/webp"
    raise OperacaoInvalida("Envie uma imagem JPEG, PNG ou WebP.")


def sortear_cor(atual: int | None) -> int:
    """Uma cor ao acaso, sempre diferente da atual."""
    if atual is None:
        return PRIMEIRA_COR + secrets.randbelow(QUANTAS_CORES)
    cor = PRIMEIRA_COR + secrets.randbelow(QUANTAS_CORES - 1)
    return cor + 1 if cor >= atual else cor
