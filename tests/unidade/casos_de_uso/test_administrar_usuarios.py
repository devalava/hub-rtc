from pathlib import Path

import pytest

from hub_rtc.adaptadores.tentativas_sqlite import TentativasEmSqlite
from hub_rtc.adaptadores.usuarios_em_arquivo import UsuariosEmArquivo
from hub_rtc.casos_de_uso.administrar_usuarios import AdministrarUsuarios
from hub_rtc.dominio.acesso import Usuario
from hub_rtc.dominio.erros import DadosDeAcessoInvalidos

SENHA = "uma-senha-longa"


@pytest.fixture
def administrar(tmp_path: Path) -> AdministrarUsuarios:
    repositorio = UsuariosEmArquivo(tmp_path / "usuarios.json")
    repositorio.criar("chefe", SENHA, admin=True)
    repositorio.criar("maria", SENHA)
    tentativas = TentativasEmSqlite(tmp_path / "tentativas.sqlite3", b"segredo-de-teste")
    return AdministrarUsuarios(repositorio, tentativas)


def test_cria_usuario_comum_e_administrador(administrar: AdministrarUsuarios) -> None:
    assert administrar.criar("Joao", SENHA, admin=False) == Usuario("joao", admin=False)
    assert administrar.criar("ana", SENHA, admin=True) == Usuario("ana", admin=True)

    assert [u.nome for u in administrar.listar()] == ["ana", "chefe", "joao", "maria"]


def test_remove_outro_usuario(administrar: AdministrarUsuarios) -> None:
    administrar.remover("maria", quem_pede="chefe")

    assert [u.nome for u in administrar.listar()] == ["chefe"]


def test_ninguem_remove_o_proprio_usuario(administrar: AdministrarUsuarios) -> None:
    administrar.definir_admin("maria", True)

    with pytest.raises(DadosDeAcessoInvalidos, match="próprio"):
        administrar.remover("chefe", quem_pede="chefe")


def test_o_ultimo_administrador_nao_some_nem_perde_o_poder(
    administrar: AdministrarUsuarios,
) -> None:
    with pytest.raises(DadosDeAcessoInvalidos, match="ao menos um administrador"):
        administrar.remover("chefe", quem_pede="maria")
    with pytest.raises(DadosDeAcessoInvalidos, match="ao menos um administrador"):
        administrar.definir_admin("chefe", False)


def test_com_dois_administradores_um_pode_perder_o_poder(
    administrar: AdministrarUsuarios,
) -> None:
    administrar.definir_admin("maria", True)

    administrar.definir_admin("chefe", False)

    assert [u for u in administrar.listar() if u.admin] == [Usuario("maria", admin=True)]


def test_troca_a_senha_de_qualquer_usuario(
    administrar: AdministrarUsuarios, tmp_path: Path
) -> None:
    administrar.trocar_senha("Maria", "outra-senha-longa")

    repositorio = UsuariosEmArquivo(tmp_path / "usuarios.json")
    assert repositorio.senha_confere("maria", "outra-senha-longa")
