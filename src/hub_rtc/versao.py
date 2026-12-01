"""Versão do Hub: o número vem do pacote instalado (pyproject.toml) e a data, do build do Docker.

Fica fora das camadas, como a configuração: só a composição a usa.
"""

from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

# Gravado pelo Dockerfile a cada build da imagem; não existe fora do Docker.
ARQUIVO_BUILD = Path(__file__).parent / "build_em.txt"
VERSAO_DESCONHECIDA = "desconhecida"


@dataclass(frozen=True)
class VersaoDoHub:
    versao: str
    build_em: str | None  # data/hora UTC do build (ISO 8601), se conhecida


def versao_do_hub(arquivo_build: Path = ARQUIVO_BUILD) -> VersaoDoHub:
    try:
        versao = metadata.version("hub-rtc")
    except metadata.PackageNotFoundError:
        versao = VERSAO_DESCONHECIDA
    try:
        build_em = arquivo_build.read_text(encoding="utf-8").strip() or None
    except OSError:
        build_em = None
    return VersaoDoHub(versao=versao, build_em=build_em)
