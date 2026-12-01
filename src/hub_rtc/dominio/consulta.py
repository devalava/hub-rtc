"""Consulta de NCM, NBS e classificações: o que o motor oficial sabe sobre cada código."""

from dataclasses import dataclass
from decimal import Decimal

from hub_rtc.dominio.erros import OperacaoInvalida

TAMANHO_MINIMO_NCM = 4
TAMANHO_NCM = 8
TAMANHO_NBS = 9


def _so_digitos(texto: str) -> str:
    return "".join(c for c in texto if c.isdigit())


def normalizar_ncm(texto: str) -> str:
    """Aceita com pontos (6109.10.00); o motor também entende o começo do código (6109)."""
    codigo = _so_digitos(texto)
    if not TAMANHO_MINIMO_NCM <= len(codigo) <= TAMANHO_NCM:
        raise OperacaoInvalida(
            f"A NCM deve ter de {TAMANHO_MINIMO_NCM} a {TAMANHO_NCM} dígitos (recebi {texto!r})."
        )
    return codigo


def normalizar_nbs(texto: str) -> str:
    """Aceita com pontos (1.1506.90.00); a NBS completa tem 9 dígitos."""
    codigo = _so_digitos(texto)
    if len(codigo) != TAMANHO_NBS:
        raise OperacaoInvalida(f"A NBS deve ter {TAMANHO_NBS} dígitos (recebi {texto!r}).")
    return codigo


@dataclass(frozen=True)
class Nomenclatura:
    """Uma NCM ou NBS: a descrição, do capítulo ao item, e se o Imposto Seletivo incide."""

    codigo: str
    descricoes: tuple[str, ...]
    tributada_pelo_imposto_seletivo: bool


@dataclass(frozen=True)
class DetalheDaClassificacao:
    codigo: str
    descricao: str
    tratamento: str
    nomenclatura: str
    reducao_cbs: Decimal
    reducao_ibs_uf: Decimal
    reducao_ibs_municipal: Decimal


@dataclass(frozen=True)
class ClassificacaoDaNbs:
    """Classificação que o motor aceita para uma NBS, já com o CST a que pertence."""

    codigo: str
    descricao: str
    cst: str


@dataclass(frozen=True)
class ConsultaDeNbs:
    nomenclatura: Nomenclatura
    classificacoes: tuple[ClassificacaoDaNbs, ...]
