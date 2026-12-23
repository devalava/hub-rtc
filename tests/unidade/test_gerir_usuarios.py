import io
from pathlib import Path

import pytest

from hub_rtc.adaptadores.tentativas_sqlite import TentativasEmSqlite
from hub_rtc.adaptadores.usuarios_em_arquivo import UsuariosEmArquivo
from hub_rtc.dominio.erros import DadosDeAcessoInvalidos, TentativasDemais
from hub_rtc.gerir_usuarios import executar

SENHA = "uma-senha-longa"


def usuarios(tmp_path: Path) -> UsuariosEmArquivo:
    return UsuariosEmArquivo(tmp_path / "usuarios.json")


def tentativas(tmp_path: Path) -> TentativasEmSqlite:
    return TentativasEmSqlite(tmp_path / "tentativas.sqlite3", b"segredo-de-teste")


def com_senha_na_entrada(monkeypatch: pytest.MonkeyPatch, senha: str) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(senha + "\n"))


def test_cria_o_usuario_com_a_senha_da_entrada_padrao(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    com_senha_na_entrada(monkeypatch, SENHA)

    mensagem = executar(
        ["criar", "Maria", "--senha-stdin"], usuarios(tmp_path), tentativas(tmp_path)
    )

    assert mensagem == "Usuário maria criado."
    assert usuarios(tmp_path).senha_confere("maria", SENHA)


def test_senha_curta_na_criacao_e_erro_do_hub(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    com_senha_na_entrada(monkeypatch, "curta")

    with pytest.raises(DadosDeAcessoInvalidos):
        executar(["criar", "maria", "--senha-stdin"], usuarios(tmp_path), tentativas(tmp_path))


def test_troca_a_senha_lista_e_remove(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repositorio = usuarios(tmp_path)
    repositorio.criar("maria", SENHA)

    com_senha_na_entrada(monkeypatch, "nova-senha-longa")
    executar(["senha", "maria", "--senha-stdin"], repositorio, tentativas(tmp_path))
    assert repositorio.senha_confere("maria", "nova-senha-longa")

    assert executar(["listar"], repositorio, tentativas(tmp_path)) == "maria"
    assert "removido" in executar(["remover", "maria"], repositorio, tentativas(tmp_path))
    assert executar(["listar"], repositorio, tentativas(tmp_path)) == "Nenhum usuário cadastrado."


def test_cria_administrador_e_muda_o_papel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repositorio = usuarios(tmp_path)
    com_senha_na_entrada(monkeypatch, SENHA)

    mensagem = executar(
        ["criar", "chefe", "--senha-stdin", "--admin"], repositorio, tentativas(tmp_path)
    )
    assert mensagem == "Usuário chefe criado como administrador."
    repositorio.criar("maria", SENHA)

    assert executar(["listar"], repositorio, tentativas(tmp_path)) == "chefe (administrador)\nmaria"
    assert (
        executar(["admin", "maria"], repositorio, tentativas(tmp_path))
        == "maria agora é administrador."
    )
    assert (
        executar(["comum", "maria"], repositorio, tentativas(tmp_path))
        == "maria agora é usuário comum."
    )


@pytest.mark.parametrize("comando", [["desbloquear", "Maria"], ["senha", "maria", "--senha-stdin"]])
def test_desbloquear_e_trocar_a_senha_liberam_o_nome(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, comando: list[str]
) -> None:
    usuarios(tmp_path).criar("maria", SENHA)
    for _ in range(5):
        tentativas(tmp_path).registrar_tentativa("maria")
    with pytest.raises(TentativasDemais):
        tentativas(tmp_path).registrar_tentativa("maria")
    com_senha_na_entrada(monkeypatch, "nova-senha-longa")

    executar(comando, usuarios(tmp_path), tentativas(tmp_path))

    tentativas(tmp_path).registrar_tentativa("maria")
