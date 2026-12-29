"""O login de ponta a ponta, com os adaptadores reais gravando em pasta temporária."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

from hub_rtc.adaptadores.historico_sqlite import HistoricoEmSqlite
from hub_rtc.adaptadores.usuarios_em_arquivo import UsuariosEmArquivo
from hub_rtc.composicao import _com_acesso
from hub_rtc.dominio.acesso import Sessao, Usuario
from hub_rtc.dominio.erros import NaoAutenticado
from hub_rtc.entrada.api import criar_app
from hub_rtc.entrada.api_acesso import criar_roteador_acesso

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


def _novo_hub(diretorio: Path) -> TestClient:
    """Um Hub recém-ligado sobre os mesmos dados, como depois de reiniciar o container."""
    ambiente = {"HUB_RTC_DIRETORIO_DADOS": str(diretorio)}
    historico = HistoricoEmSqlite(diretorio / "historico.sqlite3")
    return TestClient(criar_app(_com_acesso([_roteador_de_calculo()], ambiente, historico)))


@pytest.mark.parametrize("erros_antes_de_reiniciar", [3, 5])
def test_reiniciar_o_hub_nao_zera_o_bloqueio(
    cliente: TestClient, tmp_path: Path, erros_antes_de_reiniciar: int
) -> None:
    errada = {"usuario": "maria", "senha": "errada-errada"}
    for _ in range(erros_antes_de_reiniciar):
        cliente.post("/api/entrar", json=errada)

    reiniciado = _novo_hub(tmp_path)
    for _ in range(5 - erros_antes_de_reiniciar):
        reiniciado.post("/api/entrar", json=errada)
    resposta = reiniciado.post("/api/entrar", json={"usuario": "maria", "senha": SENHA})

    assert resposta.status_code == 429


def test_acertar_na_quinta_tentativa_entra_e_zera_a_contagem(cliente: TestClient) -> None:
    for _ in range(4):
        cliente.post("/api/entrar", json={"usuario": "maria", "senha": "errada-errada"})

    entrar(cliente)
    entrar(cliente)


def test_falha_interna_nao_conta_como_senha_errada(tmp_path: Path) -> None:
    repositorio = UsuariosEmArquivo(tmp_path / "usuarios.json")
    repositorio.criar("maria", SENHA)
    bom = (tmp_path / "usuarios.json").read_bytes()
    hub = TestClient(_novo_hub(tmp_path).app, raise_server_exceptions=False)
    pedido = {"usuario": "maria", "senha": SENHA}

    (tmp_path / "usuarios.json").write_text("{estragado", encoding="utf-8")
    assert {hub.post("/api/entrar", json=pedido).status_code for _ in range(10)} == {500}
    (tmp_path / "usuarios.json").write_bytes(bom)

    assert hub.post("/api/entrar", json=pedido).status_code == 200


def test_fila_de_logins_nao_trava_o_resto_do_hub() -> None:
    liberar = threading.Event()

    class EntrarPreso:
        def executar(self, nome: str, senha: str, origem: str = "") -> Sessao:
            liberar.wait(timeout=10)
            raise NaoAutenticado("Usuário ou senha incorretos.")

    app = criar_app([criar_roteador_acesso(EntrarPreso(), lambda: Usuario("maria"))])
    pedido = {"usuario": "maria", "senha": SENHA}
    with TestClient(app) as hub, ThreadPoolExecutor(max_workers=61) as executor:
        logins = [executor.submit(hub.post, "/api/entrar", json=pedido) for _ in range(60)]
        time.sleep(0.5)  # a rajada chega antes
        saude = executor.submit(hub.get, "/api/saude")
        try:
            assert saude.result(timeout=3).status_code == 200
        finally:
            liberar.set()
        assert {login.result().status_code for login in logins} == {401}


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


def test_sair_encerra_so_aquela_sessao_no_servidor(cliente: TestClient) -> None:
    primeira = entrar(cliente)
    time.sleep(1.1)  # a validade é em segundos: outra sessão, outro token
    segunda = entrar(cliente)

    assert cliente.post("/api/sair", headers=primeira).status_code == 204

    assert cliente.get("/api/eu", headers=primeira).status_code == 401
    assert cliente.get("/api/eu", headers=segunda).status_code == 200


def test_quem_erra_de_fora_nao_bloqueia_o_dono_da_conta(cliente: TestClient) -> None:
    errado = {"usuario": "maria", "senha": "errada-errada"}
    de_fora = {"X-Forwarded-For": "203.0.113.9"}
    for _ in range(5):
        cliente.post("/api/entrar", json=errado, headers=de_fora)

    assert cliente.post("/api/entrar", json=errado, headers=de_fora).status_code == 429
    certo = {"usuario": "maria", "senha": SENHA}
    do_dono = {"X-Forwarded-For": "198.51.100.7"}
    assert cliente.post("/api/entrar", json=certo, headers=do_dono).status_code == 200


def test_sem_proxy_erros_em_muitos_nomes_nao_bloqueiam_os_outros(cliente: TestClient) -> None:
    for numero in range(21):
        pedido = {"usuario": f"nome{numero}", "senha": "errada-errada"}
        assert cliente.post("/api/entrar", json=pedido).status_code == 401

    assert entrar(cliente)
