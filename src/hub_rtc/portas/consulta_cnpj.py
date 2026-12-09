from typing import Protocol

from hub_rtc.dominio.empresa import DadosDaEmpresa


class ConsultaDeCnpj(Protocol):
    """Quem sabe dizer os dados cadastrais de uma empresa pelo CNPJ (já normalizado)."""

    def consultar(self, cnpj: str) -> DadosDaEmpresa: ...
