from datetime import UTC, datetime, timedelta
from pathlib import Path

from hub_rtc.adaptadores.historico_sqlite import HistoricoEmSqlite
from hub_rtc.dominio.historico import CalculoFeito, FiltroDoHistorico, TipoDeCalculo

VERSAO = "Regime Regular 1.7.2 · base V0073 (2026-11-09)"


def um_calculo(
    tipo: TipoDeCalculo = TipoDeCalculo.REGIME_REGULAR, resumo: str = "1 item(ns)"
) -> CalculoFeito:
    return CalculoFeito(tipo, resumo, '{"pedido": "açaí"}', '{"totais": {"cbs": "0.90"}}')


class Relogio:
    def __init__(self) -> None:
        self.agora = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        self.agora += timedelta(minutes=1)
        return self.agora


def historico(pasta: Path) -> HistoricoEmSqlite:
    return HistoricoEmSqlite(pasta / "dados" / "historico.sqlite3", Relogio())


def test_guarda_e_devolve_o_pedido_e_a_resposta_como_foram(tmp_path: Path) -> None:
    base = historico(tmp_path)

    identificador = base.registrar("maria", um_calculo(), VERSAO)
    registro = base.obter(identificador)

    assert registro is not None
    assert registro.pedido == '{"pedido": "açaí"}'
    assert registro.resposta == '{"totais": {"cbs": "0.90"}}'
    assert (registro.item.usuario, registro.item.tipo) == ("maria", TipoDeCalculo.REGIME_REGULAR)
    assert (registro.item.resumo, registro.item.versao_do_motor) == ("1 item(ns)", VERSAO)
    assert registro.item.feito_em == datetime(2026, 12, 1, 12, 1, tzinfo=UTC)


def test_o_que_foi_gravado_continua_la_numa_nova_conexao(tmp_path: Path) -> None:
    identificador = historico(tmp_path).registrar("maria", um_calculo(), VERSAO)

    assert historico(tmp_path).obter(identificador) is not None


def test_id_que_nao_existe_devolve_nada(tmp_path: Path) -> None:
    assert historico(tmp_path).obter(99) is None


def test_lista_do_mais_novo_para_o_mais_antigo(tmp_path: Path) -> None:
    base = historico(tmp_path)
    for numero in range(3):
        base.registrar("maria", um_calculo(resumo=f"cálculo {numero}"), VERSAO)

    itens = base.listar(FiltroDoHistorico())

    assert [i.resumo for i in itens] == ["cálculo 2", "cálculo 1", "cálculo 0"]


def test_filtra_por_usuario_e_por_tipo(tmp_path: Path) -> None:
    base = historico(tmp_path)
    base.registrar("maria", um_calculo(), VERSAO)
    base.registrar("joao", um_calculo(), VERSAO)
    base.registrar("maria", um_calculo(TipoDeCalculo.LOTE), VERSAO)

    da_maria = base.listar(FiltroDoHistorico(usuario="maria"))
    lotes = base.listar(FiltroDoHistorico(tipo=TipoDeCalculo.LOTE))

    assert [i.usuario for i in da_maria] == ["maria", "maria"]
    assert [(i.usuario, i.tipo) for i in lotes] == [("maria", TipoDeCalculo.LOTE)]


def test_continua_a_lista_depois_do_ultimo_id_visto(tmp_path: Path) -> None:
    base = historico(tmp_path)
    ids = [base.registrar("maria", um_calculo(), VERSAO) for _ in range(5)]

    primeira = base.listar(FiltroDoHistorico(limite=2))
    segunda = base.listar(FiltroDoHistorico(antes_do_id=primeira[-1].id, limite=2))

    assert [i.id for i in primeira] == [ids[4], ids[3]]
    assert [i.id for i in segunda] == [ids[2], ids[1]]


def test_guarda_pedido_grande_sem_estourar(tmp_path: Path) -> None:
    base = historico(tmp_path)
    planilha = "000;000001;10,00\n" * 100_000

    identificador = base.registrar(
        "maria", CalculoFeito(TipoDeCalculo.LOTE, "x", planilha, "{}"), VERSAO
    )

    registro = base.obter(identificador)
    assert registro is not None
    assert registro.pedido == planilha
