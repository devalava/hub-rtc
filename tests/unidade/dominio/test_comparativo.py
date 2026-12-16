from decimal import Decimal

import pytest

from hub_rtc.dominio.comparativo import (
    AliquotasDoAno,
    Cenario,
    Compra,
    Fase,
    Iva,
    ParDeTributos,
    PedidoComparativo,
    Receita,
    apurar_iva,
    avisos_do_pedido,
    comparar_ano,
    das_do_cenario,
    enquadramentos_do_pedido,
    fase_do_ano,
    operacao_do_mes,
)
from hub_rtc.dominio.erros import OperacaoInvalida
from hub_rtc.dominio.operacao import AliquotasNominais
from hub_rtc.dominio.resultado import ResultadoCalculo, TributosDoItem

D = Decimal


def aliquotas(ano: int = 2027) -> AliquotasDoAno:
    return AliquotasDoAno(
        ano=ano,
        nominais=AliquotasNominais(D("8.8"), D("0.05"), D("0.05")),
        fornecedor_simples_cbs=D("1.1612"),
        fornecedor_simples_ibs=D("0.0129"),
    )


def escritorio_de_contabilidade(**alteracoes: object) -> PedidoComparativo:
    """O caso do relatório do Domínio: Anexo III, 2ª faixa, ISS fixo (fora do DAS)."""
    dados: dict[str, object] = {
        "receita_bruta_12_meses": D(216_670),
        "uf": "RJ",
        "municipio": 3304557,
        "receitas": (Receita("III", D("19012.73"), "200052", tributo_local_fora_do_das=True),),
        "anos": (aliquotas(2027), aliquotas(2033)),
        "compras": (Compra(D("26874.94")), Compra(D("1095.00"), fornecedor_do_simples=True)),
    }
    return PedidoComparativo(**{**dados, **alteracoes})  # type: ignore[arg-type]


def total(das: dict[str, Decimal]) -> Decimal:
    return sum(das.values(), D(0))


# ---------- DAS ----------


def test_das_atual_e_o_do_relatorio_do_dominio() -> None:
    das = das_do_cenario(escritorio_de_contabilidade(), Cenario.ATUAL, 2027)

    assert total(das) == D("889.50")
    assert "iss" not in das


def test_no_simples_em_2027_a_cbs_ocupa_pis_e_cofins_e_o_total_nao_muda() -> None:
    das = das_do_cenario(escritorio_de_contabilidade(), Cenario.SIMPLES, 2027)

    # A parte de PIS (39,897) + Cofins (183,786), arredondada uma vez só: 223,68. Somar os dois
    # já arredondados (39,90 + 183,79) daria 223,69: o total pode variar um centavo.
    assert das["cbs"] == D("223.68")
    assert "pis" not in das and "cofins" not in das
    assert total(das) == D("889.49")


def test_no_simples_em_2033_o_iss_fixo_acaba_e_vira_ibs_no_das() -> None:
    das = das_do_cenario(escritorio_de_contabilidade(), Cenario.SIMPLES, 2033)

    # 32% da alíquota efetiva de 6,88% (parte do ISS na 2ª faixa do Anexo III).
    assert das["ibs"] == D("418.59")
    assert total(das) == D("1308.08")


def test_no_hibrido_o_das_perde_pis_e_cofins_como_no_relatorio_do_dominio() -> None:
    das = das_do_cenario(escritorio_de_contabilidade(), Cenario.HIBRIDO, 2027)

    assert total(das) == D("665.81")
    assert "cbs" not in das and "ibs" not in das


def test_no_hibrido_em_2033_icms_tambem_sai_do_das() -> None:
    pedido = escritorio_de_contabilidade(receitas=(Receita("I", D(1000)),))

    teste = das_do_cenario(pedido, Cenario.HIBRIDO, 2027)
    final = das_do_cenario(pedido, Cenario.HIBRIDO, 2033)

    assert "icms" in teste
    assert "icms" not in final


# ---------- transição de 2029 a 2032 ----------


def test_no_simples_em_2030_o_iss_cai_a_80_e_o_ibs_ocupa_os_20_restantes() -> None:
    pedido = escritorio_de_contabilidade(receitas=(Receita("III", D(10_000)),))

    em_2027 = das_do_cenario(pedido, Cenario.SIMPLES, 2027)
    em_2030 = das_do_cenario(pedido, Cenario.SIMPLES, 2030)
    em_2033 = das_do_cenario(pedido, Cenario.SIMPLES, 2033)

    assert em_2030["iss"] == (em_2027["iss"] * D("0.8")).quantize(D("0.01"))
    assert em_2030["ibs"] == (em_2033["ibs"] * D("0.2")).quantize(D("0.01"))
    # Só troca ISS por IBS: o DAS total não muda (até um centavo de arredondamento).
    assert abs(total(em_2030) - total(em_2027)) <= D("0.02")


def test_no_hibrido_em_2031_o_das_guarda_70_do_icms() -> None:
    pedido = escritorio_de_contabilidade(receitas=(Receita("I", D(1000)),))

    cheio = das_do_cenario(pedido, Cenario.HIBRIDO, 2027)
    em_2031 = das_do_cenario(pedido, Cenario.HIBRIDO, 2031)

    assert em_2031["icms"] == (cheio["icms"] * D("0.7")).quantize(D("0.01"))
    assert "ibs" not in em_2031 and "cbs" not in em_2031


def test_no_simples_o_iss_fixo_em_2030_vira_ibs_so_na_parte_que_o_iss_deixa_de_cobrar() -> None:
    das = das_do_cenario(escritorio_de_contabilidade(), Cenario.SIMPLES, 2030)

    assert abs(das["ibs"] - D("418.59") * D("0.2")) <= D("0.02")
    assert "iss" not in das  # a parte do ISS que sobra continua fora do DAS


def test_iss_fixo_cai_com_a_transicao() -> None:
    pedido = escritorio_de_contabilidade(fora_do_das=D(300))

    em_2029 = comparar_ano(pedido, aliquotas(2029), um_iva())
    em_2032 = comparar_ano(pedido, aliquotas(2032), um_iva())

    assert [c.fora_do_das for c in em_2029.cenarios] == [D(300), D(270), D(270)]
    assert [c.fora_do_das for c in em_2032.cenarios] == [D(300), D(180), D(180)]


# ---------- IVA do híbrido ----------


def test_operacao_do_mes_tem_as_vendas_e_so_as_compras_do_regime_regular() -> None:
    operacao = operacao_do_mes(escritorio_de_contabilidade(), aliquotas(2033))

    assert [
        (i.numero, i.cst, i.classificacao_tributaria, i.base_calculo) for i in operacao.itens
    ] == [
        (1, "200", "200052", D("19012.73")),
        (2, "000", "000001", D("26874.94")),
    ]
    assert operacao.fato_gerador.year == 2033
    assert operacao.aliquotas_nominais == aliquotas().nominais


def tributos(numero: int, cbs: str, ibs: str) -> TributosDoItem:
    return TributosDoItem(numero, D(0), D(cbs), D(ibs), D(0), D(0))


def test_apura_debito_das_vendas_e_credito_das_compras() -> None:
    calculado = ResultadoCalculo((tributos(1, "1171.18", "6.65"), tributos(2, "2365.0", "13.44")))

    iva = apurar_iva(escritorio_de_contabilidade(), aliquotas(), calculado)

    assert iva.debito == ParDeTributos(D("1171.18"), D("6.65"))
    assert iva.credito_fornecedor_regular == ParDeTributos(D("2365.0"), D("13.44"))
    # Do optante do Simples, só o que ele pagou no DAS: 1.095,00 x 1,1612% e x 0,0129%.
    assert iva.credito_fornecedor_simples == ParDeTributos(D("12.72"), D("0.14"))


def test_credito_maior_que_debito_vira_saldo_credor_por_tributo() -> None:
    iva = Iva(
        debito=ParDeTributos(D(100), D(50)),
        credito_fornecedor_regular=ParDeTributos(D(30), D(80)),
        credito_fornecedor_simples=ParDeTributos(),
    )

    assert iva.a_recolher == ParDeTributos(D(70), D(0))
    assert iva.saldo_credor == ParDeTributos(D(0), D(30))


# ---------- ano inteiro ----------


def um_iva() -> Iva:
    return Iva(ParDeTributos(D(100), D(10)), ParDeTributos(D(40), D(0)), ParDeTributos())


def test_iss_fixo_continua_ate_2032_e_some_em_2033() -> None:
    pedido = escritorio_de_contabilidade(fora_do_das=D(300))

    em_2027 = comparar_ano(pedido, aliquotas(2027), um_iva())
    em_2033 = comparar_ano(pedido, aliquotas(2033), um_iva())

    assert [c.fora_do_das for c in em_2027.cenarios] == [D(300), D(300), D(300)]
    assert [c.fora_do_das for c in em_2033.cenarios] == [D(300), D(0), D(0)]


def test_total_do_hibrido_soma_das_fora_do_das_e_iva_a_recolher() -> None:
    ano = comparar_ano(escritorio_de_contabilidade(), aliquotas(2027), um_iva())
    hibrido = ano.cenarios[2]

    assert ano.atual.cenario is Cenario.ATUAL
    assert hibrido.cenario is Cenario.HIBRIDO
    assert hibrido.total == D("665.81") + D(60) + D(10)


# ---------- regras de entrada ----------


@pytest.mark.parametrize(
    ("ano", "fase"),
    [
        (2027, Fase.TESTE),
        (2028, Fase.TESTE),
        (2029, Fase.TRANSICAO),
        (2032, Fase.TRANSICAO),
        (2033, Fase.FINAL),
        (2040, Fase.FINAL),
    ],
)
def test_fase_do_ano(ano: int, fase: Fase) -> None:
    assert fase_do_ano(ano) is fase


def test_recusa_ano_anterior_a_2027() -> None:
    with pytest.raises(OperacaoInvalida):
        fase_do_ano(2026)


@pytest.mark.parametrize(
    "alteracao",
    [
        {"receita_bruta_12_meses": D(5_000_000)},
        {"receitas": ()},
        {"anos": (aliquotas(2027), aliquotas(2027))},
        {"receitas": (Receita("VI", D(10)),)},
        {"fora_do_das": D(-1)},
    ],
)
def test_recusa_pedido_invalido(alteracao: dict[str, object]) -> None:
    with pytest.raises(OperacaoInvalida):
        escritorio_de_contabilidade(**alteracao)


def test_avisa_sublimite_e_cpp_do_anexo_iv() -> None:
    pedido = escritorio_de_contabilidade(
        receita_bruta_12_meses=D(4_000_000), receitas=(Receita("IV", D(10)),)
    )

    avisos = avisos_do_pedido(enquadramentos_do_pedido(pedido))

    assert len(avisos) == 2
