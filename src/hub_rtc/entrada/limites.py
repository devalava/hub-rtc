"""Limites comuns dos pedidos: texto e listas não chegam sem tamanho máximo."""

from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

TEXTO_MAXIMO = 200
ITENS_MAXIMOS = 500
# Sem isto um número de um milhão de dígitos, ou 1e999999999, passa.
Numero = Annotated[Decimal, Field(max_digits=30)]


class Pedido(BaseModel):
    """Base dos modelos de entrada. Um campo com max_length próprio vale o dele."""

    model_config = ConfigDict(str_max_length=TEXTO_MAXIMO)
