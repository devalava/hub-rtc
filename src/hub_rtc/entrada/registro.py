"""Ponte das rotas de cálculo para o histórico: quem pediu, o resumo e o texto do pedido."""

from decimal import Decimal
from typing import Protocol

from fastapi import Request

from hub_rtc.dominio.historico import CalculoFeito


class Registrador(Protocol):
    def executar(self, usuario: str, calculo: CalculoFeito) -> None: ...


def anotar(registrador: Registrador | None, request: Request, calculo: CalculoFeito) -> None:
    """Guarda o cálculo no histórico, em nome de quem entrou (a dependência de login o anota)."""
    if registrador is not None:
        registrador.executar(getattr(request.state, "usuario", ""), calculo)


def reais(valor: Decimal) -> str:
    """1234.5 -> 'R$ 1.234,50'."""
    texto = f"{valor:,.2f}"
    return "R$ " + texto.replace(",", "#").replace(".", ",").replace("#", ".")
