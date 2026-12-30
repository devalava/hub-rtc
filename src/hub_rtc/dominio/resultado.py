"""Tributos calculados pelo motor, já no vocabulário do Hub."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class MemoriaDeCalculo:
    """Explicação, em texto, de como o motor chegou ao valor de um ou mais tributos."""

    tributos: str
    texto: str


@dataclass(frozen=True)
class TributosDoItem:
    numero: int
    base_calculo_ibs_cbs: Decimal
    cbs: Decimal
    ibs_uf: Decimal
    ibs_municipal: Decimal
    imposto_seletivo: Decimal
    # Alíquotas efetivas em %, já com eventual redução aplicada.
    aliquota_cbs: Decimal = Decimal(0)
    aliquota_ibs_uf: Decimal = Decimal(0)
    aliquota_ibs_municipal: Decimal = Decimal(0)
    memorias_de_calculo: tuple[MemoriaDeCalculo, ...] = ()
    # Parcela diferida (CST 510 e 515): não entra no valor a recolher desta operação.
    diferido_cbs: Decimal = Decimal(0)
    diferido_ibs: Decimal = Decimal(0)

    @property
    def ibs(self) -> Decimal:
        return self.ibs_uf + self.ibs_municipal


@dataclass(frozen=True)
class ResultadoCalculo:
    itens: tuple[TributosDoItem, ...]
    # True quando o motor calculou com as alíquotas informadas pelo usuário.
    simulado: bool = False

    @property
    def total_cbs(self) -> Decimal:
        return sum((item.cbs for item in self.itens), Decimal(0))

    @property
    def total_ibs(self) -> Decimal:
        return sum((item.ibs for item in self.itens), Decimal(0))

    @property
    def total_diferido_cbs(self) -> Decimal:
        return sum((item.diferido_cbs for item in self.itens), Decimal(0))

    @property
    def total_diferido_ibs(self) -> Decimal:
        return sum((item.diferido_ibs for item in self.itens), Decimal(0))

    @property
    def total_imposto_seletivo(self) -> Decimal:
        return sum((item.imposto_seletivo for item in self.itens), Decimal(0))
