import io
from pathlib import Path

import pytest

from hub_rtc.adaptadores.usuarios_em_arquivo import UsuariosEmArquivo
from hub_rtc.dominio.erros import DadosDeAcessoInvalidos
from hub_rtc.gerir_usuarios import executar

SENHA = "uma-senha-longa"


def usuarios(tmp_path: Path) -> UsuariosEmArquivo:
    return UsuariosEmArquivo(tmp_path / "usuarios.json")


def com_senha_na_entrada(monkeypatch: pytest.MonkeyPatch, senha: str) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(senha + "\n"))


def test_cria_o_usuario_com_a_senha_da_entrada_padrao(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    com_senha_na_entrada(monkeypatch, SENHA)

    mensagem = executar(["criar", "Maria", "--senha-stdin"], usuarios(tmp_path))

    assert mensagem == "Usuário maria criado."
    assert usuarios(tmp_path).senha_confere("maria", SENHA)


def test_senha_curta_na_criacao_e_erro_do_hub(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    com_senha_na_entrada(monkeypatch, "curta")

    with pytest.raises(DadosDeAcessoInvalidos):
        executar(["criar", "maria", "--senha-stdin"], usuarios(tmp_path))


def test_troca_a_senha_lista_e_remove(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repositorio = usuarios(tmp_path)
    repositorio.criar("maria", SENHA)

    com_senha_na_entrada(monkeypatch, "nova-senha-longa")
    executar(["senha", "maria", "--senha-stdin"], repositorio)
    assert repositorio.senha_confere("maria", "nova-senha-longa")

    assert executar(["listar"], repositorio) == "maria"
    assert "removido" in executar(["remover", "maria"], repositorio)
    assert executar(["listar"], repositorio) == "Nenhum usuário cadastrado."
