"""A versão do Hub vem do pacote instalado e a data do build, do arquivo gravado pelo Docker."""

import re
import tomllib
from pathlib import Path

from hub_rtc.versao import VersaoDoHub, versao_do_hub

RAIZ = Path(__file__).resolve().parents[2]


def test_le_a_data_do_build_gravada_pelo_docker(tmp_path: Path) -> None:
    arquivo = tmp_path / "build_em.txt"
    arquivo.write_text("2026-12-01T14:03:00Z\n", encoding="utf-8")

    assert versao_do_hub(arquivo).build_em == "2026-12-01T14:03:00Z"


def test_fora_do_docker_nao_ha_data_de_build(tmp_path: Path) -> None:
    assert versao_do_hub(tmp_path / "nao_existe.txt") == VersaoDoHub(
        versao=versao_do_hub(tmp_path / "x").versao, build_em=None
    )


def test_arquivo_de_build_vazio_conta_como_sem_data(tmp_path: Path) -> None:
    arquivo = tmp_path / "build_em.txt"
    arquivo.write_text("\n", encoding="utf-8")

    assert versao_do_hub(arquivo).build_em is None


def test_changelog_registra_a_versao_atual_do_pyproject() -> None:
    """Quem muda o Hub sobe a versão no pyproject e descreve a mudança no CHANGELOG."""
    pyproject = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
    changelog = (RAIZ / "CHANGELOG.md").read_text(encoding="utf-8")

    primeira = re.search(r"^## \[(\d+\.\d+\.\d+)\]", changelog, re.MULTILINE)

    assert primeira is not None
    assert primeira.group(1) == pyproject["project"]["version"]
