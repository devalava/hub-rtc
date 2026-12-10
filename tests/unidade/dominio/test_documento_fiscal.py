from decimal import Decimal

import pytest

from hub_rtc.dominio.apuracao import TipoDeLancamento
from hub_rtc.dominio.documento_fiscal import DocumentoLido, ler_arquivo
from hub_rtc.dominio.erros import OperacaoInvalida

D = Decimal


def ler_documento(xml: bytes, cnpj: str) -> DocumentoLido:
    arquivo = ler_arquivo(xml, cnpj)
    assert len(arquivo.documentos) == 1
    return arquivo.documentos[0]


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


def test_documento_desconhecido_e_abrasf_sem_infnfse_sao_recusados() -> None:
    with pytest.raises(OperacaoInvalida, match="não reconhecido"):
        ler_documento(b"<procEventoNFe/>", EMPRESA)
    with pytest.raises(OperacaoInvalida, match="não reconhecido"):
        ler_documento(b"<CompNfse/>", EMPRESA)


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


# ---------- NFS-e municipal (ABRASF) ----------


def abrasf_1x(  # noqa: PLR0913, PLR0917
    numero: str = "55",
    prestador: str = EMPRESA,
    tomador: str = OUTRA,
    valor: str = "800.00",
    optante: str = "2",
    cancelada: bool = False,
) -> str:
    cancelamento = (
        "<NfseCancelamento><Confirmacao><Pedido><InfPedidoCancelamento/></Pedido></Confirmacao>"
        "</NfseCancelamento>"
        if cancelada
        else ""
    )
    return (
        f'<CompNfse><Nfse><InfNfse Id="N{numero}"><Numero>{numero}</Numero>'
        "<CodigoVerificacao>ABC</CodigoVerificacao><DataEmissao>2026-07-10T08:00:00</DataEmissao>"
        f"<OptanteSimplesNacional>{optante}</OptanteSimplesNacional>"
        "<Servico><Valores><ValorServicos>"
        f"{valor}</ValorServicos></Valores>"
        "<Discriminacao>Serviços de\n  contabilidade</Discriminacao></Servico>"
        f"<PrestadorServico><IdentificacaoPrestador><Cnpj>{prestador}</Cnpj></IdentificacaoPrestador>"
        "<RazaoSocial>PRESTADOR MUNICIPAL LTDA</RazaoSocial></PrestadorServico>"
        "<TomadorServico><IdentificacaoTomador><CpfCnpj>"
        f"<Cnpj>{tomador}</Cnpj></CpfCnpj></IdentificacaoTomador>"
        "<RazaoSocial>TOMADOR MUNICIPAL SA</RazaoSocial></TomadorServico>"
        f"</InfNfse></Nfse>{cancelamento}</CompNfse>"
    )


def abrasf_204(prestador: str = EMPRESA, tomador: str = OUTRA) -> bytes:
    return (
        '<?xml version="1.0" encoding="UTF-8"?><ConsultarNfseResposta xmlns="http://www.abrasf.org.br/nfse.xsd">'
        "<ListaNfse><CompNfse><Nfse><InfNfse><Numero>9</Numero>"
        "<DataEmissao>2026-08-02T10:00:00</DataEmissao>"
        f"<PrestadorServico><IdentificacaoPrestador><CpfCnpj><Cnpj>{prestador}</Cnpj></CpfCnpj>"
        "</IdentificacaoPrestador><RazaoSocial>PRESTADOR 204</RazaoSocial></PrestadorServico>"
        "<DeclaracaoPrestacaoServico><InfDeclaracaoPrestacaoServico><Competencia>2026-07-01</Competencia>"
        "<Servico><Valores><ValorServicos>1500.00</ValorServicos></Valores>"
        "<Discriminacao>Consultoria</Discriminacao></Servico>"
        f"<Prestador><CpfCnpj><Cnpj>{prestador}</Cnpj></CpfCnpj></Prestador>"
        f"<TomadorServico><IdentificacaoTomador><CpfCnpj><Cnpj>{tomador}</Cnpj></CpfCnpj>"
        "</IdentificacaoTomador><RazaoSocial>TOMADOR 204</RazaoSocial></TomadorServico>"
        "<OptanteSimplesNacional>1</OptanteSimplesNacional>"
        "</InfDeclaracaoPrestacaoServico></DeclaracaoPrestacaoServico>"
        "</InfNfse></Nfse></CompNfse></ListaNfse></ConsultarNfseResposta>"
    ).encode()


def test_abrasf_1x_prestada_vira_servico_prestado_com_aviso_de_classificacao() -> None:
    documento = ler_documento(abrasf_1x().encode(), EMPRESA)

    assert (documento.tipo_documento, documento.numero, documento.competencia) == (
        "NFS-e",
        "55",
        "2026-07",
    )
    (lancamento,) = documento.lancamentos
    assert lancamento.tipo is TipoDeLancamento.PRESTADO
    assert lancamento.valor == D("800.00")
    assert lancamento.classificacao_tributaria == "000001"
    assert lancamento.descricao == (
        "NFS-e nº 55 · TOMADOR MUNICIPAL SA · Serviços de contabilidade"
    )
    assert "não traz a classificação" in documento.avisos[0]


@pytest.mark.parametrize(("optante", "simples"), [("1", True), ("2", False)])
def test_abrasf_tomada_e_servico_tomado_e_simples_vem_do_optante(
    optante: str, simples: bool
) -> None:
    xml = abrasf_1x(prestador=OUTRA, tomador=EMPRESA, optante=optante).encode()

    documento = ler_documento(xml, EMPRESA)

    assert documento.lancamentos[0].tipo is TipoDeLancamento.TOMADO
    assert documento.lancamentos[0].fornecedor_do_simples is simples
    assert "PRESTADOR MUNICIPAL LTDA" in documento.lancamentos[0].descricao
    assert documento.avisos == ()


def test_abrasf_204_usa_a_competencia_e_le_a_lista() -> None:
    documento = ler_documento(abrasf_204(), EMPRESA)

    assert documento.competencia == "2026-07"
    assert documento.lancamentos[0].valor == D("1500.00")
    assert "TOMADOR 204" in documento.lancamentos[0].descricao


def test_lista_com_varias_notas_separa_lidas_e_recusadas() -> None:
    lista = (
        "<ListaNfse>"
        + abrasf_1x("1")
        + abrasf_1x("2", prestador=OUTRA, tomador="00000000000191")
        + abrasf_1x("3", cancelada=True)
        + abrasf_1x("4", prestador=OUTRA, tomador=EMPRESA, valor="10.00")
        + "</ListaNfse>"
    )

    arquivo = ler_arquivo(lista.encode(), EMPRESA)

    assert [d.numero for d in arquivo.documentos] == ["1", "4"]
    assert [d.lancamentos[0].tipo for d in arquivo.documentos] == [
        TipoDeLancamento.PRESTADO,
        TipoDeLancamento.TOMADO,
    ]
    assert len(arquivo.recusadas) == 2
    assert "nº 2: a empresa" in arquivo.recusadas[0]
    assert "nº 3: NFS-e cancelada" in arquivo.recusadas[1]


def test_lista_sem_nenhuma_nota_legivel_e_recusada() -> None:
    um = ("<ListaNfse>" + abrasf_1x("7", cancelada=True) + "</ListaNfse>").encode()
    dois = (
        "<ListaNfse>"
        + abrasf_1x("7", cancelada=True)
        + abrasf_1x("8", cancelada=True)
        + "</ListaNfse>"
    ).encode()

    with pytest.raises(OperacaoInvalida, match="nº 7: NFS-e cancelada"):
        ler_arquivo(um, EMPRESA)
    with pytest.raises(OperacaoInvalida, match="nenhuma das 2 notas"):
        ler_arquivo(dois, EMPRESA)
