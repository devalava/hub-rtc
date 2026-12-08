from decimal import Decimal

import pytest

from hub_rtc.dominio.apuracao import (
    AnoDaApuracao,
    Efeito,
    Lancamento,
    PedidoApuracao,
    TipoDeLancamento,
    apurar_ano,
    avisos_do_pedido,
    operacao_do_ano,
)
from hub_rtc.dominio.erros import MotorRejeitouOperacao, OperacaoInvalida
from hub_rtc.dominio.operacao import AliquotasNominais
from hub_rtc.dominio.regime_atual import RegimeAtual, RegimeDeHoje
from hub_rtc.dominio.resultado import ResultadoCalculo, TributosDoItem

D = Decimal
PRESTADO = TipoDeLancamento.PRESTADO
TOMADO = TipoDeLancamento.TOMADO
COMPRA = TipoDeLancamento.COMPRA


def ano(numero: int = 2027, cbs_simples: str = "0", ibs_simples: str = "0") -> AnoDaApuracao:
    return AnoDaApuracao(
        numero, AliquotasNominais(D(10), D("0.5"), D("0.5")), D(cbs_simples), D(ibs_simples)
    )


def pedido(*lancamentos: Lancamento) -> PedidoApuracao:
    return PedidoApuracao("RJ", 3304557, lancamentos, (ano(),))


def motor(operacao_itens: int, cbs: str = "10", ibs: str = "1") -> ResultadoCalculo:
    return ResultadoCalculo(
        tuple(
            TributosDoItem(n, D(0), D(cbs), D(ibs), D(0), D(0))
            for n in range(1, operacao_itens + 1)
        )
    )


def test_efeito_de_cada_lancamento() -> None:
    assert Lancamento(PRESTADO, D(100)).efeito is Efeito.DEBITO
    assert Lancamento(TOMADO, D(100)).efeito is Efeito.CREDITO
    assert Lancamento(COMPRA, D(100)).efeito is Efeito.CREDITO
    assert Lancamento(COMPRA, D(100), fornecedor_do_simples=True).efeito is Efeito.CREDITO_SIMPLES
    assert Lancamento(TOMADO, D(100), gera_credito=False).efeito is Efeito.SEM_CREDITO


def test_tomado_entra_com_tributacao_integral_por_padrao() -> None:
    assert Lancamento(TOMADO, D(100)).classificacao_tributaria == "000001"


@pytest.mark.parametrize(("do_simples", "credita"), [(True, True), (False, False)])
def test_prestado_nao_aceita_opcoes_de_credito(do_simples: bool, credita: bool) -> None:
    with pytest.raises(OperacaoInvalida, match="tomados e compras"):
        Lancamento(PRESTADO, D(100), fornecedor_do_simples=do_simples, gera_credito=credita)


def test_recusa_valor_negativo_descricao_longa_e_classificacao_invalida() -> None:
    with pytest.raises(OperacaoInvalida, match="negativo"):
        Lancamento(TOMADO, D(-1))
    with pytest.raises(OperacaoInvalida, match="120"):
        Lancamento(TOMADO, D(1), descricao="x" * 121)
    with pytest.raises(OperacaoInvalida, match="classificação"):
        Lancamento(TOMADO, D(1), classificacao_tributaria="12")


def test_pedido_exige_lancamento_e_anos_sem_repetir() -> None:
    with pytest.raises(OperacaoInvalida, match="lançamento"):
        PedidoApuracao("RJ", 1, (), (ano(),))
    with pytest.raises(OperacaoInvalida, match="repetido"):
        PedidoApuracao("RJ", 1, (Lancamento(PRESTADO, D(1)),), (ano(), ano()))


def test_apuracao_comeca_em_2027_e_aceita_a_transicao() -> None:
    with pytest.raises(OperacaoInvalida, match="2027"):
        ano(2026)
    assert ano(2030).ano == 2030


def test_motor_recebe_so_prestados_e_creditos_de_fornecedor_regular() -> None:
    p = pedido(
        Lancamento(PRESTADO, D(1000), classificacao_tributaria="200052"),
        Lancamento(COMPRA, D(300), fornecedor_do_simples=True),
        Lancamento(TOMADO, D(200), gera_credito=False),
        Lancamento(TOMADO, D(400)),
    )

    operacao = operacao_do_ano(p, ano())

    assert operacao is not None
    assert [
        (i.numero, i.cst, i.classificacao_tributaria, i.base_calculo) for i in operacao.itens
    ] == [
        (1, "200", "200052", D(1000)),
        (2, "000", "000001", D(400)),
    ]
    assert operacao.fato_gerador.year == 2027


def test_sem_nada_para_o_motor_nao_ha_operacao() -> None:
    p = pedido(Lancamento(COMPRA, D(300), fornecedor_do_simples=True))

    assert operacao_do_ano(p, ano()) is None


def test_debito_menos_credito_e_saldo_credor() -> None:
    p = pedido(
        Lancamento(PRESTADO, D(1000)),
        Lancamento(TOMADO, D(400)),
        Lancamento(COMPRA, D(400)),
    )
    calculado = ResultadoCalculo(
        (
            TributosDoItem(1, D(0), D(100), D(10), D(0), D(0)),
            TributosDoItem(2, D(0), D(80), D(8), D(0), D(0)),
            TributosDoItem(3, D(0), D(70), D(7), D(0), D(0)),
        )
    )

    apurado = apurar_ano(p, ano(), calculado)

    assert apurado.iva.debito.total == D(110)
    assert apurado.iva.credito.total == D(165)
    assert apurado.iva.a_recolher.total == D(0)
    assert apurado.iva.saldo_credor.cbs == D(50)
    assert apurado.iva.saldo_credor.ibs == D(5)
    assert apurado.valor_por_tipo(TOMADO) == D(400)


def test_fornecedor_do_simples_credita_o_que_pagou_no_das_e_sem_credito_fica_zero() -> None:
    p = pedido(
        Lancamento(PRESTADO, D(1000)),
        Lancamento(COMPRA, D(1000), fornecedor_do_simples=True),
        Lancamento(TOMADO, D(500), gera_credito=False),
    )

    apurado = apurar_ano(p, ano(cbs_simples="1.1612", ibs_simples="0.0129"), motor(1))

    simples, pessoal = apurado.lancamentos[1], apurado.lancamentos[2]
    assert (simples.tributos.cbs, simples.tributos.ibs) == (D("11.61"), D("0.13"))
    assert pessoal.tributos.total == D(0)
    assert apurado.iva.credito_fornecedor_simples.total == D("11.74")
    assert apurado.iva.credito_fornecedor_regular.total == D(0)


def test_item_que_o_motor_nao_devolveu_e_erro() -> None:
    p = pedido(Lancamento(PRESTADO, D(1000)), Lancamento(TOMADO, D(1)))

    with pytest.raises(MotorRejeitouOperacao, match="item 2"):
        apurar_ano(p, ano(), motor(1))


def test_avisos() -> None:
    p = PedidoApuracao(
        "RJ",
        1,
        (
            Lancamento(COMPRA, D(1), fornecedor_do_simples=True),
            Lancamento(TOMADO, D(1), gera_credito=False),
        ),
        (ano(2027), ano(2033, cbs_simples="1")),
    )

    avisos = avisos_do_pedido(p)

    assert len(avisos) == 3
    assert "saldo credor" in avisos[0]
    assert "em 2027:" in avisos[1]
    assert avisos[2].startswith("1 lançamento(s)")
    assert avisos_do_pedido(pedido(Lancamento(PRESTADO, D(1)))) == ()


def test_bases_do_mes_separam_servico_mercadoria_e_entradas_com_credito() -> None:
    p = pedido(
        Lancamento(PRESTADO, D(1000)),
        Lancamento(PRESTADO, D(300), mercadoria=True),
        Lancamento(TOMADO, D(200)),
        Lancamento(COMPRA, D(100), fornecedor_do_simples=True),
        Lancamento(TOMADO, D(50), gera_credito=False),
    )

    bases = p.bases_do_mes()

    assert (bases.servicos, bases.mercadorias, bases.entradas_com_credito) == (
        D(1000),
        D(300),
        D(300),
    )


def test_sem_regime_de_hoje_nao_compara_e_com_ele_compara_cada_ano() -> None:
    lancamentos = (Lancamento(PRESTADO, D(1000)),)
    sem = PedidoApuracao("RJ", 1, lancamentos, (ano(),))
    com = PedidoApuracao(
        "RJ", 1, lancamentos, (ano(),), RegimeDeHoje(RegimeAtual.PRESUMIDO, aliquota_iss=D(5))
    )

    assert apurar_ano(sem, ano(), motor(1)).comparacao is None
    comparacao = apurar_ano(com, ano(), motor(1)).comparacao
    assert comparacao is not None
    assert comparacao.hoje.total == D("86.50")  # 0,65% + 3% + 5% de 1.000
    assert comparacao.ibs_cbs_a_recolher == D(11)  # 10 de CBS + 1 de IBS do motor falso
    assert comparacao.reforma_total == D("61.00")  # mais o ISS, que segue cheio em 2027
