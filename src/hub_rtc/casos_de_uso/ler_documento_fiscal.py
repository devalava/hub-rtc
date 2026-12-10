from hub_rtc.dominio.documento_fiscal import ArquivoLido, ler_arquivo


class LerDocumentoFiscal:
    """Lançamentos propostos pelas notas de um XML (NF-e ou NFS-e), do ponto de vista da empresa."""

    def executar(self, cnpj_da_empresa: str, xml: bytes) -> ArquivoLido:
        return ler_arquivo(xml, cnpj_da_empresa)
