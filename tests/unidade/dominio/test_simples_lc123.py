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


def test_reproduz_o_das_do_relatorio_do_dominio() -> None:
    # Relatório "Simulação Reforma Tributária" do Domínio, 10/2026: Anexo III, 2ª faixa,
    # ISS fora do DAS (ISS fixo), receita de R$ 19.012,73 e DAS de R$ 889,50.
    enquadramento = enquadrar("III", Decimal(216_670))
    receita = Decimal("19012.73")

    das = {
        t: (receita * p / 100).quantize(Decimal("0.01"))
        for t, p in enquadramento.por_tributo.items()
        if t != ISS
    }

    assert enquadramento.faixa == 2
    assert das == {
        "irpj": Decimal("52.32"),
        "csll": Decimal("45.78"),
        "cpp": Decimal("567.71"),
        "pis": Decimal("39.90"),
        "cofins": Decimal("183.79"),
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
