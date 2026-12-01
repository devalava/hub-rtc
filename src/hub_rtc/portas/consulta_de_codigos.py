from datetime import date
from typing import Protocol

from hub_rtc.dominio.consulta import DetalheDaClassificacao, Nomenclatura


class ConsultaDeCodigos(Protocol):
    """Quem conhece NCM, NBS e classificações tributárias numa data."""

    def ncm(self, codigo: str, data: date) -> Nomenclatura: ...

    def nbs(self, codigo: str, data: date) -> Nomenclatura: ...

    def codigos_de_classificacao_da_nbs(self, codigo: str, data: date) -> tuple[str, ...]: ...

    def classificacao(self, codigo: str, data: date) -> DetalheDaClassificacao: ...
