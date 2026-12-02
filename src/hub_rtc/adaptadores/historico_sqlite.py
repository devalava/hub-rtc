"""Histórico de cálculos em um arquivo SQLite (fica no volume de dados do Hub)."""

import sqlite3
import zlib
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path

from hub_rtc.dominio.historico import (
    CalculoFeito,
    FiltroDoHistorico,
    ItemDoHistorico,
    RegistroCompleto,
    TipoDeCalculo,
)

ESQUEMA = """
CREATE TABLE IF NOT EXISTS calculos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feito_em TEXT NOT NULL,
    usuario TEXT NOT NULL,
    tipo TEXT NOT NULL,
    resumo TEXT NOT NULL,
    versao_do_motor TEXT NOT NULL,
    pedido BLOB NOT NULL,
    resposta BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS calculos_por_usuario ON calculos (usuario, id);
"""
COLUNAS_DO_ITEM = "id, feito_em, usuario, tipo, resumo, versao_do_motor"
TEMPO_DE_ESPERA_DO_BANCO_SEGUNDOS = 10


def _agora() -> datetime:
    return datetime.now(UTC)


def _item(linha: tuple[int, str, str, str, str, str]) -> ItemDoHistorico:
    identificador, feito_em, usuario, tipo, resumo, versao = linha
    return ItemDoHistorico(
        id=identificador,
        feito_em=datetime.fromisoformat(feito_em),
        usuario=usuario,
        tipo=TipoDeCalculo(tipo),
        resumo=resumo,
        versao_do_motor=versao,
    )


class HistoricoEmSqlite:
    """Uma conexão por operação: simples e seguro com as várias threads do servidor."""

    def __init__(self, arquivo: Path, agora: Callable[[], datetime] = _agora) -> None:
        self._arquivo = arquivo
        self._agora = agora
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        with self._conexao() as conexao:
            conexao.executescript(ESQUEMA)

    @contextmanager
    def _conexao(self) -> Iterator[sqlite3.Connection]:
        with (
            closing(
                sqlite3.connect(self._arquivo, timeout=TEMPO_DE_ESPERA_DO_BANCO_SEGUNDOS)
            ) as conexao,
            conexao,
        ):  # confirma (ou desfaz, se der erro)
            yield conexao

    def registrar(self, usuario: str, calculo: CalculoFeito, versao_do_motor: str) -> int:
        with self._conexao() as conexao:
            cursor = conexao.execute(
                "INSERT INTO calculos (feito_em, usuario, tipo, resumo, versao_do_motor,"
                " pedido, resposta) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    self._agora().isoformat(),
                    usuario,
                    calculo.tipo.value,
                    calculo.resumo,
                    versao_do_motor,
                    zlib.compress(calculo.pedido.encode("utf-8")),
                    zlib.compress(calculo.resposta.encode("utf-8")),
                ),
            )
        return int(cursor.lastrowid or 0)

    def listar(self, filtro: FiltroDoHistorico) -> tuple[ItemDoHistorico, ...]:
        condicoes: list[str] = []
        valores: list[str | int] = []
        if filtro.usuario is not None:
            condicoes.append("usuario = ?")
            valores.append(filtro.usuario)
        if filtro.tipo is not None:
            condicoes.append("tipo = ?")
            valores.append(filtro.tipo.value)
        if filtro.antes_do_id is not None:
            condicoes.append("id < ?")
            valores.append(filtro.antes_do_id)
        onde = f"WHERE {' AND '.join(condicoes)}" if condicoes else ""
        with self._conexao() as conexao:
            linhas = conexao.execute(
                f"SELECT {COLUNAS_DO_ITEM} FROM calculos {onde} ORDER BY id DESC LIMIT ?",  # noqa: S608 (só texto fixo; valores vão por parâmetro)
                (*valores, filtro.limite),
            ).fetchall()
        return tuple(_item(linha) for linha in linhas)

    def obter(self, identificador: int) -> RegistroCompleto | None:
        with self._conexao() as conexao:
            linha = conexao.execute(
                f"SELECT {COLUNAS_DO_ITEM}, pedido, resposta FROM calculos WHERE id = ?",  # noqa: S608
                (identificador,),
            ).fetchone()
        if linha is None:
            return None
        return RegistroCompleto(
            item=_item(linha[:6]),
            pedido=zlib.decompress(linha[6]).decode("utf-8"),
            resposta=zlib.decompress(linha[7]).decode("utf-8"),
        )
