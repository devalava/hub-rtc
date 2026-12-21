from decimal import Decimal

import pytest

from hub_rtc.dominio.erros import OperacaoInvalida
from hub_rtc.dominio.regime_atual import (
    BasesDoMes,
    RegimeAtual,
    RegimeDeHoje,
    TributosDeHoje,
    comparar_com_hoje,
    tributos_de_hoje,
)
from hub_rtc.dominio.simples_reforma import fator_local

D = Decimal
PRESUMIDO = RegimeAtual.PRESUMIDO
REAL = RegimeAtual.REAL


def test_presumido_pis_cofins_cumulativos_e_iss_sobre_servicos() -> None:
    hoje = RegimeDeHoje(PRESUMIDO, aliquota_iss=D(5))

    t = tributos_de_hoje(hoje, BasesDoMes(D(20000), D(0), D(37000)))

    assert (t.pis, t.cofins, t.iss, t.icms) == (D("130.00"), D("600.00"), D("1000.00"), D(0))
    assert t.total == D("1730.00")


def test_real_abate_o_credito_das_entradas_e_nao_fica_negativo() -> None:
    hoje = RegimeDeHoje(REAL, aliquota_icms=D(4))

    t = tributos_de_hoje(hoje, BasesDoMes(D(0), D(50000), D(32000)))

    assert t.pis == D("297.00")  # 1,65% de 18.000
    assert t.cofins == D("1368.00")  # 7,6% de 18.000
    assert t.icms == D("2000.00")
    sem_receita = tributos_de_hoje(hoje, BasesDoMes(D(0), D(1000), D(5000)))
    assert (sem_receita.pis, sem_receita.cofins) == (D(0), D(0))


def test_iss_fixo_substitui_a_aliquota() -> None:
    hoje = RegimeDeHoje(PRESUMIDO, aliquota_iss=D(5), iss_fixo_mensal=D(300))

    assert tributos_de_hoje(hoje, BasesDoMes(D(20000), D(0), D(0))).iss == D(300)


def test_iss_e_icms_caem_um_decimo_por_ano_de_2029_a_2032() -> None:
    assert [fator_local(a) for a in (2027, 2028, 2029, 2030, 2031, 2032, 2033, 2040)] == [
        D(1),
        D(1),
        D("0.9"),
        D("0.8"),
        D("0.7"),
        D("0.6"),
        D(0),
        D(0),
    ]


def test_no_ano_da_reforma_pis_e_cofins_somem_e_o_local_cai() -> None:
    hoje = TributosDeHoje(D(130), D(600), D(1000), D(500))

    assert hoje.no_ano(2027) == TributosDeHoje(D(0), D(0), D("1000.00"), D("500.00"))
    assert hoje.no_ano(2030) == TributosDeHoje(D(0), D(0), D("800.00"), D("400.00"))
    assert hoje.no_ano(2033).total == D(0)


def test_comparacao_soma_ibs_cbs_ao_local_restante() -> None:
    hoje = TributosDeHoje(D(130), D(600), D(1000), D(0))

    c = comparar_com_hoje(hoje, 2027, D(500))

    assert c.reforma_total == D("1500.00")
    assert c.diferenca == D("-230.00")
    assert c.diferenca_percentual == D("-13.29")
    assert comparar_com_hoje(TributosDeHoje(), 2033, D(10)).diferenca_percentual is None


def test_recusa_aliquotas_fora_da_faixa_e_iss_fixo_negativo() -> None:
    with pytest.raises(OperacaoInvalida, match="ISS"):
        RegimeDeHoje(PRESUMIDO, aliquota_iss=D(101))
    with pytest.raises(OperacaoInvalida, match="ICMS"):
        RegimeDeHoje(PRESUMIDO, aliquota_icms=D(-1))
    with pytest.raises(OperacaoInvalida, match="fixo"):
        RegimeDeHoje(PRESUMIDO, iss_fixo_mensal=D(-1))
