"""Cabeçalhos de segurança, limites de envio e de texto, e troca da própria senha."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from hub_rtc.adaptadores.sessoes_hmac import SessoesHmac
from hub_rtc.adaptadores.tentativas_sqlite import TentativasEmSqlite
from hub_rtc.adaptadores.usuarios_em_arquivo import UsuariosEmArquivo
from hub_rtc.casos_de_uso.entrar import Entrar
from hub_rtc.casos_de_uso.identificar import Identificar
from hub_rtc.casos_de_uso.trocar_propria_senha import TrocarPropriaSenha
from hub_rtc.dominio.erros import DadosDeAcessoInvalidos
from hub_rtc.entrada.api import criar_app
from hub_rtc.entrada.api_acesso import criar_exigir_login, criar_roteador_acesso
from hub_rtc.entrada.limites import Numero, Pedido
from hub_rtc.entrada.protecao import TAMANHO_MAXIMO_DO_ENVIO

SENHA = "senha-de-teste-1"
NOVA = "outra-senha-boa-2"


@pytest.fixture
def usuarios(tmp_path: Path) -> UsuariosEmArquivo:
    usuarios = UsuariosEmArquivo(tmp_path / "usuarios.json")
    usuarios.criar("maria", SENHA)
    return usuarios


@pytest.fixture
def cliente(tmp_path: Path, usuarios: UsuariosEmArquivo) -> TestClient:
    sessoes = SessoesHmac(b"s" * 32, timedelta(hours=12))
    tentativas = TentativasEmSqlite(tmp_path / "tentativas.sqlite3", b"s" * 32)
    roteador = criar_roteador_acesso(
        Entrar(usuarios, sessoes, tentativas),
        criar_exigir_login(Identificar(usuarios, sessoes)),
        TrocarPropriaSenha(usuarios, sessoes, tentativas),
    )
    return TestClient(criar_app([roteador]))


def _entrar(cliente: TestClient, senha: str = SENHA) -> dict[str, str]:
    token = cliente.post("/api/entrar", json={"usuario": "maria", "senha": senha}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def _trocar(cliente: TestClient, sessao: dict[str, str], atual: str) -> int:
    pedido = {"senha_atual": atual, "senha_nova": NOVA}
    resposta = cliente.post("/api/eu/senha", json=pedido, headers=sessao)
    return int(resposta.status_code)


def test_telas_e_api_tem_os_cabecalhos_de_seguranca(cliente: TestClient) -> None:
    for caminho in ("/entrar.html", "/api/saude"):
        cabecalhos = cliente.get(caminho).headers
        assert cabecalhos["x-content-type-options"] == "nosniff"
        assert cabecalhos["x-frame-options"] == "SAMEORIGIN"
        assert "default-src 'self'" in cabecalhos["content-security-policy"]
    assert cliente.get("/docs").status_code == 404
    assert cliente.get("/openapi.json").status_code == 404


def test_envio_grande_demais_e_recusado(cliente: TestClient) -> None:
    resposta = cliente.post("/api/entrar", content=b"x" * (TAMANHO_MAXIMO_DO_ENVIO + 1))
    assert resposta.status_code == 413
    assert resposta.headers["x-content-type-options"] == "nosniff"


def test_trocar_a_propria_senha_derruba_as_outras_sessoes(cliente: TestClient) -> None:
    esta, outra = _entrar(cliente), _entrar(cliente)
    pedido = {"senha_atual": SENHA, "senha_nova": NOVA}
    resposta = cliente.post("/api/eu/senha", json=pedido, headers=esta)
    nova_sessao = {"Authorization": f"Bearer {resposta.json()['token']}"}

    assert cliente.get("/api/eu", headers=nova_sessao).status_code == 200
    assert cliente.get("/api/eu", headers=outra).status_code == 401
    assert cliente.get("/api/eu", headers=esta).status_code == 401


def test_senha_trocada_pelo_administrador_derruba_a_sessao(
    cliente: TestClient, usuarios: UsuariosEmArquivo
) -> None:
    sessao = _entrar(cliente)
    usuarios.trocar_senha("maria", NOVA)
    assert cliente.get("/api/eu", headers=sessao).status_code == 401


def test_senha_atual_errada_nao_troca_e_conta_para_o_bloqueio(cliente: TestClient) -> None:
    sessao = _entrar(cliente)
    for _ in range(5):
        assert _trocar(cliente, sessao, "errada-errada") == 422
    assert _trocar(cliente, sessao, SENHA) == 429


def test_senha_nova_tem_no_maximo_24_caracteres(usuarios: UsuariosEmArquivo) -> None:
    usuarios.trocar_senha("maria", "a" * 24)
    with pytest.raises(DadosDeAcessoInvalidos):
        usuarios.trocar_senha("maria", "a" * 25)


def test_troca_nao_vale_se_a_senha_ja_mudou(usuarios: UsuariosEmArquivo) -> None:
    conferida = usuarios.conferir("maria", SENHA)
    usuarios.trocar_senha("maria", NOVA)  # o administrador redefiniu no meio do caminho
    with pytest.raises(DadosDeAcessoInvalidos):
        usuarios.trocar_senha("maria", "terceira-senha-3", se_marca=conferida)
    assert usuarios.senha_confere("maria", NOVA)


def test_trocas_ao_mesmo_tempo_nao_trazem_de_volta_quem_foi_removido(
    usuarios: UsuariosEmArquivo,
) -> None:
    usuarios.criar("joao", SENHA, admin=True)
    with ThreadPoolExecutor(max_workers=4) as executor:
        trocas = [executor.submit(usuarios.trocar_senha, "maria", NOVA) for _ in range(6)]
        remocao = executor.submit(usuarios.remover, "joao")
    remocao.result()
    assert all(t.result() for t in trocas)
    assert usuarios.obter("joao") is None


@pytest.mark.parametrize("valor", ["1" * 40, "1e999999999"])
def test_numero_gigante_e_recusado(valor: str) -> None:
    class Modelo(Pedido):
        valor: Numero

    with pytest.raises(ValidationError):
        Modelo.model_validate({"valor": valor})
