from decimal import Decimal

import pytest

from hub_rtc.dominio.erros import OperacaoInvalida
from hub_rtc.dominio.simples_lc123 import ANEXOS, CPP, IRPJ, ISS, enquadrar


@pytest.mark.parametrize("anexo", list(ANEXOS))
def test_partilha_de_cada_faixa_soma_cem_por_cento(anexo: str) -> None:
    for faixa in ANEXOS[anexo]:
        assert sum(faixa.partilha.values()) == Decimal(100)


@pytest.mark.parametrize("anexo", list(ANEXOS))
def test_aliquota_efetiva_e_continua_na_virada_de_faixa(anexo: str) -> None:
    # A dedução existe para isso: no limite da faixa, as duas fórmulas dão a mesma alíquota.
    # Da 5ª para a 6ª não vale: acima de R$ 3,6 milhões o ICMS e o ISS saem do DAS.
    for faixa in ANEXOS[anexo][:-2]:
        antes = enquadrar(anexo, faixa.limite).aliquota_efetiva
        depois = enquadrar(anexo, faixa.limite + Decimal("0.01")).aliquota_efetiva
        assert abs(antes - depois) < Decimal("0.001")


def test_primeira_faixa_cobra_a_aliquota_nominal() -> None:
    enquadramento = enquadrar("I", Decimal(100_000))

    assert enquadramento.faixa == 1
    assert enquadramento.aliquota_efetiva == Decimal(4)


def test_das_da_2a_faixa_do_anexo_iii_com_iss_fixo() -> None:
    # Números inventados, contas pela LC 123: efetiva (250.000 x 11,2% - 9.360) / 250.000 = 7,456%.
    # ISS fora do DAS (ISS fixo); sobre R$ 20.000,00 o DAS é R$ 1.014,01.
    enquadramento = enquadrar("III", Decimal(250_000))
    receita = Decimal("20000.00")

    das = {
        t: (receita * p / 100).quantize(Decimal("0.01"))
        for t, p in enquadramento.por_tributo.items()
        if t != ISS
    }

    assert enquadramento.faixa == 2
    assert das == {
        "irpj": Decimal("59.65"),
        "csll": Decimal("52.19"),
        "cpp": Decimal("647.18"),
        "pis": Decimal("45.48"),
        "cofins": Decimal("209.51"),
    }


def test_iss_acima_de_cinco_por_cento_passa_o_excesso_aos_federais() -> None:
    # LC 123, Anexo III, nota da 5ª faixa: ISS fica em 5% e o IRPJ leva (efetiva - 5%) x 6,02%.
    enquadramento = enquadrar("III", Decimal(3_600_000))
    efetiva = enquadramento.aliquota_efetiva

    assert enquadramento.por_tributo[ISS] == Decimal(5)
    assert sum(enquadramento.por_tributo.values()) == pytest.approx(efetiva)
    assert enquadramento.por_tributo[IRPJ] == pytest.approx(
        (efetiva - 5) * Decimal("0.0602"), abs=Decimal("0.001")
    )


def test_anexo_iv_nao_tem_cpp_no_das() -> None:
    assert CPP not in enquadrar("IV", Decimal(500_000)).por_tributo


def test_acima_do_sublimite_icms_e_iss_saem_do_das() -> None:
    assert ISS not in enquadrar("III", Decimal(4_000_000)).por_tributo


@pytest.mark.parametrize(
    ("anexo", "rbt12"),
    [("VI", Decimal(100_000)), ("I", Decimal(0)), ("I", Decimal("4800000.01"))],
)
def test_recusa_anexo_ou_receita_fora_do_simples(anexo: str, rbt12: Decimal) -> None:
    with pytest.raises(OperacaoInvalida):
        enquadrar(anexo, rbt12)
