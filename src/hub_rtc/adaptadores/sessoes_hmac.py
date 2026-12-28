"""Sessões como tokens assinados (HMAC-SHA256) com validade: o Hub não guarda sessões."""

import base64
import hashlib
import hmac
import json
import os
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from hub_rtc.dominio.acesso import Sessao

TAMANHO_SEGREDO = 32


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
        return usuario if self._agora().timestamp() < expira else None

    def marca_do_token(self, token: str) -> str:
        """A marca da senha que valia quando o token foi emitido (só de um token válido)."""
        if self.usuario_do_token(token) is None:
            return ""
        return str(json.loads(_des_b64(token.partition(".")[0])).get("m", ""))
