from decimal import Decimal

import pytest

from hub_rtc.dominio.apuracao import TipoDeLancamento
from hub_rtc.dominio.documento_fiscal import ler_documento
from hub_rtc.dominio.erros import OperacaoInvalida

D = Decimal
EMPRESA = "11222333000181"
OUTRA = "11444777000161"
ALFANUMERICA = "12ABC34501DE35"
CHAVE = "35260711222333000181550010000000011000000011"


def item(  # noqa: PLR0913, PLR0917
    produto: str, valor: str, extras: str = "", classificacao: str = "", cfop: str = "5102"
) -> str:
    imposto = (
        f"<imposto><IBSCBS><CST>200</CST><cClassTrib>{classificacao}</cClassTrib></IBSCBS></imposto>"
        if classificacao
        else ""
    )
    return (
        f"<det><prod><xProd>{produto}</xProd><CFOP>{cfop}</CFOP><vProd>{valor}</vProd>{extras}</prod>"
        f"{imposto}</det>"
    )


def nfe(  # noqa: PLR0913, PLR0917
    emitente: str = EMPRESA,
    destinatario: str = OUTRA,
    itens: str = "",
    tp_nf: str = "1",
    crt: str = "3",
    protocolo: str | None = "100",
    finalidade: str = "1",
    raiz: str = "nfeProc",
) -> bytes:
    itens = itens or item("Mercadoria", "100.00")
    prot = f"<protNFe><infProt><cStat>{protocolo}</cStat></infProt></protNFe>" if protocolo else ""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<{raiz} xmlns="http://www.portalfiscal.inf.br/nfe"><NFe>'
        f'<infNFe Id="NFe{CHAVE}">'
        f"<ide><nNF>11</nNF><dhEmi>2026-07-14T10:00:00-03:00</dhEmi><tpNF>{tp_nf}</tpNF>"
        f"<finNFe>{finalidade}</finNFe></ide>"
        f"<emit><CNPJ>{emitente}</CNPJ><xNome>EMITENTE LTDA</xNome><CRT>{crt}</CRT></emit>"
        f"<dest><CNPJ>{destinatario}</CNPJ><xNome>DESTINO SA</xNome></dest>"
        f"{itens}</infNFe></NFe>{prot}</{raiz}>"
    ).encode()


def nfse(  # noqa: PLR0913, PLR0917
    prestador: str = EMPRESA, tomador: str = OUTRA, simples: str = "1", valor: str = "250.50"
) -> bytes:
    return (
        '<?xml version="1.0" encoding="UTF-8"?><NFSe versao="1.00" xmlns="http://www.sped.fazenda.gov.br/nfse">'
        '<infNFSe Id="NFS3550308226"><nNFSe>10</nNFSe><DPS><infDPS>'
        "<dhEmi>2026-07-14T10:00:00-03:00</dhEmi><dCompet>2026-07-14</dCompet>"
        f"<prest><CNPJ>{prestador}</CNPJ><regTrib><opSimpNac>{simples}</opSimpNac></regTrib></prest>"
        f"<toma><CNPJ>{tomador}</CNPJ><xNome>TOMADOR LTDA</xNome></toma>"
        "<serv><cServ><xDescServ>Consultoria contábil</xDescServ></cServ></serv>"
        f"<valores><vServPrest><vServ>{valor}</vServ></vServPrest></valores>"
        "</infDPS></DPS>"
        f"<emit><CNPJ>{prestador}</CNPJ><xNome>PRESTADOR SA</xNome></emit>"
        "</infNFSe></NFSe>"
    ).encode()


def test_nfe_emitida_pela_empresa_de_saida_e_venda_de_mercadoria() -> None:
    documento = ler_documento(nfe(), EMPRESA)

    assert (documento.tipo_documento, documento.numero, documento.competencia) == (
        "NF-e",
        "11",
        "2026-07",
    )
    assert documento.chave == CHAVE
    (lancamento,) = documento.lancamentos
    assert lancamento.tipo is TipoDeLancamento.PRESTADO
    assert lancamento.mercadoria is True
    assert lancamento.valor == D("100.00")
    assert lancamento.classificacao_tributaria == "000001"
    assert lancamento.descricao == "NF-e nº 11 · DESTINO SA · Mercadoria"
    assert documento.avisos == ()


def test_nfe_agrupa_itens_por_classificacao_e_usa_a_da_nota() -> None:
    itens = (
        item("Item A", "100.00", "<vFrete>10.00</vFrete><vDesc>5.00</vDesc>", "000001")
        + item("Item B", "50.00", classificacao="000001")
        + item("Item C", "200.00", classificacao="200052")
    )

    documento = ler_documento(nfe(itens=itens), EMPRESA)

    resumo = [(x.classificacao_tributaria, x.valor, x.descricao) for x in documento.lancamentos]
    assert resumo == [
        ("000001", D("155.00"), "NF-e nº 11 · DESTINO SA · Item A e outros"),
        ("200052", D("200.00"), "NF-e nº 11 · DESTINO SA · Item C"),
    ]


def test_nfe_recebida_e_compra_e_fornecedor_do_simples_vem_do_crt() -> None:
    regular = ler_documento(nfe(OUTRA, EMPRESA, crt="3"), EMPRESA).lancamentos[0]
    simples = ler_documento(nfe(OUTRA, EMPRESA, crt="1"), EMPRESA).lancamentos[0]
    mei = ler_documento(nfe(OUTRA, EMPRESA, crt="4"), EMPRESA).lancamentos[0]

    assert regular.tipo is TipoDeLancamento.COMPRA
    assert regular.fornecedor_do_simples is False
    assert regular.mercadoria is False
    assert simples.fornecedor_do_simples is True
    assert mei.fornecedor_do_simples is True


def test_nfe_com_excesso_de_sublimite_avisa() -> None:
    documento = ler_documento(nfe(OUTRA, EMPRESA, crt="2"), EMPRESA)

    assert documento.lancamentos[0].fornecedor_do_simples is False
    assert "excesso de sublimite" in documento.avisos[0]


def test_nfe_de_entrada_emitida_pela_propria_empresa_vira_compra_com_aviso() -> None:
    documento = ler_documento(nfe(tp_nf="0"), EMPRESA)

    assert documento.lancamentos[0].tipo is TipoDeLancamento.COMPRA
    assert "entrada emitida pela própria empresa" in documento.avisos[0]


def test_nfe_sem_protocolo_avisa_e_nao_autorizada_e_recusada() -> None:
    sem = ler_documento(nfe(protocolo=None, raiz="NFe"), EMPRESA)
    assert "sem protocolo" in sem.avisos[0]
    with pytest.raises(OperacaoInvalida, match="cStat 110"):
        ler_documento(nfe(protocolo="110"), EMPRESA)


def test_nfe_de_devolucao_e_de_terceiros_sao_recusadas() -> None:
    with pytest.raises(OperacaoInvalida, match="devolução"):
        ler_documento(nfe(finalidade="4"), EMPRESA)
    with pytest.raises(OperacaoInvalida, match="nem destinatária"):
        ler_documento(nfe(), "00000000000191")


def test_cfop_de_outras_operacoes_avisa() -> None:
    documento = ler_documento(nfe(itens=item("Conserto", "10.00", cfop="5949")), EMPRESA)

    assert "CFOP 5949" in documento.avisos[0]


def test_cnpj_alfanumerico_da_empresa() -> None:
    documento = ler_documento(nfe(emitente=ALFANUMERICA), "12.abc.345/01de-35")

    assert documento.lancamentos[0].tipo is TipoDeLancamento.PRESTADO


def test_nfse_prestada_pela_empresa_e_servico_prestado() -> None:
    documento = ler_documento(nfse(), EMPRESA)

    assert (documento.tipo_documento, documento.numero, documento.competencia) == (
        "NFS-e",
        "10",
        "2026-07",
    )
    assert documento.chave == "NFS3550308226"
    (lancamento,) = documento.lancamentos
    assert lancamento.tipo is TipoDeLancamento.PRESTADO
    assert lancamento.mercadoria is False
    assert lancamento.valor == D("250.50")
    assert lancamento.descricao == "NFS-e nº 10 · TOMADOR LTDA · Consultoria contábil"


@pytest.mark.parametrize(("opcao", "simples"), [("1", False), ("2", True), ("3", True)])
def test_nfse_tomada_e_servico_tomado_e_simples_vem_de_opsimpnac(opcao: str, simples: bool) -> None:
    lancamento = ler_documento(nfse(OUTRA, EMPRESA, simples=opcao), EMPRESA).lancamentos[0]

    assert lancamento.tipo is TipoDeLancamento.TOMADO
    assert lancamento.fornecedor_do_simples is simples
    assert "PRESTADOR SA" in lancamento.descricao


def test_nfse_de_terceiros_e_sem_valor_sao_recusadas() -> None:
    with pytest.raises(OperacaoInvalida, match="nem tomadora"):
        ler_documento(nfse(), "00000000000191")
    with pytest.raises(OperacaoInvalida, match="não tem valor"):
        ler_documento(nfse(valor="0"), EMPRESA)


def test_layout_municipal_e_documento_desconhecido_sao_recusados() -> None:
    with pytest.raises(OperacaoInvalida, match="municipal"):
        ler_documento(b"<CompNfse><Nfse/></CompNfse>", EMPRESA)
    with pytest.raises(OperacaoInvalida, match="não reconhecido"):
        ler_documento(b"<procEventoNFe/>", EMPRESA)


def test_xml_invalido_doctype_entity_e_utf16_sao_recusados() -> None:
    with pytest.raises(OperacaoInvalida, match="não é um XML válido"):
        ler_documento(b"<NFSe><infNFSe>", EMPRESA)
    bomba = b'<!DOCTYPE x [<!ENTITY a "aaaa">]><NFSe/>'
    with pytest.raises(OperacaoInvalida, match="DOCTYPE"):
        ler_documento(bomba, EMPRESA)
    with pytest.raises(OperacaoInvalida, match="ENTITY"):
        ler_documento(b'<!entity a "b"><NFSe/>', EMPRESA)
    with pytest.raises(OperacaoInvalida, match="UTF-16"):
        ler_documento("<NFSe/>".encode("utf-16"), EMPRESA)


def test_le_xml_em_iso_8859_1_com_acentos() -> None:
    xml = nfse().decode().replace("UTF-8", "ISO-8859-1").replace("contábil", "contábil")

    lancamento = ler_documento(xml.encode("iso-8859-1"), EMPRESA).lancamentos[0]

    assert lancamento.descricao.endswith("Consultoria contábil")


def test_valor_invalido_e_recusado_e_descricao_e_limitada() -> None:
    with pytest.raises(OperacaoInvalida, match="valor inválido"):
        ler_documento(nfse(valor="abc"), EMPRESA)
    with pytest.raises(OperacaoInvalida, match="valor inválido"):
        ler_documento(nfse(valor="NaN"), EMPRESA)
    longa = ler_documento(nfe(itens=item("X" * 300, "10.00")), EMPRESA)
    assert len(longa.lancamentos[0].descricao) == 120
