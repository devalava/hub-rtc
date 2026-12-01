from datetime import date

import pytest

from hub_rtc.casos_de_uso.consultar_codigos import ConsultarCodigos
from hub_rtc.dominio.catalogo import ClassificacaoTributaria, SituacaoTributaria
from hub_rtc.dominio.consulta import DetalheDaClassificacao, Nomenclatura
from hub_rtc.dominio.erros import OperacaoInvalida

DATA = date(2026, 10, 20)
NOMENCLATURA = Nomenclatura("115069000", ("Hospedagem",), False)


class ConsultaFalsa:
    def __init__(self) -> None:
        self.recebidos: list[str] = []

    def ncm(self, codigo: str, data: date) -> Nomenclatura:
        self.recebidos.append(codigo)
        return Nomenclatura(codigo, ("x",), False)

    def nbs(self, codigo: str, data: date) -> Nomenclatura:
        self.recebidos.append(codigo)
        return NOMENCLATURA

    def codigos_de_classificacao_da_nbs(self, codigo: str, data: date) -> tuple[str, ...]:
        return ("000001", "999999")

    def classificacao(self, codigo: str, data: date) -> DetalheDaClassificacao:
        raise NotImplementedError


class CatalogoFalso:
    def situacoes_tributarias(self, data: date) -> tuple[SituacaoTributaria, ...]:
        return (
            SituacaoTributaria(
                "000", "Tributação integral", (ClassificacaoTributaria("000001", "Integral"),)
            ),
        )


def caso() -> tuple[ConsultarCodigos, ConsultaFalsa]:
    consulta = ConsultaFalsa()
    return ConsultarCodigos(consulta, CatalogoFalso()), consulta


def test_ncm_chega_ao_motor_so_com_os_digitos() -> None:
    consultar, consulta = caso()

    consultar.ncm("6109.10.00", DATA)

    assert consulta.recebidos == ["61091000"]


def test_ncm_invalida_nem_chega_ao_motor() -> None:
    consultar, consulta = caso()

    with pytest.raises(OperacaoInvalida):
        consultar.ncm("12", DATA)

    assert consulta.recebidos == []


def test_nbs_traz_cada_classificacao_com_descricao_e_cst_do_catalogo() -> None:
    consultar, _ = caso()

    resultado = consultar.nbs("1.1506.90.00", DATA)

    assert resultado.nomenclatura == NOMENCLATURA
    primeira, desconhecida = resultado.classificacoes
    assert (primeira.codigo, primeira.descricao, primeira.cst) == ("000001", "Integral", "000")
    assert (desconhecida.codigo, desconhecida.descricao, desconhecida.cst) == ("999999", "", "")
