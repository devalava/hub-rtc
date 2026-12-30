"""Qual estimativa do IBS cheio as telas usam, em um arquivo no diretório de dados."""

import logging
from pathlib import Path

# Resolução CGIBS 14/2026: a estimativa de 2024 (17,7%) e a atualizada (18,7%).
OPCOES = ("17.7", "18.7")


class EstimativaEmArquivo:
    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho

    def ler(self) -> str:
        """Sem arquivo, ou com arquivo estragado: a primeira opção."""
        try:
            valor = self._caminho.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            return OPCOES[0]
        except (OSError, UnicodeDecodeError):
            logging.getLogger(__name__).warning("não consegui ler %s", self._caminho.name)
            return OPCOES[0]
        return valor if valor in OPCOES else OPCOES[0]

    def guardar(self, valor: str) -> None:
        self._caminho.parent.mkdir(parents=True, exist_ok=True)
        provisorio = self._caminho.with_suffix(".tmp")
        provisorio.write_text(valor, encoding="utf-8")
        provisorio.replace(self._caminho)
