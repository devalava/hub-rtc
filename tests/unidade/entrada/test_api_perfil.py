"""O perfil pela API, com o app completo e os adaptadores reais em pasta temporária."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hub_rtc.adaptadores.historico_sqlite import HistoricoEmSqlite
from hub_rtc.adaptadores.usuarios_em_arquivo import UsuariosEmArquivo
from hub_rtc.composicao import _com_acesso
from hub_rtc.dominio.perfil import sortear_cor
from hub_rtc.entrada.api import criar_app

SENHA = "uma-senha-longa"
FOTO = "/api/eu/foto"
UM_MEGA = 1024 * 1024
PNG = b"\x89PNG\r\n\x1a\n" + b"dados"
JPEG = b"\xff\xd8\xff" + b"dados"
WEBP = b"RIFF\x00\x00\x00\x00WEBPdados"
SEM_PERFIL = {"cor": None, "tem_foto": False, "foto_versao": None}


@pytest.fixture
def repositorio(tmp_path: Path) -> UsuariosEmArquivo:
    repositorio = UsuariosEmArquivo(tmp_path / "usuarios.json")
    repositorio.criar("maria", SENHA)
    repositorio.criar("joao", SENHA)
    return repositorio


def _hub(diretorio: Path) -> TestClient:
    ambiente = {"HUB_RTC_DIRETORIO_DADOS": str(diretorio)}
    historico = HistoricoEmSqlite(diretorio / "historico.sqlite3")
    return TestClient(criar_app(_com_acesso([], ambiente, historico)))


@pytest.fixture
def cliente(tmp_path: Path, repositorio: UsuariosEmArquivo) -> TestClient:
    return _hub(tmp_path)


def entrar(cliente: TestClient, usuario: str = "maria") -> dict[str, str]:
    corpo = cliente.post("/api/entrar", json={"usuario": usuario, "senha": SENHA}).json()
    return {"Authorization": f"Bearer {corpo['token']}"}


def fotos(diretorio: Path) -> list[Path]:
    return list((diretorio / "fotos").glob("*"))


@pytest.mark.parametrize(
    ("metodo", "rota"),
    [("GET", "perfil"), ("GET", "foto"), ("PUT", "foto"), ("DELETE", "foto"), ("POST", "cor")],
)
def test_sem_login_devolve_401(cliente: TestClient, metodo: str, rota: str) -> None:
    assert cliente.request(metodo, f"/api/eu/{rota}").status_code == 401


def test_usuario_sem_nada_guardado(cliente: TestClient) -> None:
    maria = entrar(cliente)

    assert cliente.get("/api/eu/perfil", headers=maria).json() == SEM_PERFIL
    assert cliente.get(FOTO, headers=maria).status_code == 404
    assert cliente.delete(FOTO, headers=maria).json() == SEM_PERFIL


@pytest.mark.parametrize(
    ("imagem", "tipo"), [(PNG, "image/png"), (JPEG, "image/jpeg"), (WEBP, "image/webp")]
)
def test_o_tipo_vem_do_conteudo_e_nao_do_cabecalho(
    cliente: TestClient, imagem: bytes, tipo: str
) -> None:
    maria = entrar(cliente)

    enviado = cliente.put(FOTO, headers={**maria, "Content-Type": "text/html"}, content=imagem)
    resposta = cliente.get(FOTO, headers=maria)

    assert enviado.json()["tem_foto"] is True
    assert (resposta.content, resposta.headers["content-type"]) == (imagem, tipo)


@pytest.mark.parametrize("conteudo", [b"", b"<svg></svg>", b"RIFF\x00\x00\x00\x00WAVE", b"GIF89a"])
def test_o_que_nao_e_imagem_aceita_e_recusado(
    cliente: TestClient, tmp_path: Path, conteudo: bytes
) -> None:
    resposta = cliente.put(FOTO, headers=entrar(cliente), content=conteudo)

    assert resposta.status_code == 422
    assert fotos(tmp_path) == []


@pytest.mark.parametrize(("tamanho", "status"), [(UM_MEGA, 200), (UM_MEGA + 1, 413)])
def test_limite_de_um_megabyte(cliente: TestClient, tamanho: int, status: int) -> None:
    imagem = PNG + bytes(tamanho - len(PNG))

    assert cliente.put(FOTO, headers=entrar(cliente), content=imagem).status_code == status


def test_trocar_muda_a_versao_e_apagar_remove_o_arquivo(
    cliente: TestClient, tmp_path: Path
) -> None:
    maria = entrar(cliente)
    primeira = cliente.put(FOTO, headers=maria, content=PNG).json()["foto_versao"]
    segunda = cliente.put(FOTO, headers=maria, content=JPEG).json()["foto_versao"]

    assert primeira != segunda
    assert len(fotos(tmp_path)) == 1
    assert cliente.delete(FOTO, headers=maria).json() == SEM_PERFIL
    assert fotos(tmp_path) == []


def test_cada_um_so_ve_o_proprio_perfil(cliente: TestClient) -> None:
    cliente.put(FOTO, headers=entrar(cliente, "joao"), content=PNG)

    assert cliente.get(FOTO, headers=entrar(cliente)).status_code == 404


def test_a_cor_sorteada_fica_guardada(cliente: TestClient, tmp_path: Path) -> None:
    maria = entrar(cliente)

    cor = cliente.post("/api/eu/cor", headers=maria).json()["cor"]
    reiniciado = _hub(tmp_path)

    assert 100 <= cor <= 459
    assert reiniciado.get("/api/eu/perfil", headers=entrar(reiniciado)).json()["cor"] == cor


@pytest.mark.parametrize("atual", [None, 100, 280, 459])
def test_o_sorteio_nunca_repete_a_cor_atual(atual: int | None) -> None:
    sorteadas = {sortear_cor(atual) for _ in range(20_000)}

    assert sorteadas == set(range(100, 460)) - {atual}


def test_trocar_senha_e_papel_preserva_o_perfil(
    cliente: TestClient, repositorio: UsuariosEmArquivo
) -> None:
    repositorio.salvar_foto("maria", PNG)
    repositorio.trocar_cor("maria")
    antes = repositorio.perfil("maria")

    repositorio.trocar_senha("maria", "outra-senha-longa")
    repositorio.definir_admin("maria", True)

    assert repositorio.perfil("maria") == antes


def test_excluir_o_usuario_apaga_foto_e_cor(repositorio: UsuariosEmArquivo, tmp_path: Path) -> None:
    repositorio.salvar_foto("maria", PNG)
    repositorio.trocar_cor("maria")

    repositorio.remover("maria")
    repositorio.criar("maria", SENHA)

    assert fotos(tmp_path) == []
    assert repositorio.foto("maria") is None
    assert repositorio.perfil("maria").cor is None


@pytest.mark.parametrize("metodo", ["PUT", "DELETE"])
def test_cors_libera_os_metodos_da_foto(tmp_path: Path, metodo: str) -> None:
    hub = TestClient(criar_app([], ("https://x.github.io",)))

    resposta = hub.options(
        FOTO,
        headers={"Origin": "https://x.github.io", "Access-Control-Request-Method": metodo},
    )

    assert resposta.status_code == 200
