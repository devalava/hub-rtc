"""Pedido de DANFSe: o XML da NFS-e nacional e como o PDF deve ser desenhado."""

from dataclasses import dataclass
from enum import IntEnum

from hub_rtc.dominio.erros import OperacaoInvalida

# Igual ao padrão do motor (XML_MAX_SIZE_BYTES): acima disso ele recusaria de qualquer jeito.
TAMANHO_MAXIMO_XML = 5 * 1024 * 1024
MENSAGEM_XML_GRANDE = "O XML passa de 5 MB, o limite do gerador de DANFSe."


class SituacaoNota(IntEnum):
    """Situação impressa no DANFSe (parâmetro stc do motor)."""

    VALIDA = 0
    SUBSTITUIDA = 1
    CANCELADA = 2


@dataclass(frozen=True)
class PedidoDanfse:
    """O XML completo da NFS-e já emitida (a raiz é NFSe), como bytes, sem alteração."""

    xml: bytes
    situacao: SituacaoNota = SituacaoNota.VALIDA
    canhoto: bool = True

    def __post_init__(self) -> None:
        if not self.xml.strip():
            raise OperacaoInvalida("Informe o XML da NFS-e.")
        if len(self.xml) > TAMANHO_MAXIMO_XML:
            raise OperacaoInvalida(MENSAGEM_XML_GRANDE)
