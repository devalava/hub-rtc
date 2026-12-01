"""Lote de cálculos: várias linhas de uma planilha, cada uma calculada como uma operação."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from hub_rtc.dominio.operacao import Operacao
from hub_rtc.dominio.resultado import ResultadoCalculo

LIMITE_DE_LINHAS = 2000


@dataclass(frozen=True)
class LinhaDoLote:
    """Uma linha lida da planilha: ou virou uma operação, ou tem o motivo de não ter virado."""

    numero: int  # número da linha no arquivo (a 1 é o cabeçalho)
    referencia: str
    operacao: Operacao | None
    erro: str | None = None
    # O que veio escrito na planilha (por coluna), para mostrar a linha mesmo quando ela é recusada.
    brutos: Mapping[str, str] = field(default_factory=dict, compare=False)


@dataclass(frozen=True)
class LinhaCalculada:
    """O que aconteceu com a linha: tributos calculados ou o motivo da recusa."""

    linha: LinhaDoLote
    resultado: ResultadoCalculo | None = None
    erro: str | None = None
