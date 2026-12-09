from hub_rtc.dominio.empresa import DadosDaEmpresa, normalizar_cnpj
from hub_rtc.portas.consulta_cnpj import ConsultaDeCnpj


class ConsultarEmpresa:
    """Dados e regime informado de uma empresa, pelo CNPJ digitado (com ou sem pontuação)."""

    def __init__(self, consulta: ConsultaDeCnpj) -> None:
        self._consulta = consulta

    def executar(self, cnpj: str) -> DadosDaEmpresa:
        return self._consulta.consultar(normalizar_cnpj(cnpj))
