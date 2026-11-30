from datetime import date
from decimal import Decimal

import pytest

from hub_rtc.dominio.erros import OperacaoInvalida
from hub_rtc.dominio.simples_nacional import (
    AliquotasEfetivas,
    AnexoAliquotas,
    IssNfse,
    ItemSimples,
    OperacaoSimples,
    ParAliquotas,
    RegimeNfse,
)


def um_par() -> ParAliquotas:
    return ParAliquotas(cbs=Decimal("1.1612"), ibs=Decimal("0.0129"))


def umas_aliquotas(**alteracoes: object) -> AliquotasEfetivas:
    dados: dict[str, object] = {"anexos": {"I": AnexoAliquotas(um_par())}}
    return AliquotasEfetivas(**{**dados, **alteracoes})  # type: ignore[arg-type]


def um_item(**alteracoes: object) -> ItemSimples:
    dados: dict[str, object] = {
        "numero": 1,
        "atividade": "01",
        "classificacao_tributaria": "000001",
        "base_calculo": Decimal("1000.00"),
    }
    return ItemSimples(**{**dados, **alteracoes})  # type: ignore[arg-type]


def uma_operacao(**alteracoes: object) -> OperacaoSimples:
    dados: dict[str, object] = {
        "data": date(2027, 3, 15),
        "tipo_documento": 55,
        "crt": 1,
        "aliquotas_efetivas": umas_aliquotas(),
        "itens": (um_item(),),
    }
    return OperacaoSimples(**{**dados, **alteracoes})  # type: ignore[arg-type]


def test_operacao_valida_e_aceita() -> None:
    assert uma_operacao().crt == 1


@pytest.mark.parametrize("invalida", [Decimal("-0.1"), Decimal("100.1")])
def test_aliquota_do_par_precisa_estar_entre_zero_e_cem(invalida: Decimal) -> None:
    with pytest.raises(OperacaoInvalida, match="alíquota efetiva"):
        ParAliquotas(cbs=invalida, ibs=Decimal(0))


def test_ibs_do_par_pode_ser_nulo_no_impedimento_pelo_sublimite() -> None:
    assert ParAliquotas(cbs=Decimal(1), ibs=None).ibs is None


def test_anexo_desconhecido_e_recusado() -> None:
    with pytest.raises(OperacaoInvalida, match="anexo"):
        umas_aliquotas(anexos={"VI": AnexoAliquotas(um_par())})


@pytest.mark.parametrize("crt", [0, 3, 4])
def test_crt_so_pode_ser_1_ou_2(crt: int) -> None:
    with pytest.raises(OperacaoInvalida, match="CRT"):
        uma_operacao(crt=crt)


def test_operacao_precisa_de_ao_menos_um_item() -> None:
    with pytest.raises(OperacaoInvalida, match="ao menos um item"):
        uma_operacao(itens=())


def test_numeros_de_item_nao_podem_repetir() -> None:
    with pytest.raises(OperacaoInvalida, match="repetido"):
        uma_operacao(itens=(um_item(numero=1), um_item(numero=1)))


@pytest.mark.parametrize("atividade", ["1", "001", "ab"])
def test_atividade_precisa_ter_dois_digitos(atividade: str) -> None:
    with pytest.raises(OperacaoInvalida, match="atividade"):
        um_item(atividade=atividade)


def test_classificacao_precisa_ter_seis_digitos() -> None:
    with pytest.raises(OperacaoInvalida, match="classificação"):
        um_item(classificacao_tributaria="1")


@pytest.mark.parametrize("campo", ["base_calculo", "valor_imposto_seletivo"])
def test_valores_do_item_nao_podem_ser_negativos(campo: str) -> None:
    with pytest.raises(OperacaoInvalida, match="negativ"):
        um_item(**{campo: Decimal("-1")})


def test_numero_do_item_precisa_ser_positivo() -> None:
    with pytest.raises(OperacaoInvalida, match="número do item"):
        um_item(numero=0)


def test_nbs_do_item_precisa_ter_nove_digitos() -> None:
    assert um_item(nbs="114051000").nbs == "114051000"
    with pytest.raises(OperacaoInvalida, match="NBS"):
        um_item(nbs="123")


def uma_nfse(**alteracoes: object) -> OperacaoSimples:
    """NFS-e de ME/EPP com IBS, CBS, tributos federais e ISS pelo Simples."""
    dados: dict[str, object] = {
        "tipo_documento": 91,
        "crt": None,
        "regime_nfse": RegimeNfse(situacao_simples=3, regime_ibs_cbs=1, regime_tributos=1),
        "itens": (um_item(atividade="07", iss=IssNfse(tributacao=1, retencao=1)),),
    }
    return uma_operacao(**{**dados, **alteracoes})


def test_nfse_valida_e_aceita_sem_crt() -> None:
    nfse = uma_nfse()

    assert nfse.crt is None
    assert nfse.regime_nfse is not None
    assert nfse.itens[0].iss == IssNfse(tributacao=1, retencao=1)


def test_nfse_nao_aceita_crt() -> None:
    with pytest.raises(OperacaoInvalida, match="NFS-e não tem CRT"):
        uma_nfse(crt=1)


def test_nfse_exige_o_regime_do_prestador() -> None:
    with pytest.raises(OperacaoInvalida, match="situação do prestador no Simples"):
        uma_nfse(regime_nfse=None)


def test_documento_com_crt_exige_crt() -> None:
    with pytest.raises(OperacaoInvalida, match="CRT"):
        uma_operacao(crt=None)


def test_regime_da_nfse_so_vale_na_nfse() -> None:
    with pytest.raises(OperacaoInvalida, match="só valem na NFS-e"):
        uma_operacao(regime_nfse=RegimeNfse(situacao_simples=3))


def test_iss_do_item_so_vale_na_nfse() -> None:
    with pytest.raises(OperacaoInvalida, match="só valem na NFS-e"):
        uma_operacao(itens=(um_item(iss=IssNfse(tributacao=1)),))


@pytest.mark.parametrize(
    ("campos", "mensagem"),
    [
        ({"situacao_simples": 5}, "situação do prestador"),
        ({"situacao_simples": 3, "regime_ibs_cbs": 4}, "regime do IBS e da CBS"),
        ({"situacao_simples": 3, "regime_tributos": 0}, "regime dos tributos"),
    ],
)
def test_codigos_do_regime_da_nfse_fora_do_dominio(campos: dict[str, int], mensagem: str) -> None:
    with pytest.raises(OperacaoInvalida, match=mensagem):
        RegimeNfse(**campos)


@pytest.mark.parametrize(
    ("campos", "mensagem"),
    [
        ({"tributacao": 5}, "tributação do ISS"),
        ({"retencao": 4}, "retenção do ISS"),
        ({"beneficio_municipal": 0}, "benefício municipal"),
    ],
)
def test_codigos_de_iss_fora_do_dominio(campos: dict[str, int], mensagem: str) -> None:
    with pytest.raises(OperacaoInvalida, match=mensagem):
        IssNfse(**campos)


def test_aliquotas_efetivas_sao_obrigatorias_quando_o_simples_calcula() -> None:
    with pytest.raises(OperacaoInvalida, match="alíquotas efetivas"):
        uma_nfse(aliquotas_efetivas=None)
    with pytest.raises(OperacaoInvalida, match="alíquotas efetivas"):
        uma_operacao(aliquotas_efetivas=None)


def test_ibs_e_cbs_pelo_regime_regular_dispensam_aliquotas_efetivas() -> None:
    regime_regular = RegimeNfse(situacao_simples=3, regime_ibs_cbs=3, regime_tributos=1)

    nfse = uma_nfse(regime_nfse=regime_regular, aliquotas_efetivas=None)

    assert nfse.aliquotas_efetivas is None
