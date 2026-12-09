from hub_rtc.dominio.documento_fiscal import DocumentoLido, ler_documento


class LerDocumentoFiscal:
    """Lançamentos propostos por uma NF-e ou NFS-e (XML), do ponto de vista da empresa."""

    def executar(self, cnpj_da_empresa: str, xml: bytes) -> DocumentoLido:
        return ler_documento(xml, cnpj_da_empresa)
