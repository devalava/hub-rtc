from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hub_rtc.adaptadores.historico_sqlite import HistoricoEmSqlite
from hub_rtc.adaptadores.usuarios_em_arquivo import UsuariosEmArquivo
from hub_rtc.casos_de_uso.historico import RegistrarNoHistorico
from hub_rtc.composicao import _com_acesso
from hub_rtc.dominio.acesso import Usuario
from hub_rtc.dominio.erros import MotorRejeitouOperacao, RegistroNaoEncontrado
from hub_rtc.dominio.historico import (
    CalculoFeito,
    FiltroDoHistorico,
    ItemDoHistorico,
    PaginaDoHistorico,
    RegistroCompleto,
    TipoDeCalculo,
)
from hub_rtc.entrada.api import criar_app, criar_roteador_regime_regular
from hub_rtc.entrada.api_historico import criar_roteador_historico
from tests.unidade.entrada.test_api import PEDIDO, CasoDeUsoFalso, ConsultaFalsa

ITEM = ItemDoHistorico(
    7, datetime(2026, 12, 1, 15, 30, tzinfo=UTC), "maria", TipoDeCalculo.LOTE, "r", "v"
)


class ConsultaDeHistoricoFalsa:
    def __init__(self) -> None:
        self.recebido: tuple[Usuario, FiltroDoHistorico] | None = None

    def listar(self, quem: Usuario, filtro: FiltroDoHistorico) -> PaginaDoHistorico:
        self.recebido = (quem, filtro)
        return PaginaDoHistorico((ITEM,), proximo=7)

    def obter(self, quem: Usuario, identificador: int) -> RegistroCompleto:
        if identificador != ITEM.id:
            raise RegistroNaoEncontrado("Cálculo não encontrado no histórico.")
        return RegistroCompleto(ITEM, '{"csv": "a;b"}', '{"totais": {"cbs": "1.00"}}')


def exigir_login() -> Usuario:
    return Usuario("maria", admin=False)


def cliente(consulta: ConsultaDeHistoricoFalsa) -> TestClient:
    return TestClient(criar_app([criar_roteador_historico(consulta, exigir_login)]))


def test_lista_os_itens_e_diz_de_onde_continuar() -> None:
    corpo = cliente(ConsultaDeHistoricoFalsa()).get("/api/historico").json()

    assert corpo["proximo"] == 7
    assert corpo["itens"] == [
        {
            "id": 7,
            "feito_em": "2026-12-01T15:30:00Z",
            "usuario": "maria",
            "tipo": "lote",
            "resumo": "r",
            "versao_do_motor": "v",
        }
    ]


def test_repassa_quem_pede_e_os_filtros() -> None:
    consulta = ConsultaDeHistoricoFalsa()

    cliente(consulta).get(
        "/api/historico", params={"tipo": "lote", "usuario": "joao", "antes_do_id": 9, "limite": 10}
    )

    assert consulta.recebido == (
        Usuario("maria", admin=False),
        FiltroDoHistorico("joao", TipoDeCalculo.LOTE, 9, 10),
    )


@pytest.mark.parametrize("limite", [0, 101])
def test_limite_fora_de_1_a_100_e_recusado(limite: int) -> None:
    resposta = cliente(ConsultaDeHistoricoFalsa()).get("/api/historico", params={"limite": limite})

    assert resposta.status_code == 422


def test_detalhe_devolve_pedido_e_resposta_ja_como_json() -> None:
    corpo = cliente(ConsultaDeHistoricoFalsa()).get("/api/historico/7").json()

    assert corpo["pedido"] == {"csv": "a;b"}
    assert corpo["resposta"] == {"totais": {"cbs": "1.00"}}
    assert corpo["usuario"] == "maria"


def test_registro_inexistente_e_404() -> None:
    resposta = cliente(ConsultaDeHistoricoFalsa()).get("/api/historico/99")

    assert resposta.status_code == 404
    assert resposta.json() == {"erro": "Cálculo não encontrado no histórico."}


# --- de ponta a ponta: login real, histórico real em SQLite, cálculo com motor falso ---


@pytest.fixture
def aplicacao(tmp_path: Path) -> tuple[TestClient, HistoricoEmSqlite]:
    usuarios = UsuariosEmArquivo(tmp_path / "usuarios.json")
    usuarios.criar("maria", "senha-da-maria")
    usuarios.criar("joao", "senha-do-joao")
    historico = HistoricoEmSqlite(tmp_path / "historico.sqlite3")

    class Versao:
        def versao(self) -> str:
            return "Regime Regular 1.7.2"

    registrar = RegistrarNoHistorico(historico, {TipoDeCalculo.REGIME_REGULAR: Versao()})
    calculo = criar_roteador_regime_regular(CasoDeUsoFalso(), ConsultaFalsa(), registrar)
    ambiente = {"HUB_RTC_DIRETORIO_DADOS": str(tmp_path)}
    return TestClient(criar_app(_com_acesso([calculo], ambiente, historico))), historico


def entrar(http: TestClient, usuario: str, senha: str) -> dict[str, str]:
    resposta = http.post("/api/entrar", json={"usuario": usuario, "senha": senha})
    return {"Authorization": f"Bearer {resposta.json()['token']}"}


def test_cada_calculo_entra_no_historico_de_quem_o_fez(
    aplicacao: tuple[TestClient, HistoricoEmSqlite],
) -> None:
    http, _ = aplicacao
    maria = entrar(http, "maria", "senha-da-maria")
    joao = entrar(http, "joao", "senha-do-joao")

    http.post("/api/calculos/regime-regular", json=PEDIDO, headers=maria)
    http.post("/api/calculos/regime-regular", json=PEDIDO, headers=joao)

    da_maria = http.get("/api/historico", headers=maria).json()["itens"]
    assert [i["usuario"] for i in da_maria] == ["maria"]
    assert da_maria[0]["versao_do_motor"] == "Regime Regular 1.7.2"
    assert da_maria[0]["resumo"] == "1 item(ns) · base R$ 100,00 · CBS R$ 8,80 · IBS R$ 0,10"


def test_o_registro_guarda_exatamente_o_que_foi_pedido_e_respondido(
    aplicacao: tuple[TestClient, HistoricoEmSqlite],
) -> None:
    http, _ = aplicacao
    maria = entrar(http, "maria", "senha-da-maria")
    resposta = http.post("/api/calculos/regime-regular", json=PEDIDO, headers=maria).json()

    identificador = http.get("/api/historico", headers=maria).json()["itens"][0]["id"]
    detalhe = http.get(f"/api/historico/{identificador}", headers=maria).json()

    assert detalhe["resposta"] == resposta
    assert detalhe["pedido"]["uf"] == "SP"
    assert Decimal(detalhe["pedido"]["itens"][0]["base_calculo"]) == Decimal("100.00")


def test_ninguem_ve_o_calculo_do_outro(aplicacao: tuple[TestClient, HistoricoEmSqlite]) -> None:
    http, _ = aplicacao
    maria = entrar(http, "maria", "senha-da-maria")
    joao = entrar(http, "joao", "senha-do-joao")
    http.post("/api/calculos/regime-regular", json=PEDIDO, headers=maria)
    identificador = http.get("/api/historico", headers=maria).json()["itens"][0]["id"]

    assert http.get(f"/api/historico/{identificador}", headers=joao).status_code == 404
    assert http.get("/api/historico", headers=joao).json()["itens"] == []


def test_historico_exige_login(aplicacao: tuple[TestClient, HistoricoEmSqlite]) -> None:
    http, _ = aplicacao

    assert http.get("/api/historico").status_code == 401
    assert http.get("/api/historico/1").status_code == 401


def test_calculo_recusado_pelo_motor_nao_entra_no_historico(tmp_path: Path) -> None:
    historico = HistoricoEmSqlite(tmp_path / "h.sqlite3")
    registrar = RegistrarNoHistorico(historico, {})
    caso = CasoDeUsoFalso(MotorRejeitouOperacao("recusado"))
    app = criar_app([criar_roteador_regime_regular(caso, ConsultaFalsa(), registrar)])

    resposta = TestClient(app).post("/api/calculos/regime-regular", json=PEDIDO)

    assert resposta.status_code == 422
    assert historico.listar(FiltroDoHistorico()) == ()


def test_falha_do_historico_nao_impede_o_calculo(tmp_path: Path) -> None:
    class HistoricoQuebrado:
        def registrar(self, usuario: str, calculo: CalculoFeito, versao_do_motor: str) -> int:
            raise OSError("disco cheio")

    class Versao:
        def versao(self) -> str:
            return "v"

    registrar = RegistrarNoHistorico(HistoricoQuebrado(), {TipoDeCalculo.REGIME_REGULAR: Versao()})  # type: ignore[arg-type]
    app = criar_app([criar_roteador_regime_regular(CasoDeUsoFalso(), ConsultaFalsa(), registrar)])

    resposta = TestClient(app).post("/api/calculos/regime-regular", json=PEDIDO)

    assert resposta.status_code == 200
