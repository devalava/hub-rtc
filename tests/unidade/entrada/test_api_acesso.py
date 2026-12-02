"""O login de ponta a ponta, com os adaptadores reais gravando em pasta temporária."""

from pathlib import Path

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

from hub_rtc.adaptadores.historico_sqlite import HistoricoEmSqlite
from hub_rtc.adaptadores.usuarios_em_arquivo import UsuariosEmArquivo
from hub_rtc.composicao import _com_acesso
from hub_rtc.entrada.api import criar_app

SENHA = "uma-senha-longa"


def _roteador_de_calculo() -> APIRouter:
    roteador = APIRouter()

    @roteador.get("/api/calculos/exemplo")
    def exemplo() -> dict[str, str]:
        return {"resultado": "calculado"}

    return roteador


@pytest.fixture
def cliente(tmp_path: Path) -> TestClient:
    UsuariosEmArquivo(tmp_path / "usuarios.json").criar("maria", SENHA)
    ambiente = {"HUB_RTC_DIRETORIO_DADOS": str(tmp_path)}
    historico = HistoricoEmSqlite(tmp_path / "historico.sqlite3")
    return TestClient(criar_app(_com_acesso([_roteador_de_calculo()], ambiente, historico)))


def entrar(cliente: TestClient, usuario: str = "maria", senha: str = SENHA) -> dict[str, str]:
    resposta = cliente.post("/api/entrar", json={"usuario": usuario, "senha": senha})
    assert resposta.status_code == 200
    return {"Authorization": f"Bearer {resposta.json()['token']}"}


def test_rota_de_calculo_sem_token_devolve_401(cliente: TestClient) -> None:
    resposta = cliente.get("/api/calculos/exemplo")

    assert resposta.status_code == 401
    assert resposta.json() == {"erro": "Sessão inválida ou expirada. Entre novamente."}
    assert resposta.headers["WWW-Authenticate"] == "Bearer"


def test_com_token_de_quem_entrou_a_rota_responde(cliente: TestClient) -> None:
    cabecalho = entrar(cliente)

    resposta = cliente.get("/api/calculos/exemplo", headers=cabecalho)

    assert resposta.json() == {"resultado": "calculado"}


def test_entrar_devolve_usuario_token_e_validade(cliente: TestClient) -> None:
    corpo = cliente.post("/api/entrar", json={"usuario": " MARIA ", "senha": SENHA}).json()

    assert corpo["usuario"] == "maria"
    assert corpo["token"]
    assert corpo["expira_em"]


def test_quem_sou_eu(cliente: TestClient) -> None:
    assert cliente.get("/api/eu", headers=entrar(cliente)).json() == {
        "usuario": "maria",
        "admin": False,
    }


@pytest.mark.parametrize(("usuario", "senha"), [("maria", "errada-errada"), ("ninguem", SENHA)])
def test_senha_errada_ou_usuario_inexistente_tem_a_mesma_resposta(
    cliente: TestClient, usuario: str, senha: str
) -> None:
    resposta = cliente.post("/api/entrar", json={"usuario": usuario, "senha": senha})

    assert resposta.status_code == 401
    assert resposta.json() == {"erro": "Usuário ou senha incorretos."}


def test_depois_de_cinco_erros_o_usuario_fica_bloqueado_ate_com_a_senha_certa(
    cliente: TestClient,
) -> None:
    for _ in range(5):
        cliente.post("/api/entrar", json={"usuario": "maria", "senha": "errada-errada"})

    resposta = cliente.post("/api/entrar", json={"usuario": "maria", "senha": SENHA})

    assert resposta.status_code == 429
    assert "Tente de novo" in resposta.json()["erro"]


def test_token_de_usuario_removido_deixa_de_valer(cliente: TestClient, tmp_path: Path) -> None:
    cabecalho = entrar(cliente)
    UsuariosEmArquivo(tmp_path / "usuarios.json").remover("maria")

    assert cliente.get("/api/calculos/exemplo", headers=cabecalho).status_code == 401


def test_token_malformado_devolve_401(cliente: TestClient) -> None:
    resposta = cliente.get("/api/eu", headers={"Authorization": "Bearer isto-nao-e-um-token"})

    assert resposta.status_code == 401


def test_saude_e_a_tela_continuam_publicas(cliente: TestClient) -> None:
    assert cliente.get("/api/saude").status_code == 200
    assert cliente.get("/entrar.html").status_code == 200


def test_senha_gigante_e_recusada_antes_de_gastar_processamento(cliente: TestClient) -> None:
    resposta = cliente.post("/api/entrar", json={"usuario": "maria", "senha": "a" * 5000})

    assert resposta.status_code == 422


def test_cors_aceita_o_cabecalho_authorization(tmp_path: Path) -> None:
    ambiente = {"HUB_RTC_DIRETORIO_DADOS": str(tmp_path)}
    historico = HistoricoEmSqlite(tmp_path / "historico.sqlite3")
    app = criar_app(
        _com_acesso([_roteador_de_calculo()], ambiente, historico), ("https://x.github.io",)
    )

    resposta = TestClient(app).options(
        "/api/calculos/exemplo",
        headers={
            "Origin": "https://x.github.io",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )

    assert resposta.status_code == 200
    assert "Authorization" in resposta.headers["access-control-allow-headers"]
