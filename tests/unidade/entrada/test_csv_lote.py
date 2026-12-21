from datetime import date
from decimal import Decimal

import pytest

from hub_rtc.dominio.erros import OperacaoInvalida
from hub_rtc.dominio.lote import LIMITE_DE_LINHAS, LinhaDoLote
from hub_rtc.dominio.operacao import AliquotasNominais
from hub_rtc.entrada.csv_lote import PadroesDoLote, ler_lote

CABECALHO = "Referência;Data;UF;Município;CST;Classificação;NCM;NBS;Preço;Quantidade"
COMPLETA = "Camiseta;2026-10-20;rj;3304557;000;000001;61091000;;49,90;3"


SEM_PADROES = PadroesDoLote()


def ler(
    texto: str, padroes: PadroesDoLote = SEM_PADROES, codificacao: str = "utf-8"
) -> tuple[LinhaDoLote, ...]:
    return ler_lote(texto.encode(codificacao), padroes)


def unica(texto: str, padroes: PadroesDoLote = SEM_PADROES) -> LinhaDoLote:
    linhas = ler(texto, padroes)
    assert len(linhas) == 1
    return linhas[0]


def test_le_uma_linha_completa_no_formato_do_excel_em_portugues() -> None:
    linha = unica(f"{CABECALHO}\n{COMPLETA}")

    assert linha.erro is None and linha.operacao is not None
    operacao = linha.operacao
    assert (operacao.uf, operacao.municipio) == ("RJ", 3304557)
    assert operacao.fato_gerador.isoformat() == "2026-10-20T12:00:00-03:00"
    item = operacao.itens[0]
    assert (item.cst, item.classificacao_tributaria, item.ncm, item.nbs) == (
        "000",
        "000001",
        "61091000",
        None,
    )
    assert item.base_calculo == Decimal("149.70")  # 49,90 x 3
    assert (linha.numero, linha.referencia) == (2, "Camiseta")


def test_base_informada_vale_mais_que_preco_vezes_quantidade() -> None:
    linha = unica(
        "Data;UF;Município;CST;Classificação;Base;Preço;Quantidade\n"
        "2026-10-20;RJ;3304557;000;000001;100,00;7;9"
    )

    assert linha.operacao is not None
    assert linha.operacao.itens[0].base_calculo == Decimal("100.00")


def test_sem_quantidade_vale_uma_unidade() -> None:
    linha = unica(
        "Data;UF;Município;CST;Classificação;Preço\n2026-10-20;RJ;3304557;000;000001;80,5"
    )

    assert linha.operacao is not None
    assert linha.operacao.itens[0].base_calculo == Decimal("80.5")


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [("1.234,56", "1234.56"), ("R$ 1.234,56", "1234.56"), ("1234.56", "1234.56"), ("10", "10")],
)
def test_numeros_em_formato_brasileiro_ou_internacional(texto: str, esperado: str) -> None:
    linha = unica(
        f"Data;UF;Município;CST;Classificação;Base\n2026-10-20;RJ;3304557;000;000001;{texto}"
    )

    assert linha.operacao is not None
    assert linha.operacao.itens[0].base_calculo == Decimal(esperado)


def test_aceita_data_do_excel_dia_barra_mes_barra_ano() -> None:
    linha = unica("Data;UF;Município;CST;Classificação;Base\n20/10/2026;RJ;3304557;000;000001;1")

    assert linha.operacao is not None
    assert linha.operacao.fato_gerador.date() == date(2026, 10, 20)


def test_devolve_os_zeros_que_o_excel_comeu() -> None:
    linha = unica(
        "Data;UF;Município;CST;Classificação;NCM;NBS;Base\n"
        "2026-10-20;RJ;3304557;0;1;1012100;1.0905.21.00;5"
    )

    assert linha.operacao is not None
    item = linha.operacao.itens[0]
    assert (item.cst, item.classificacao_tributaria) == ("000", "000001")
    assert (item.ncm, item.nbs) == ("01012100", "109052100")


@pytest.mark.parametrize("separador", [";", ",", "\t"])
def test_aceita_ponto_e_virgula_virgula_ou_tab(separador: str) -> None:
    cabecalho = separador.join(["Data", "UF", "Município", "CST", "Classificação", "Base"])
    dados = separador.join(["2026-10-20", "RJ", "3304557", "000", "000001", "100.5"])

    linha = unica(f"{cabecalho}\n{dados}")

    assert linha.operacao is not None
    assert linha.operacao.itens[0].base_calculo == Decimal("100.5")


def test_le_arquivo_salvo_como_ansi_do_excel() -> None:
    texto = f"{CABECALHO}\nMedicação ç;2026-10-20;RJ;3304557;200;200032;;;10,00;1"

    linha = ler(texto, codificacao="cp1252")[0]

    assert linha.referencia == "Medicação ç"
    assert linha.erro is None


def test_le_arquivo_utf8_com_bom() -> None:
    linhas = ler_lote(("\ufeff" + CABECALHO + "\n" + COMPLETA).encode("utf-8"), PadroesDoLote())

    assert linhas[0].erro is None


def test_cabecalho_com_sinonimos_sem_acento_e_em_outra_caixa() -> None:
    linha = unica(
        "DATA DA VENDA;Estado;IBGE;Cst;cClassTrib;Valor Total\n"
        "2026-10-20;SP;3550308;000;000001;99,90"
    )

    assert linha.operacao is not None
    assert (linha.operacao.uf, linha.operacao.municipio) == ("SP", 3550308)


def test_valores_padrao_preenchem_o_que_a_planilha_nao_tem() -> None:
    padroes = PadroesDoLote(date(2026, 10, 20), "rj", 3304557)

    linha = unica("CST;Classificação;Base\n000;000001;10", padroes)

    assert linha.operacao is not None
    assert (linha.operacao.uf, linha.operacao.municipio) == ("RJ", 3304557)
    assert linha.operacao.fato_gerador.date() == date(2026, 10, 20)


def test_celula_preenchida_vale_mais_que_o_padrao() -> None:
    padroes = PadroesDoLote(date(2026, 10, 20), "RJ", 3304557)

    linha = unica("UF;CST;Classificação;Base\nSP;000;000001;10", padroes)

    assert linha.operacao is not None
    assert linha.operacao.uf == "SP"


def test_aliquotas_padrao_e_por_linha_para_2027() -> None:
    padrao = AliquotasNominais(Decimal("8.8"), Decimal("10"), Decimal("7"))
    texto = (
        "Data;UF;Município;CST;Classificação;Base;Aliq CBS;Aliq IBS UF;Aliq IBS Municipal\n"
        "2027-01-05;RJ;3304557;000;000001;100;;;\n"
        "2027-01-05;RJ;3304557;000;000001;100;1,5;2,5;3,5"
    )

    sem, com = ler(texto, PadroesDoLote(aliquotas=padrao))

    assert sem.operacao is not None and sem.operacao.aliquotas_nominais == padrao
    assert com.operacao is not None
    assert com.operacao.aliquotas_nominais == AliquotasNominais(
        Decimal("1.5"), Decimal("2.5"), Decimal("3.5")
    )


def test_linhas_em_branco_sao_ignoradas_e_o_numero_da_linha_e_o_do_arquivo() -> None:
    linhas = ler(f"{CABECALHO}\n\n{COMPLETA}\n;;;;;;;;;\n{COMPLETA}")

    assert [linha.numero for linha in linhas] == [3, 5]


@pytest.mark.parametrize(
    ("linha_csv", "trecho"),
    [
        ("x;2026-10-20;RJ;3304557;9999;000001;;;10;1", "CST deve ter 3"),
        ("x;2026-10-20;RJ;3304557;000;;;;10;1", "classificação tributária deve ter 6"),
        ("x;2026-10-20;RJ;3304557;000;000001;;;;1", "informe a base ou o preço"),
        ("x;2026-10-20;RJ;3304557;000;000001;;;abc;1", "preço inválido"),
        ("x;2026-10-20;RJ;3304557;000;000001;;;10;nan", "quantidade inválido"),
        ("x;ontem;RJ;3304557;000;000001;;;10;1", "data inválida"),
        ("x;2026-10-20;R;3304557;000;000001;;;10;1", "UF deve ter duas letras"),
        ("x;2026-10-20;RJ;330455;000;000001;;;10;1", "município deve ter 7 dígitos"),
        ("x;2026-10-20;RJ;3304557;000;000001;;;-5;1", "base de cálculo não pode ser negativa"),
        ("x;2026-10-20;RJ;3304557;000;000001;123456789;;10;1", "NCM deve ter 8"),
    ],
)
def test_linha_com_problema_vira_erro_so_dela(linha_csv: str, trecho: str) -> None:
    linhas = ler(f"{CABECALHO}\n{linha_csv}\n{COMPLETA}")

    ruim, boa = linhas
    assert ruim.operacao is None and ruim.erro is not None and trecho in ruim.erro
    assert boa.operacao is not None and boa.erro is None


def test_tres_aliquotas_ou_nenhuma() -> None:
    linha = unica(
        "Data;UF;Município;CST;Classificação;Base;Aliq CBS\n2027-01-05;RJ;3304557;000;000001;10;8,8"
    )

    assert linha.erro is not None and "três alíquotas" in linha.erro


def test_faltam_colunas_obrigatorias_e_diz_quais() -> None:
    with pytest.raises(OperacaoInvalida) as erro:
        ler("Referência;Preço\nx;10")

    mensagem = str(erro.value)
    for nome in ("cst", "classificacao", "data", "uf", "municipio"):
        assert nome in mensagem


def test_arquivo_vazio_ou_so_com_cabecalho() -> None:
    with pytest.raises(OperacaoInvalida, match="vazio"):
        ler("  \n ")
    with pytest.raises(OperacaoInvalida, match="nenhuma linha de dados"):
        ler(CABECALHO)


def test_limite_de_linhas() -> None:
    linhas = "\n".join([COMPLETA] * (LIMITE_DE_LINHAS + 1))

    with pytest.raises(OperacaoInvalida, match="passa de 2000"):
        ler(f"{CABECALHO}\n{linhas}")
    assert len(ler(f"{CABECALHO}\n" + "\n".join([COMPLETA] * LIMITE_DE_LINHAS))) == LIMITE_DE_LINHAS


def test_aliquota_padrao_nao_vale_para_linha_de_2026() -> None:
    padrao = AliquotasNominais(Decimal("10.4"), Decimal("0.05"), Decimal("0.05"))
    linha = "RJ;3304557;000;000001;100"
    texto = f"Data;UF;Município;CST;Classificação;Base\n31/12/2026;{linha}\n01/01/2027;{linha}\n"

    antes, depois = ler(texto, PadroesDoLote(aliquotas=padrao))

    assert antes.operacao is not None and antes.operacao.aliquotas_nominais is None
    assert depois.operacao is not None and depois.operacao.aliquotas_nominais == padrao


@pytest.mark.parametrize(("texto", "esperado"), [("250.000", "250000"), ("4.800.000", "4800000")])
def test_ponto_sem_virgula_em_dinheiro_e_milhar(texto: str, esperado: str) -> None:
    linha = unica(
        f"Data;UF;Município;CST;Classificação;Base\n05/01/2027;RJ;3304557;000;000001;{texto}\n"
    )

    assert linha.operacao is not None
    assert linha.operacao.itens[0].base_calculo == Decimal(esperado)


def test_aliquota_padrao_de_2027_nao_vale_para_linha_de_2033() -> None:
    padroes = PadroesDoLote(
        data=date(2027, 1, 15),
        aliquotas=AliquotasNominais(Decimal("10.4"), Decimal("0.05"), Decimal("0.05")),
    )
    linha = "RJ;3304557;000;000001;100"
    texto = f"Data;UF;Município;CST;Classificação;Base\n10/01/2028;{linha}\n10/01/2033;{linha}\n"

    mesmo, outro = ler(texto, padroes)

    assert mesmo.operacao is not None and mesmo.operacao.aliquotas_nominais == padroes.aliquotas
    assert outro.operacao is not None and outro.operacao.aliquotas_nominais is None


def test_preco_com_ponto_e_tres_casas_e_recusado_por_ser_ambiguo() -> None:
    cabecalho = "Data;UF;Município;CST;Classificação;Preço;Quantidade"
    texto = f"{cabecalho}\n05/01/2027;RJ;3304557;000;000001;5.899;100\n"

    linha = unica(texto)

    assert linha.operacao is None
    assert "preço ambíguo" in (linha.erro or "")
