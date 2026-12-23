import hashlib
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hub_rtc.adaptadores.usuarios_em_arquivo import UsuariosEmArquivo
from hub_rtc.dominio.acesso import Usuario
from hub_rtc.dominio.erros import DadosDeAcessoInvalidos

SENHA = "uma-senha-longa"


def repositorio(tmp_path: Path) -> UsuariosEmArquivo:
    return UsuariosEmArquivo(tmp_path / "dados" / "usuarios.json")


def test_cria_o_usuario_e_confere_a_senha(tmp_path: Path) -> None:
    usuarios = repositorio(tmp_path)

    assert usuarios.criar("Maria", SENHA) == "maria"

    assert usuarios.obter("maria") == Usuario("maria", admin=False)
    assert usuarios.senha_confere("maria", SENHA)
    assert not usuarios.senha_confere("maria", "outra-senha-longa")


def test_usuario_inexistente_nao_entra(tmp_path: Path) -> None:
    assert not repositorio(tmp_path).senha_confere("ninguem", SENHA)


def test_o_arquivo_guarda_so_o_hash_da_senha(tmp_path: Path) -> None:
    usuarios = repositorio(tmp_path)
    usuarios.criar("maria", SENHA)

    conteudo = (tmp_path / "dados" / "usuarios.json").read_text(encoding="utf-8")

    assert SENHA not in conteudo
    assert json.loads(conteudo)["usuarios"]["maria"]["senha"].startswith("scrypt$")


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
    assert usuarios.obter("maria") is None
    assert usuarios.listar() == ()


def test_trocar_ou_remover_usuario_inexistente_e_erro(tmp_path: Path) -> None:
    usuarios = repositorio(tmp_path)

    with pytest.raises(DadosDeAcessoInvalidos):
        usuarios.trocar_senha("ninguem", SENHA)
    with pytest.raises(DadosDeAcessoInvalidos):
        usuarios.remover("ninguem")


def test_administrador_e_guardado_e_pode_mudar(tmp_path: Path) -> None:
    usuarios = repositorio(tmp_path)
    usuarios.criar("chefe", SENHA, admin=True)
    usuarios.criar("maria", SENHA)

    assert usuarios.listar() == (Usuario("chefe", admin=True), Usuario("maria", admin=False))

    usuarios.definir_admin("maria", True)
    usuarios.definir_admin("chefe", False)

    assert usuarios.listar() == (Usuario("chefe", admin=False), Usuario("maria", admin=True))


def test_definir_papel_de_usuario_inexistente_e_erro(tmp_path: Path) -> None:
    with pytest.raises(DadosDeAcessoInvalidos):
        repositorio(tmp_path).definir_admin("ninguem", True)


def test_uma_rajada_de_logins_nao_roda_mais_de_4_scrypt_por_vez(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repositorio = UsuariosEmArquivo(tmp_path / "usuarios.json")
    original, trava = hashlib.scrypt, threading.Lock()
    agora, pico = [0], [0]

    def contado(*args: Any, **kwargs: Any) -> bytes:
        with trava:
            agora[0] += 1
            pico[0] = max(pico[0], agora[0])
        time.sleep(0.01)
        try:
            return original(*args, **kwargs)
        finally:
            with trava:
                agora[0] -= 1

    monkeypatch.setattr(hashlib, "scrypt", contado)
    with ThreadPoolExecutor(max_workers=40) as executor:
        list(executor.map(lambda _: repositorio.senha_confere("maria", SENHA), range(100)))

    assert pico[0] == 4
