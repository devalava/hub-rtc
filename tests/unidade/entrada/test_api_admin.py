"""A administração de usuários pela API, com os adaptadores reais em pasta temporária."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hub_rtc.adaptadores.estimativa_em_arquivo import EstimativaEmArquivo
from hub_rtc.adaptadores.historico_sqlite import HistoricoEmSqlite
from hub_rtc.adaptadores.usuarios_em_arquivo import UsuariosEmArquivo
from hub_rtc.composicao import _com_acesso
from hub_rtc.entrada.api import criar_app

SENHA = "uma-senha-longa"
BASE = "/api/admin/usuarios"


@pytest.fixture
def repositorio(tmp_path: Path) -> UsuariosEmArquivo:
    repositorio = UsuariosEmArquivo(tmp_path / "usuarios.json")
    repositorio.criar("chefe", SENHA, admin=True)
    repositorio.criar("maria", SENHA)
    return repositorio


@pytest.fixture
def cliente(tmp_path: Path, repositorio: UsuariosEmArquivo) -> TestClient:
    ambiente = {"HUB_RTC_DIRETORIO_DADOS": str(tmp_path)}
    historico = HistoricoEmSqlite(tmp_path / "historico.sqlite3")
    return TestClient(criar_app(_com_acesso([], ambiente, historico)))


def entrar(cliente: TestClient, usuario: str) -> dict[str, str]:
    corpo = cliente.post("/api/entrar", json={"usuario": usuario, "senha": SENHA}).json()
    return {"Authorization": f"Bearer {corpo['token']}"}


def test_trocar_a_senha_pela_administracao_desbloqueia(cliente: TestClient) -> None:
    chefe = entrar(cliente, "chefe")
    for _ in range(5):
        cliente.post("/api/entrar", json={"usuario": "maria", "senha": "errada-errada"})

    cliente.put(f"{BASE}/maria/senha", headers=chefe, json={"senha": "nova-senha-longa"})
    resposta = cliente.post("/api/entrar", json={"usuario": "maria", "senha": "nova-senha-longa"})

    assert resposta.status_code == 200


def test_sem_login_devolve_401(cliente: TestClient) -> None:
    assert cliente.get(BASE).status_code == 401


def test_usuario_comum_recebe_403_em_todas_as_rotas(cliente: TestClient) -> None:
    maria = entrar(cliente, "maria")

    respostas = [
        cliente.get(BASE, headers=maria),
        cliente.post(BASE, headers=maria, json={"usuario": "novo", "senha": SENHA}),
        cliente.put(f"{BASE}/chefe/senha", headers=maria, json={"senha": SENHA}),
        cliente.put(f"{BASE}/maria/admin", headers=maria, json={"admin": True}),
        cliente.delete(f"{BASE}/chefe", headers=maria),
    ]

    assert [r.status_code for r in respostas] == [403] * 5
    assert respostas[0].json() == {"erro": "Só administradores podem fazer isso."}


def test_administrador_lista_os_usuarios_com_o_papel(cliente: TestClient) -> None:
    resposta = cliente.get(BASE, headers=entrar(cliente, "chefe"))

    assert resposta.json() == [
        {"usuario": "chefe", "admin": True},
        {"usuario": "maria", "admin": False},
    ]


def test_administrador_cria_um_usuario_que_ja_consegue_entrar(cliente: TestClient) -> None:
    chefe = entrar(cliente, "chefe")

    criado = cliente.post(BASE, headers=chefe, json={"usuario": "Joao", "senha": SENHA})

    assert criado.status_code == 201
    assert criado.json() == {"usuario": "joao", "admin": False}
    assert cliente.get("/api/eu", headers=entrar(cliente, "joao")).json()["usuario"] == "joao"


def test_criar_com_senha_curta_ou_nome_repetido_devolve_422_com_o_motivo(
    cliente: TestClient,
) -> None:
    chefe = entrar(cliente, "chefe")

    curta = cliente.post(BASE, headers=chefe, json={"usuario": "novo", "senha": "curta"})
    repetido = cliente.post(BASE, headers=chefe, json={"usuario": "maria", "senha": SENHA})

    assert curta.status_code == repetido.status_code == 422
    assert "10" in curta.json()["erro"]
    assert "já existe" in repetido.json()["erro"]


def test_administrador_troca_a_senha_e_a_antiga_deixa_de_valer(cliente: TestClient) -> None:
    chefe = entrar(cliente, "chefe")

    resposta = cliente.put(f"{BASE}/maria/senha", headers=chefe, json={"senha": "senha-nova-longa"})

    assert resposta.status_code == 204
    antiga = cliente.post("/api/entrar", json={"usuario": "maria", "senha": SENHA})
    nova = cliente.post("/api/entrar", json={"usuario": "maria", "senha": "senha-nova-longa"})
    assert (antiga.status_code, nova.status_code) == (401, 200)


def test_administrador_promove_e_o_poder_vale_na_hora(cliente: TestClient) -> None:
    maria = entrar(cliente, "maria")
    assert cliente.get(BASE, headers=maria).status_code == 403

    cliente.put(f"{BASE}/maria/admin", headers=entrar(cliente, "chefe"), json={"admin": True})

    assert cliente.get(BASE, headers=maria).status_code == 200


def test_remover_usuario_derruba_a_sessao_dele(cliente: TestClient) -> None:
    maria = entrar(cliente, "maria")

    resposta = cliente.delete(f"{BASE}/maria", headers=entrar(cliente, "chefe"))

    assert resposta.status_code == 204
    assert cliente.get("/api/eu", headers=maria).status_code == 401


def test_administrador_nao_remove_a_si_mesmo(cliente: TestClient) -> None:
    resposta = cliente.delete(f"{BASE}/chefe", headers=entrar(cliente, "chefe"))

    assert resposta.status_code == 422
    assert "próprio" in resposta.json()["erro"]


def test_ultimo_administrador_nao_perde_o_poder(cliente: TestClient) -> None:
    resposta = cliente.put(
        f"{BASE}/chefe/admin", headers=entrar(cliente, "chefe"), json={"admin": False}
    )

    assert resposta.status_code == 422
    assert "ao menos um administrador" in resposta.json()["erro"]


def test_administracao_recusa_pedido_vindo_de_outro_site(cliente: TestClient) -> None:
    """A tela do GitHub Pages não administra usuários, mesmo com o token de um administrador."""
    chefe = entrar(cliente, "chefe")

    de_outro_site = cliente.get(BASE, headers={**chefe, "Origin": "https://alguem.github.io"})
    do_proprio_hub = cliente.get(BASE, headers={**chefe, "Origin": "http://testserver"})

    assert de_outro_site.status_code == 403
    assert "próprio sistema" in de_outro_site.json()["erro"]
    assert do_proprio_hub.status_code == 200


def test_aceita_a_origem_do_endereco_publicado_atras_de_proxy(cliente: TestClient) -> None:
    chefe = entrar(cliente, "chefe")

    resposta = cliente.get(
        BASE,
        headers={
            **chefe,
            "Origin": "https://hub.exemplo.com",
            "X-Forwarded-Host": "hub.exemplo.com",
        },
    )

    assert resposta.status_code == 200


def test_estimativa_sem_login_devolve_401(cliente: TestClient) -> None:
    assert cliente.get("/api/estimativa-ibs").status_code == 401
    assert cliente.put("/api/admin/estimativa-ibs", json={"ibs_cheio": "18.7"}).status_code == 401


def test_arquivo_estragado_volta_para_o_padrao(tmp_path: Path) -> None:
    caminho = tmp_path / "estimativa_ibs.txt"
    caminho.write_text("99", encoding="utf-8")
    assert EstimativaEmArquivo(caminho).ler() == "17.7"


def test_usuario_le_mas_nao_troca(cliente: TestClient) -> None:
    maria = entrar(cliente, "maria")

    assert cliente.get("/api/estimativa-ibs", headers=maria).json() == {"ibs_cheio": "17.7"}
    troca = cliente.put("/api/admin/estimativa-ibs", headers=maria, json={"ibs_cheio": "18.7"})
    assert troca.status_code == 403


def test_administrador_troca_para_todos(cliente: TestClient) -> None:
    chefe = entrar(cliente, "chefe")

    cliente.put("/api/admin/estimativa-ibs", headers=chefe, json={"ibs_cheio": "18.7"})
    lido = cliente.get("/api/estimativa-ibs", headers=entrar(cliente, "maria"))
    invalido = cliente.put("/api/admin/estimativa-ibs", headers=chefe, json={"ibs_cheio": "30"})

    assert lido.json() == {"ibs_cheio": "18.7"}
    assert invalido.status_code == 422
