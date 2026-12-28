"""Rota que lê o XML de uma NF-e ou NFS-e e propõe os lançamentos da Apuração."""

import base64
import binascii
from decimal import Decimal
from typing import Protocol

from fastapi import APIRouter
from pydantic import BaseModel, Field

from hub_rtc.dominio.documento_fiscal import (
    TAMANHO_MAXIMO_XML,
    ArquivoLido,
    DocumentoLido,
    LancamentoLido,
)
from hub_rtc.dominio.erros import OperacaoInvalida
from hub_rtc.entrada.limites import Pedido

# Base64 ocupa 4 bytes para cada 3 do XML.
TAMANHO_MAXIMO_BASE64 = TAMANHO_MAXIMO_XML * 4 // 3 + 4


class CasoDeUsoLerDocumento(Protocol):
    def executar(self, cnpj_da_empresa: str, xml: bytes) -> ArquivoLido: ...


class DocumentoPedido(Pedido):
    """O XML vai em base64 para chegar byte a byte (a codificação da nota não é alterada)."""

    cnpj: str = Field(description="CNPJ da empresa, para saber de que lado ela está na nota")
    xml_base64: str = Field(max_length=TAMANHO_MAXIMO_BASE64)

    def xml(self) -> bytes:
        try:
            conteudo = base64.b64decode(self.xml_base64, validate=True)
        except (binascii.Error, ValueError) as erro:
            raise OperacaoInvalida("o XML não veio em base64 válido") from erro
        if len(conteudo) > TAMANHO_MAXIMO_XML:
            raise OperacaoInvalida("o XML passa do limite de 5 MB")
        return conteudo


class LancamentoLidoResposta(BaseModel):
    tipo: str
    valor: Decimal
    descricao: str
    classificacao_tributaria: str
    fornecedor_do_simples: bool
    mercadoria: bool

    @classmethod
    def do_dominio(cls, lancamento: LancamentoLido) -> "LancamentoLidoResposta":
        return cls(
            tipo=lancamento.tipo.value,
            valor=lancamento.valor,
            descricao=lancamento.descricao,
            classificacao_tributaria=lancamento.classificacao_tributaria,
            fornecedor_do_simples=lancamento.fornecedor_do_simples,
            mercadoria=lancamento.mercadoria,
        )


class DocumentoResposta(BaseModel):
    """tipo_documento: NF-e ou NFS-e · chave: identifica a nota (para não contá-la duas vezes) ·
    competencia: AAAA-MM da emissão."""

    tipo_documento: str
    chave: str
    numero: str
    competencia: str
    lancamentos: list[LancamentoLidoResposta]
    avisos: list[str]

    @classmethod
    def do_dominio(cls, documento: DocumentoLido) -> "DocumentoResposta":
        return cls(
            tipo_documento=documento.tipo_documento,
            chave=documento.chave,
            numero=documento.numero,
            competencia=documento.competencia,
            lancamentos=[LancamentoLidoResposta.do_dominio(x) for x in documento.lancamentos],
            avisos=list(documento.avisos),
        )


class ArquivoResposta(BaseModel):
    """Notas do arquivo (um XML pode trazer várias NFS-e) e as que foram recusadas, com o motivo."""

    documentos: list[DocumentoResposta]
    recusadas: list[str]

    @classmethod
    def do_dominio(cls, arquivo: ArquivoLido) -> "ArquivoResposta":
        return cls(
            documentos=[DocumentoResposta.do_dominio(d) for d in arquivo.documentos],
            recusadas=list(arquivo.recusadas),
        )


def criar_roteador_documento(caso_de_uso: CasoDeUsoLerDocumento) -> APIRouter:
    roteador = APIRouter()

    @roteador.post("/api/documentos/xml")
    def ler(pedido: DocumentoPedido) -> ArquivoResposta:
        """Lê um XML de NF-e (modelo 55), NFS-e nacional ou NFS-e ABRASF e propõe os lançamentos."""
        return ArquivoResposta.do_dominio(caso_de_uso.executar(pedido.cnpj, pedido.xml()))

    return roteador
