import pytest

from hub_rtc.dominio.danfse import TAMANHO_MAXIMO_XML, PedidoDanfse, SituacaoNota
from hub_rtc.dominio.erros import OperacaoInvalida


def test_padrao_e_nota_valida_com_canhoto() -> None:
    pedido = PedidoDanfse(b"<NFSe/>")

    assert pedido.situacao is SituacaoNota.VALIDA
    assert pedido.canhoto is True


def test_situacoes_tem_os_codigos_do_motor() -> None:
    assert [int(s) for s in SituacaoNota] == [0, 1, 2]


@pytest.mark.parametrize("xml", [b"", b"   \n\t "])
def test_xml_vazio_e_recusado(xml: bytes) -> None:
    with pytest.raises(OperacaoInvalida, match="Informe o XML"):
        PedidoDanfse(xml)


def test_xml_acima_do_limite_do_motor_e_recusado() -> None:
    PedidoDanfse(b"a" * TAMANHO_MAXIMO_XML)

    with pytest.raises(OperacaoInvalida, match="5 MB"):
        PedidoDanfse(b"a" * (TAMANHO_MAXIMO_XML + 1))
