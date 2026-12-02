from typing import Protocol

from hub_rtc.dominio.historico import (
    CalculoFeito,
    FiltroDoHistorico,
    ItemDoHistorico,
    RegistroCompleto,
)


class HistoricoDeCalculos(Protocol):
    """Onde ficam guardados os cálculos feitos."""

    def registrar(self, usuario: str, calculo: CalculoFeito, versao_do_motor: str) -> int: ...

    def listar(self, filtro: FiltroDoHistorico) -> tuple[ItemDoHistorico, ...]: ...

    def obter(self, identificador: int) -> RegistroCompleto | None: ...


class VersaoDoMotor(Protocol):
    """Quem sabe dizer, em texto, a versão do motor (e da base de dados dele) em uso."""

    def versao(self) -> str: ...
