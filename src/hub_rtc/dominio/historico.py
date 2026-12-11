"""Histórico: cada cálculo feito pelo Hub, com quem fez, quando e a versão do motor."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

TAMANHO_DA_PAGINA = 50
TAMANHO_MAXIMO_DA_PAGINA = 100


class TipoDeCalculo(StrEnum):
    REGIME_REGULAR = "regime-regular"
    LOTE = "lote"
    SIMPLES_NACIONAL = "simples-nacional"
    APURACAO = "apuracao-ibs-cbs"


@dataclass(frozen=True)
class CalculoFeito:
    """O que a API recebeu e devolveu (JSON em texto), mais um resumo para a lista."""

    tipo: TipoDeCalculo
    resumo: str
    pedido: str
    resposta: str


@dataclass(frozen=True)
class ItemDoHistorico:
    id: int
    feito_em: datetime
    usuario: str
    tipo: TipoDeCalculo
    resumo: str
    versao_do_motor: str


@dataclass(frozen=True)
class RegistroCompleto:
    item: ItemDoHistorico
    pedido: str
    resposta: str


@dataclass(frozen=True)
class FiltroDoHistorico:
    usuario: str | None = None
    tipo: TipoDeCalculo | None = None
    antes_do_id: int | None = None  # continua a lista depois do último item já visto
    limite: int = TAMANHO_DA_PAGINA


@dataclass(frozen=True)
class PaginaDoHistorico:
    itens: tuple[ItemDoHistorico, ...]
    proximo: int | None  # passe como antes_do_id para ver mais; None = acabou
