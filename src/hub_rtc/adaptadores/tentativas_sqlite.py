"""Falhas de login e bloqueios em um SQLite próprio, para sobreviverem ao reinício do Hub.

Problema no disco nunca derruba o login nem solta a contagem: se o arquivo não puder ser
usado, a mesma regra passa a valer em um banco na memória, com aviso no log.
"""

import hashlib
import hmac
import logging
import sqlite3
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from hub_rtc.dominio.acesso import (
    BLOQUEIO_SEGUNDOS,
    JANELA_DAS_FALHAS_SEGUNDOS,
    MAXIMO_DE_FALHAS,
    MAXIMO_DE_FALHAS_POR_NOME,
    MAXIMO_DE_FALHAS_POR_ORIGEM,
)
from hub_rtc.dominio.erros import TentativasDemais

# Teto de linhas por tabela: quem inventa nomes sem parar não enche o disco.
MAXIMO_DE_REGISTROS = 10_000
TEMPO_DE_ESPERA_DO_BANCO_SEGUNDOS = 2
# Falhas do ambiente: o arquivo pode estar bom, então não é posto de lado.
_PASSAGEIROS = frozenset(
    {
        sqlite3.SQLITE_PERM,
        sqlite3.SQLITE_BUSY,
        sqlite3.SQLITE_LOCKED,
        sqlite3.SQLITE_NOMEM,
        sqlite3.SQLITE_READONLY,
        sqlite3.SQLITE_IOERR,
        sqlite3.SQLITE_FULL,
        sqlite3.SQLITE_CANTOPEN,
        sqlite3.SQLITE_PROTOCOL,
    }
)
ESQUEMA = (
    "CREATE TABLE IF NOT EXISTS falhas (chave TEXT NOT NULL, instante REAL NOT NULL)",
    "CREATE INDEX IF NOT EXISTS falhas_por_chave ON falhas (chave)",
    "CREATE TABLE IF NOT EXISTS bloqueios (chave TEXT PRIMARY KEY, instante REAL NOT NULL)",
)
Operacao = Callable[[sqlite3.Connection], None]
# Cada limite é a chave contada e quantas falhas ela aguenta.
Limites = tuple[tuple[str, int], ...]

registro_de_eventos = logging.getLogger(__name__)


def _passageiro(erro: sqlite3.DatabaseError) -> bool:
    codigo = getattr(erro, "sqlite_errorcode", sqlite3.SQLITE_ERROR)
    return codigo & 0xFF in _PASSAGEIROS


@contextmanager
def _transacao(conexao: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    # Trava a escrita já no começo: duas tentativas simultâneas não leem a mesma contagem.
    conexao.execute("BEGIN IMMEDIATE")
    try:
        # O esquema é conferido sempre: o arquivo pode ter sido apagado com o Hub no ar.
        for comando in ESQUEMA:
            conexao.execute(comando)
        yield conexao
        conexao.execute("COMMIT")
    finally:
        if conexao.in_transaction:
            conexao.execute("ROLLBACK")


def _apagar_vencidos(conexao: sqlite3.Connection, agora: float) -> None:
    conexao.execute(
        "DELETE FROM falhas WHERE abs(? - instante) >= ? OR chave IN"
        " (SELECT chave FROM bloqueios WHERE abs(? - instante) >= ?)",
        (agora, JANELA_DAS_FALHAS_SEGUNDOS, agora, BLOQUEIO_SEGUNDOS),
    )
    conexao.execute(
        "DELETE FROM bloqueios WHERE abs(? - instante) >= ?", (agora, BLOQUEIO_SEGUNDOS)
    )


def _recusar_bloqueado(conexao: sqlite3.Connection, chave: str, agora: float) -> None:
    _apagar_vencidos(conexao, agora)
    linha = conexao.execute(
        "SELECT CAST(instante AS REAL) FROM bloqueios WHERE chave = ?", (chave,)
    ).fetchone()
    if linha is None:
        return
    restante = min(BLOQUEIO_SEGUNDOS, linha[0] + BLOQUEIO_SEGUNDOS - agora)
    minutos = max(1, round(restante / 60))
    raise TentativasDemais(f"Muitas tentativas erradas. Tente de novo em cerca de {minutos} min.")


def _total_de_falhas(conexao: sqlite3.Connection, chave: str) -> int:
    consulta = "SELECT COUNT(*) FROM falhas WHERE chave = ?"
    return int(conexao.execute(consulta, (chave,)).fetchone()[0])


def _respeitar_teto(conexao: sqlite3.Connection) -> None:
    """Passando do teto, saem os registros gravados há mais tempo."""
    # Cada tentativa grava uma falha em até três contagens.
    for tabela, teto in (("falhas", 3 * MAXIMO_DE_REGISTROS), ("bloqueios", MAXIMO_DE_REGISTROS)):
        conexao.execute(
            f"DELETE FROM {tabela} WHERE rowid IN"  # noqa: S608 (nomes fixos no código)
            f" (SELECT rowid FROM {tabela} ORDER BY rowid DESC LIMIT -1 OFFSET ?)",
            (teto,),
        )


def _contar(conexao: sqlite3.Connection, limites: Limites, agora: float) -> None:
    # Primeiro confere todos: tentativa recusada não conta em nenhuma contagem.
    for chave, _ in limites:
        _recusar_bloqueado(conexao, chave, agora)
    for chave, maximo in limites:
        conexao.execute("INSERT INTO falhas (chave, instante) VALUES (?, ?)", (chave, agora))
        if _total_de_falhas(conexao, chave) >= maximo:
            conexao.execute(
                "INSERT OR REPLACE INTO bloqueios (chave, instante) VALUES (?, ?)", (chave, agora)
            )
    _respeitar_teto(conexao)


def _descontar(conexao: sqlite3.Connection, limites: Limites) -> None:
    for chave, maximo in limites:
        conexao.execute(
            "DELETE FROM falhas WHERE rowid = (SELECT max(rowid) FROM falhas WHERE chave = ?)",
            (chave,),
        )
        if _total_de_falhas(conexao, chave) < maximo:
            conexao.execute("DELETE FROM bloqueios WHERE chave = ?", (chave,))


def _apagar(conexao: sqlite3.Connection, chave: str) -> None:
    """Apaga a chave e as que começam por ela (as contagens do nome em cada endereço)."""
    for tabela in ("falhas", "bloqueios"):
        conexao.execute(
            f"DELETE FROM {tabela} WHERE chave = ? OR chave LIKE ?",  # noqa: S608 (nomes fixos)
            (chave, f"{chave}:%"),
        )


class TentativasEmSqlite:
    """Usa o relógio de parede, o único que continua valendo depois de reiniciar.

    Um registro vale enquanto a distância até agora, para qualquer lado, for menor que o prazo:
    assim um relógio adiantado e depois corrigido não deixa ninguém bloqueado por anos.
    """

    def __init__(
        self, arquivo: Path, segredo: bytes, relogio: Callable[[], float] = time.time
    ) -> None:
        self._arquivo = arquivo
        self._segredo = segredo
        self._relogio = relogio
        self._memoria = sqlite3.connect(":memory:", isolation_level=None, check_same_thread=False)
        self._trava_da_memoria = threading.Lock()
        self._trava_da_recuperacao = threading.Lock()
        # Liberações que o disco ainda não aceitou: aplicadas assim que ele voltar.
        self._a_liberar: set[str] = set()

    def registrar_tentativa(self, nome: str, origem: str = "") -> None:
        """Recusa quem está bloqueado; senão conta a tentativa como falha antes de ver a senha.

        Contar antes (e apagar no acerto) impede que pedidos simultâneos passem do limite.
        """
        limites, agora = self._limites(nome, origem), self._relogio()

        # O que foi contado na memória continua valendo depois que o disco volta.
        def recusar(conexao: sqlite3.Connection) -> None:
            for chave, _ in limites:
                _recusar_bloqueado(conexao, chave, agora)

        self._na_memoria(recusar)
        if not self._no_disco(lambda conexao: _contar(conexao, limites, agora)):
            self._na_memoria(lambda conexao: _contar(conexao, limites, agora))

    def desfazer_tentativa(self, nome: str, origem: str = "") -> None:
        """A senha não chegou a ser conferida (falha interna): a tentativa não conta."""
        self._descontar_onde_contou(self._limites(nome, origem))

    def registrar_sucesso(self, nome: str, origem: str = "") -> None:
        """Zera o nome neste endereço; das outras contagens sai só esta tentativa.

        Assim o acerto de uma pessoa não devolve tentativas a quem a ataca de outro lugar.
        """
        do_endereco, *gerais = self._limites(nome, origem)
        self._liberar(do_endereco[0])
        self._descontar_onde_contou(tuple(gerais))

    def desbloquear(self, nome: str) -> bool:
        """Zera a contagem do nome em todos os endereços. False se o disco não aceitou agora."""
        return self._liberar(self._codigo(f"bloqueio:{nome}"))

    def _liberar(self, chave: str) -> bool:
        self._na_memoria(lambda conexao: _apagar(conexao, chave))
        self._a_liberar.add(chave)
        return self._no_disco(lambda conexao: None)

    def _descontar_onde_contou(self, limites: Limites) -> None:
        na_memoria: list[int] = []
        self._na_memoria(
            lambda conexao: na_memoria.append(_total_de_falhas(conexao, limites[0][0]))
        )
        if na_memoria[0]:
            self._na_memoria(lambda conexao: _descontar(conexao, limites))
        else:
            self._no_disco(lambda conexao: _descontar(conexao, limites))

    def _limites(self, nome: str, origem: str) -> Limites:
        """O primeiro limite é sempre o do nome naquele endereço."""
        do_nome, da_origem = self._codigo(f"bloqueio:{nome}"), self._codigo(f"origem:{origem}")
        limites = (
            (f"{do_nome}:{da_origem}", MAXIMO_DE_FALHAS),
            (do_nome, MAXIMO_DE_FALHAS_POR_NOME),
        )
        # Sem endereço (sem proxy, ou na troca da própria senha) não há o que somar por endereço.
        return (*limites, (da_origem, MAXIMO_DE_FALHAS_POR_ORIGEM)) if origem else limites

    def _codigo(self, texto: str) -> str:
        # O que se digita no campo de usuário pode ser uma senha: só o HMAC vai para o disco.
        return hmac.new(self._segredo, texto.encode(), hashlib.sha256).hexdigest()

    def _na_memoria(self, operacao: Operacao) -> None:
        with self._trava_da_memoria, _transacao(self._memoria) as conexao:
            operacao(conexao)

    def _no_disco(self, operacao: Operacao) -> bool:
        """Faz a operação no arquivo. Devolve False se ele não puder ser usado."""
        try:
            try:
                self._gravar(operacao)
            except sqlite3.DatabaseError as erro:
                if _passageiro(erro):
                    raise
                self._recuperar(operacao)
        except (sqlite3.Error, OSError) as erro:
            registro_de_eventos.warning(
                "Tentativas de login só na memória: o arquivo não pôde ser usado (%s).", erro
            )
            return False
        return True

    def _gravar(self, operacao: Operacao) -> None:
        self._arquivo.parent.mkdir(parents=True, exist_ok=True)
        with closing(
            sqlite3.connect(
                self._arquivo, timeout=TEMPO_DE_ESPERA_DO_BANCO_SEGUNDOS, isolation_level=None
            )
        ) as conexao:
            self._liberar_pendentes(conexao)
            with _transacao(conexao):
                operacao(conexao)

    def _liberar_pendentes(self, conexao: sqlite3.Connection) -> None:
        pendentes = tuple(self._a_liberar)
        if not pendentes:
            return
        with _transacao(conexao):
            for chave in pendentes:
                _apagar(conexao, chave)
        self._a_liberar.difference_update(pendentes)

    def _recuperar(self, operacao: Operacao) -> None:
        """Arquivo estragado ou com outro esquema: guarda o antigo e começa um novo."""
        with self._trava_da_recuperacao:
            try:
                self._gravar(operacao)  # outro pedido pode já ter resolvido
                return
            except sqlite3.DatabaseError as erro:
                if _passageiro(erro):
                    raise
            for sufixo in ("", "-journal"):
                origem = self._arquivo.with_name(self._arquivo.name + sufixo)
                if origem.exists():
                    origem.replace(origem.with_name(origem.name + ".corrompido"))
            registro_de_eventos.warning(
                "Arquivo de tentativas de login estragado: guardado com o final .corrompido; "
                "a contagem recomeçou do zero."
            )
        self._gravar(operacao)
