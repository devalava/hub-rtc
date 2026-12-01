import json
from pathlib import Path

import pytest

from hub_rtc.adaptadores.usuarios_em_arquivo import UsuariosEmArquivo
from hub_rtc.dominio.erros import DadosDeAcessoInvalidos

SENHA = "uma-senha-longa"


def repositorio(tmp_path: Path) -> UsuariosEmArquivo:
    return UsuariosEmArquivo(tmp_path / "dados" / "usuarios.json")


def test_cria_o_usuario_e_confere_a_senha(tmp_path: Path) -> None:
    usuarios = repositorio(tmp_path)

    assert usuarios.criar("Maria", SENHA) == "maria"

    assert usuarios.existe("maria")
    assert usuarios.senha_confere("maria", SENHA)
    assert not usuarios.senha_confere("maria", "outra-senha-longa")


def test_usuario_inexistente_nao_entra(tmp_path: Path) -> None:
    assert not repositorio(tmp_path).senha_confere("ninguem", SENHA)


def test_o_arquivo_guarda_so_o_hash_da_senha(tmp_path: Path) -> None:
    usuarios = repositorio(tmp_path)
    usuarios.criar("maria", SENHA)

    conteudo = (tmp_path / "dados" / "usuarios.json").read_text(encoding="utf-8")

    assert SENHA not in conteudo
    assert json.loads(conteudo)["usuarios"]["maria"].startswith("scrypt$")


def test_mesma_senha_gera_hashes_diferentes(tmp_path: Path) -> None:
    usuarios = repositorio(tmp_path)
    usuarios.criar("maria", SENHA)
    usuarios.criar("joao", SENHA)

    guardado = json.loads((tmp_path / "dados" / "usuarios.json").read_text(encoding="utf-8"))

    assert guardado["usuarios"]["maria"] != guardado["usuarios"]["joao"]


def test_outra_instancia_enxerga_o_usuario_criado_depois(tmp_path: Path) -> None:
    """O Hub em execução enxerga o usuário que o comando acabou de criar."""
    em_execucao = repositorio(tmp_path)
    repositorio(tmp_path).criar("maria", SENHA)

    assert em_execucao.senha_confere("maria", SENHA)


def test_recusa_usuario_repetido_nome_invalido_e_senha_curta(tmp_path: Path) -> None:
    usuarios = repositorio(tmp_path)
    usuarios.criar("maria", SENHA)

    with pytest.raises(DadosDeAcessoInvalidos, match="já existe"):
        usuarios.criar("MARIA", SENHA)
    with pytest.raises(DadosDeAcessoInvalidos):
        usuarios.criar("a b", SENHA)
    with pytest.raises(DadosDeAcessoInvalidos):
        usuarios.criar("joao", "curta")


def test_troca_a_senha_e_remove_o_usuario(tmp_path: Path) -> None:
    usuarios = repositorio(tmp_path)
    usuarios.criar("maria", SENHA)

    usuarios.trocar_senha("maria", "nova-senha-longa")
    assert usuarios.senha_confere("maria", "nova-senha-longa")
    assert not usuarios.senha_confere("maria", SENHA)

    usuarios.remover("maria")
    assert not usuarios.existe("maria")
    assert usuarios.listar() == ()


def test_trocar_ou_remover_usuario_inexistente_e_erro(tmp_path: Path) -> None:
    usuarios = repositorio(tmp_path)

    with pytest.raises(DadosDeAcessoInvalidos):
        usuarios.trocar_senha("ninguem", SENHA)
    with pytest.raises(DadosDeAcessoInvalidos):
        usuarios.remover("ninguem")
