import logging
from datetime import UTC, datetime

import pytest

from hub_rtc.casos_de_uso.historico import ConsultarHistorico, RegistrarNoHistorico
from hub_rtc.dominio.acesso import Usuario
from hub_rtc.dominio.erros import RegistroNaoEncontrado
from hub_rtc.dominio.historico import (
    CalculoFeito,
    FiltroDoHistorico,
    ItemDoHistorico,
    RegistroCompleto,
    TipoDeCalculo,
)

MARIA = Usuario("maria", admin=False)
ADMIN = Usuario("admin", admin=True)
CALCULO = CalculoFeito(TipoDeCalculo.SIMPLES_NACIONAL, "resumo", "{}", "{}")


def item(identificador: int, usuario: str) -> ItemDoHistorico:
    agora = datetime(2026, 12, 1, tzinfo=UTC)
    return ItemDoHistorico(identificador, agora, usuario, TipoDeCalculo.LOTE, "r", "v")


class HistoricoFalso:
    def __init__(self, itens: list[ItemDoHistorico] | None = None, falha: bool = False) -> None:
        self.itens = itens or []
        self.falha = falha
        self.gravados: list[tuple[str, CalculoFeito, str]] = []
        self.filtros: list[FiltroDoHistorico] = []

    def registrar(self, usuario: str, calculo: CalculoFeito, versao_do_motor: str) -> int:
        if self.falha:
            raise OSError("disco cheio")
        self.gravados.append((usuario, calculo, versao_do_motor))
        return len(self.gravados)

    def listar(self, filtro: FiltroDoHistorico) -> tuple[ItemDoHistorico, ...]:
        self.filtros.append(filtro)
        escolhidos = [i for i in self.itens if filtro.usuario in (None, i.usuario)]
        return tuple(escolhidos[: filtro.limite])

    def obter(self, identificador: int) -> RegistroCompleto | None:
        achado = next((i for i in self.itens if i.id == identificador), None)
        return RegistroCompleto(achado, "{}", "{}") if achado else None


class VersaoFalsa:
    def __init__(self, texto: str) -> None:
        self.texto = texto

    def versao(self) -> str:
        return self.texto


def test_registra_com_a_versao_do_motor_do_tipo_do_calculo() -> None:
    historico = HistoricoFalso()
    versoes = {
        TipoDeCalculo.SIMPLES_NACIONAL: VersaoFalsa("Simples 1.0.2"),
        TipoDeCalculo.REGIME_REGULAR: VersaoFalsa("Regime 1.7.2"),
    }

    RegistrarNoHistorico(historico, versoes).executar("maria", CALCULO)

    assert historico.gravados == [("maria", CALCULO, "Simples 1.0.2")]


def test_falha_ao_gravar_nao_derruba_o_calculo(caplog: pytest.LogCaptureFixture) -> None:
    historico = HistoricoFalso(falha=True)
    registrar = RegistrarNoHistorico(historico, {TipoDeCalculo.SIMPLES_NACIONAL: VersaoFalsa("v")})

    with caplog.at_level(logging.ERROR):
        registrar.executar("maria", CALCULO)

    assert "Não consegui gravar o cálculo no histórico" in caplog.text


def test_quem_nao_e_admin_so_ve_o_proprio_historico() -> None:
    historico = HistoricoFalso([item(1, "maria"), item(2, "joao")])

    pagina = ConsultarHistorico(historico).listar(MARIA, FiltroDoHistorico(usuario="joao"))

    assert [i.usuario for i in pagina.itens] == ["maria"]
    assert historico.filtros[0].usuario == "maria"


def test_admin_ve_de_todos_e_pode_filtrar_por_pessoa() -> None:
    historico = HistoricoFalso([item(1, "maria"), item(2, "joao")])
    consultar = ConsultarHistorico(historico)

    todos = consultar.listar(ADMIN, FiltroDoHistorico())
    so_joao = consultar.listar(ADMIN, FiltroDoHistorico(usuario="joao"))

    assert [i.usuario for i in todos.itens] == ["maria", "joao"]
    assert [i.usuario for i in so_joao.itens] == ["joao"]


def test_diz_qual_o_proximo_quando_ha_mais_itens() -> None:
    historico = HistoricoFalso([item(5, "maria"), item(4, "maria"), item(3, "maria")])
    consultar = ConsultarHistorico(historico)

    com_mais = consultar.listar(MARIA, FiltroDoHistorico(limite=2))
    acabou = consultar.listar(MARIA, FiltroDoHistorico(limite=3))

    assert ([i.id for i in com_mais.itens], com_mais.proximo) == ([5, 4], 4)
    assert ([i.id for i in acabou.itens], acabou.proximo) == ([5, 4, 3], None)


def test_obter_o_proprio_registro() -> None:
    historico = HistoricoFalso([item(1, "maria")])

    assert ConsultarHistorico(historico).obter(MARIA, 1).item.id == 1


def test_registro_de_outra_pessoa_responde_como_inexistente() -> None:
    historico = HistoricoFalso([item(1, "joao")])

    with pytest.raises(RegistroNaoEncontrado):
        ConsultarHistorico(historico).obter(MARIA, 1)


def test_admin_obtem_registro_de_qualquer_pessoa() -> None:
    historico = HistoricoFalso([item(1, "joao")])

    assert ConsultarHistorico(historico).obter(ADMIN, 1).item.usuario == "joao"


def test_registro_que_nao_existe() -> None:
    with pytest.raises(RegistroNaoEncontrado):
        ConsultarHistorico(HistoricoFalso()).obter(ADMIN, 7)
