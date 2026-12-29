"""Sessões como tokens assinados (HMAC-SHA256) com validade.

O Hub não guarda as sessões abertas, só as encerradas por "Sair", até a data em que venceriam.
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from hub_rtc.dominio.acesso import Sessao

TAMANHO_SEGREDO = 32
registro_de_eventos = logging.getLogger(__name__)


def segredo_do_arquivo(arquivo: Path) -> bytes:
    """Lê o segredo de assinatura; na primeira vez, cria um aleatório e o guarda."""
    try:
        return arquivo.read_bytes()
    except FileNotFoundError:
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        segredo = secrets.token_bytes(TAMANHO_SEGREDO)
        arquivo.write_bytes(segredo)
        if os.name == "posix":
            arquivo.chmod(0o600)
        return segredo


def _b64(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).decode().rstrip("=")


def _des_b64(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def _resumo(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class SessoesHmac:
    def __init__(
        self,
        segredo: bytes,
        validade: timedelta,
        agora: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._segredo = segredo
        self._validade = validade
        self._agora = agora
        self._arquivo: Path | None = None
        self._trava = threading.Lock()
        self._encerradas: dict[str, int] = {}

    def guardar_encerradas_em(self, arquivo: Path) -> None:
        """Sem isto, as sessões encerradas só valem até o Hub reiniciar."""
        self._arquivo = arquivo
        self._encerradas = self._ler_encerradas()

    def _assinar(self, corpo: str) -> str:
        return _b64(hmac.new(self._segredo, corpo.encode(), hashlib.sha256).digest())

    def emitir(self, usuario: str, marca: str = "") -> Sessao:
        expira_em = self._agora() + self._validade
        dados = {"u": usuario, "e": int(expira_em.timestamp()), "m": marca}
        corpo = _b64(json.dumps(dados, separators=(",", ":")).encode())
        return Sessao(usuario, f"{corpo}.{self._assinar(corpo)}", expira_em)

    def usuario_do_token(self, token: str) -> str | None:
        corpo, _, assinatura = token.partition(".")
        if not hmac.compare_digest(self._assinar(corpo).encode(), assinatura.encode()):
            return None
        try:
            dados = json.loads(_des_b64(corpo))
            usuario, expira = str(dados["u"]), int(dados["e"])
        except (ValueError, KeyError, TypeError):
            return None
        if self._agora().timestamp() >= expira or _resumo(token) in self._encerradas:
            return None
        return usuario

    def revogar(self, token: str) -> None:
        """Encerra esta sessão: o token deixa de valer mesmo antes de vencer."""
        if self.usuario_do_token(token) is None:
            return
        expira = int(json.loads(_des_b64(token.partition(".")[0]))["e"])
        with self._trava:
            agora = self._agora().timestamp()
            validas = {r: e for r, e in self._encerradas.items() if e > agora}
            self._encerradas = {**validas, _resumo(token): expira}
            self._gravar_encerradas()

    def _ler_encerradas(self) -> dict[str, int]:
        if self._arquivo is None:
            return {}
        try:
            return {str(r): int(e) for r, e in json.loads(self._arquivo.read_text()).items()}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError, TypeError, AttributeError) as erro:
            registro_de_eventos.warning("Não li as sessões encerradas (%s).", erro)
            return {}

    def _gravar_encerradas(self) -> None:
        if self._arquivo is None:
            return
        try:
            provisorio = self._arquivo.with_name(self._arquivo.name + ".novo")
            provisorio.write_text(json.dumps(self._encerradas))
            provisorio.replace(self._arquivo)
        except OSError as erro:
            # Continua valendo na memória até o Hub reiniciar.
            registro_de_eventos.warning("Não gravei as sessões encerradas (%s).", erro)

    def marca_do_token(self, token: str) -> str:
        """A marca da senha que valia quando o token foi emitido (só de um token válido)."""
        if self.usuario_do_token(token) is None:
            return ""
        return str(json.loads(_des_b64(token.partition(".")[0])).get("m", ""))
