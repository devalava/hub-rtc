import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from hub_rtc.adaptadores import tentativas_sqlite
from hub_rtc.adaptadores.tentativas_sqlite import TentativasEmSqlite
from hub_rtc.dominio.erros import TentativasDemais

SEGREDO = b"segredo-de-teste"


class RelogioFalso:
    def __init__(self) -> None:
        self.agora = 1_000_000.0

    def __call__(self) -> float:
        return self.agora


@pytest.fixture
def relogio() -> RelogioFalso:
    return RelogioFalso()


@pytest.fixture
def arquivo(tmp_path: Path) -> Path:
    return tmp_path / "tentativas.sqlite3"


def abrir(arquivo: Path, relogio: RelogioFalso) -> TentativasEmSqlite:
    return TentativasEmSqlite(arquivo, SEGREDO, relogio)


def errar(tentativas: TentativasEmSqlite, nome: str, vezes: int) -> None:
    for _ in range(vezes):
        tentativas.registrar_tentativa(nome)


def linhas(arquivo: Path, tabela: str) -> int:
    conexao = sqlite3.connect(arquivo)
    try:
        return int(conexao.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0])  # noqa: S608
    finally:
        conexao.close()


def test_bloqueia_depois_de_cinco_falhas_e_libera_depois_do_prazo(
    arquivo: Path, relogio: RelogioFalso
) -> None:
    tentativas = abrir(arquivo, relogio)
    errar(tentativas, "maria", 5)

    with pytest.raises(TentativasDemais, match="5 min"):
        tentativas.registrar_tentativa("maria")
    tentativas.registrar_tentativa("joao")  # o bloqueio é só de quem errou

    relogio.agora += 300
    tentativas.registrar_tentativa("maria")


def test_tentar_durante_o_bloqueio_nao_o_prolonga(arquivo: Path, relogio: RelogioFalso) -> None:
    tentativas = abrir(arquivo, relogio)
    errar(tentativas, "maria", 5)
    relogio.agora += 299
    with pytest.raises(TentativasDemais, match="1 min"):
        tentativas.registrar_tentativa("maria")

    relogio.agora += 1
    tentativas.registrar_tentativa("maria")


def test_acerto_zera_a_contagem(arquivo: Path, relogio: RelogioFalso) -> None:
    tentativas = abrir(arquivo, relogio)
    errar(tentativas, "maria", 4)
    tentativas.registrar_sucesso("maria")

    errar(tentativas, "maria", 5)


def test_falhas_antigas_saem_da_contagem_e_do_arquivo(arquivo: Path, relogio: RelogioFalso) -> None:
    tentativas = abrir(arquivo, relogio)
    errar(tentativas, "maria", 4)
    relogio.agora += 900

    tentativas.registrar_tentativa("maria")

    assert linhas(arquivo, "falhas") == 2  # o nome no endereço e o nome no total


def test_pequeno_recuo_do_relogio_nao_libera(arquivo: Path, relogio: RelogioFalso) -> None:
    tentativas = abrir(arquivo, relogio)
    errar(tentativas, "maria", 5)
    relogio.agora -= 60

    with pytest.raises(TentativasDemais, match="5 min"):
        tentativas.registrar_tentativa("maria")


def test_relogio_que_volta_muito_nao_bloqueia_para_sempre(
    arquivo: Path, relogio: RelogioFalso
) -> None:
    tentativas = abrir(arquivo, relogio)
    errar(tentativas, "maria", 5)
    relogio.agora -= 100_000

    tentativas.registrar_tentativa("maria")


def test_pedidos_simultaneos_nao_passam_do_limite(arquivo: Path, relogio: RelogioFalso) -> None:
    tentativas = abrir(arquivo, relogio)

    def passou(_: int) -> bool:
        try:
            tentativas.registrar_tentativa("maria")
        except TentativasDemais:
            return False
        return True

    with ThreadPoolExecutor(max_workers=20) as executor:
        resultados = list(executor.map(passou, range(40)))

    assert resultados.count(True) == 5


def test_o_que_foi_digitado_nao_vai_para_o_disco(arquivo: Path, relogio: RelogioFalso) -> None:
    tentativas = abrir(arquivo, relogio)
    errar(tentativas, "senha-digitada-no-campo-errado", 3)
    errar(tentativas, "outra-senha-no-campo-errado", 5)

    conteudo = arquivo.read_bytes()

    assert b"campo-errado" not in conteudo


def test_o_arquivo_tem_teto_de_registros(
    arquivo: Path, relogio: RelogioFalso, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tentativas_sqlite, "MAXIMO_DE_REGISTROS", 5)
    tentativas = abrir(arquivo, relogio)
    for numero in range(10):
        errar(tentativas, f"inventado{numero}", 1)
    for numero in range(10):
        errar(tentativas, f"bloqueado{numero}", 5)

    assert linhas(arquivo, "falhas") <= 15
    assert linhas(arquivo, "bloqueios") == 5
    with pytest.raises(TentativasDemais):
        tentativas.registrar_tentativa("bloqueado9")


def test_arquivo_corrompido_e_posto_de_lado_e_o_hub_sobe(
    arquivo: Path, relogio: RelogioFalso, caplog: pytest.LogCaptureFixture
) -> None:
    arquivo.write_bytes(b"isto nao e um banco de dados" * 100)

    tentativas = abrir(arquivo, relogio)
    errar(tentativas, "maria", 5)

    assert arquivo.with_name("tentativas.sqlite3.corrompido").exists()
    assert "corrompido" in caplog.text
    with pytest.raises(TentativasDemais):
        tentativas.registrar_tentativa("maria")


@pytest.mark.parametrize("trava", ["BEGIN EXCLUSIVE", "BEGIN IMMEDIATE"])
def test_banco_ocupado_conta_na_memoria_sem_por_o_arquivo_de_lado(  # noqa: PLR0913, PLR0917
    arquivo: Path,
    relogio: RelogioFalso,
    monkeypatch: pytest.MonkeyPatch,
    trava: str,
) -> None:
    errar(abrir(arquivo, relogio), "joao", 5)
    monkeypatch.setattr(tentativas_sqlite, "TEMPO_DE_ESPERA_DO_BANCO_SEGUNDOS", 0.01)
    tentativas = abrir(arquivo, relogio)
    outro = sqlite3.connect(arquivo, isolation_level=None)
    outro.execute(trava)
    try:
        errar(tentativas, "maria", 5)
        with pytest.raises(TentativasDemais):
            tentativas.registrar_tentativa("maria")
    finally:
        outro.close()

    # O disco voltou: o que foi contado na memória continua valendo.
    with pytest.raises(TentativasDemais):
        tentativas.registrar_tentativa("maria")
    with pytest.raises(TentativasDemais):
        tentativas.registrar_tentativa("joao")
    assert not arquivo.with_name("tentativas.sqlite3.corrompido").exists()


def disco_cheio(*_: object) -> None:
    erro = sqlite3.OperationalError("database or disk is full")
    erro.sqlite_errorcode = sqlite3.SQLITE_FULL
    raise erro


def test_disco_cheio_deixa_entrar_quem_acerta_e_segue_limitando(
    arquivo: Path, relogio: RelogioFalso, monkeypatch: pytest.MonkeyPatch
) -> None:
    tentativas = abrir(arquivo, relogio)
    monkeypatch.setattr(tentativas, "_gravar", disco_cheio)

    for _ in range(12):
        tentativas.registrar_tentativa("maria")
        tentativas.registrar_sucesso("maria")
    errar(tentativas, "maria", 5)

    with pytest.raises(TentativasDemais):
        tentativas.registrar_tentativa("maria")
    assert tentativas.desbloquear("joao") is False


def test_acerto_que_o_disco_nao_aceitou_e_liberado_depois(
    arquivo: Path, relogio: RelogioFalso, monkeypatch: pytest.MonkeyPatch
) -> None:
    tentativas = abrir(arquivo, relogio)
    errar(tentativas, "maria", 5)  # a quinta é a da senha certa
    with monkeypatch.context() as contexto:
        contexto.setattr(tentativas, "_gravar", disco_cheio)
        tentativas.registrar_sucesso("maria")

    errar(tentativas, "maria", 5)


@pytest.mark.parametrize("contadas", [3, 5])
def test_desfazer_tira_so_a_tentativa_que_nao_foi_conferida(
    arquivo: Path, relogio: RelogioFalso, contadas: int
) -> None:
    tentativas = abrir(arquivo, relogio)
    errar(tentativas, "maria", contadas)
    tentativas.desfazer_tentativa("maria")

    errar(tentativas, "maria", 6 - contadas)
    with pytest.raises(TentativasDemais):
        tentativas.registrar_tentativa("maria")


def test_arquivo_apagado_com_o_hub_no_ar_e_recriado(arquivo: Path, relogio: RelogioFalso) -> None:
    tentativas = abrir(arquivo, relogio)
    errar(tentativas, "maria", 2)
    arquivo.unlink()

    errar(tentativas, "maria", 5)

    assert linhas(arquivo, "bloqueios") == 1


@pytest.mark.parametrize(
    "estrago",
    [
        "CREATE TABLE falhas (outra TEXT)",
        "CREATE VIEW falhas AS SELECT 1 AS chave, 1 AS instante",
        "CREATE TABLE falhas (chave TEXT, instante REAL, extra TEXT NOT NULL)",
        "CREATE TABLE bloqueios (chave TEXT, outra REAL)",
    ],
)
def test_esquema_errado_e_posto_de_lado(arquivo: Path, relogio: RelogioFalso, estrago: str) -> None:
    conexao = sqlite3.connect(arquivo)
    conexao.execute(estrago)
    conexao.commit()
    conexao.close()

    tentativas = abrir(arquivo, relogio)
    errar(tentativas, "maria", 5)

    assert arquivo.with_name("tentativas.sqlite3.corrompido").exists()
    assert linhas(arquivo, "bloqueios") == 1


def test_arquivo_que_nao_pode_ser_aberto_nao_impede_o_login(
    arquivo: Path, relogio: RelogioFalso
) -> None:
    arquivo.mkdir()  # no lugar do arquivo há uma pasta
    tentativas = abrir(arquivo, relogio)

    errar(tentativas, "maria", 5)

    with pytest.raises(TentativasDemais):
        tentativas.registrar_tentativa("maria")


def test_instante_gravado_como_texto_nao_derruba_o_login(
    arquivo: Path, relogio: RelogioFalso
) -> None:
    tentativas = abrir(arquivo, relogio)
    errar(tentativas, "maria", 5)
    conexao = sqlite3.connect(arquivo)
    conexao.execute("CREATE TABLE copia (chave TEXT PRIMARY KEY, instante TEXT)")
    conexao.execute("INSERT INTO copia SELECT * FROM bloqueios")
    conexao.execute("DROP TABLE bloqueios")
    conexao.execute("ALTER TABLE copia RENAME TO bloqueios")
    conexao.commit()
    conexao.close()

    with pytest.raises(TentativasDemais):
        tentativas.registrar_tentativa("maria")


def test_um_endereco_que_erra_muitos_nomes_e_bloqueado(
    arquivo: Path, relogio: RelogioFalso
) -> None:
    tentativas = abrir(arquivo, relogio)
    for numero in range(20):
        tentativas.registrar_tentativa(f"nome{numero}", "203.0.113.9")

    with pytest.raises(TentativasDemais):
        tentativas.registrar_tentativa("maria", "203.0.113.9")
    tentativas.registrar_tentativa("maria", "198.51.100.7")


def test_nome_atacado_de_muitos_enderecos_e_bloqueado_ate_desbloquear(
    arquivo: Path, relogio: RelogioFalso
) -> None:
    tentativas = abrir(arquivo, relogio)
    for numero in range(30):
        tentativas.registrar_tentativa("maria", f"10.0.0.{numero // 4}")

    with pytest.raises(TentativasDemais):
        tentativas.registrar_tentativa("maria", "198.51.100.7")

    tentativas.desbloquear("maria")
    tentativas.registrar_tentativa("maria", "10.0.0.0")


def test_acerto_do_dono_nao_zera_a_contagem_de_outro_endereco(
    arquivo: Path, relogio: RelogioFalso
) -> None:
    tentativas = abrir(arquivo, relogio)
    for _ in range(5):
        tentativas.registrar_tentativa("maria", "203.0.113.9")
    tentativas.registrar_tentativa("maria", "198.51.100.7")
    tentativas.registrar_sucesso("maria", "198.51.100.7")

    with pytest.raises(TentativasDemais):
        tentativas.registrar_tentativa("maria", "203.0.113.9")
