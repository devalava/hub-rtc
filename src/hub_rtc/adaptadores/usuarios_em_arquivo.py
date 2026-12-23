"""Usuários guardados num arquivo JSON, com a senha só como hash (scrypt)."""

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
from pathlib import Path
from typing import Any

from hub_rtc.dominio.acesso import Usuario, normalizar_nome, validar_senha
from hub_rtc.dominio.erros import DadosDeAcessoInvalidos

_N, _R, _P = 2**14, 8, 1  # custo do scrypt (~16 MB de memória por conferência)
_TAMANHO_SAL = 16
_TAMANHO_HASH = 32
# Sem teto, uma rajada de logins soma 16 MB por pedido e estoura a memória do container.
MAXIMO_DE_SCRYPT_SIMULTANEOS = 4
_VAGAS_DO_SCRYPT = threading.BoundedSemaphore(MAXIMO_DE_SCRYPT_SIMULTANEOS)


def _hash(senha: str, sal: bytes) -> bytes:
    with _VAGAS_DO_SCRYPT:
        return hashlib.scrypt(senha.encode(), salt=sal, n=_N, r=_R, p=_P, dklen=_TAMANHO_HASH)


def _codificar(senha: str) -> str:
    sal = secrets.token_bytes(_TAMANHO_SAL)
    texto = (base64.b64encode(parte).decode() for parte in (sal, _hash(senha, sal)))
    return "scrypt$" + "$".join(texto)


def _confere(senha: str, guardado: str) -> bool:
    try:
        _, sal, esperado = guardado.split("$")
        return hmac.compare_digest(_hash(senha, base64.b64decode(sal)), base64.b64decode(esperado))
    except ValueError:
        return False


# Conferido quando o usuário não existe, para o tempo de resposta não revelar quem existe.
_FALSO = _codificar(secrets.token_urlsafe(16))


class UsuariosEmArquivo:
    """Lê o arquivo a cada chamada: um usuário criado pelo comando vale sem reiniciar o Hub."""

    def __init__(self, arquivo: Path) -> None:
        self._arquivo = arquivo

    def _ler(self) -> dict[str, dict[str, Any]]:
        try:
            dados = json.loads(self._arquivo.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        usuarios: dict[str, dict[str, Any]] = dados["usuarios"]
        return usuarios

    def _gravar(self, usuarios: dict[str, dict[str, Any]]) -> None:
        self._arquivo.parent.mkdir(parents=True, exist_ok=True)
        temporario = self._arquivo.with_suffix(".tmp")
        temporario.write_text(json.dumps({"usuarios": usuarios}, indent=2), encoding="utf-8")
        if os.name == "posix":
            temporario.chmod(0o600)
        temporario.replace(self._arquivo)

    def _existente(self, nome: str) -> dict[str, dict[str, Any]]:
        usuarios = self._ler()
        if nome not in usuarios:
            raise DadosDeAcessoInvalidos(f"O usuário {nome} não existe.")
        return usuarios

    def obter(self, nome: str) -> Usuario | None:
        registro = self._ler().get(nome)
        return None if registro is None else Usuario(nome, bool(registro.get("admin", False)))

    def senha_confere(self, nome: str, senha: str) -> bool:
        registro = self._ler().get(nome)
        resultado = _confere(senha, registro["senha"] if registro else _FALSO)
        return registro is not None and resultado

    def listar(self) -> tuple[Usuario, ...]:
        usuarios = self._ler()
        return tuple(Usuario(nome, bool(usuarios[nome].get("admin"))) for nome in sorted(usuarios))

    def criar(self, nome: str, senha: str, admin: bool = False) -> str:
        nome = normalizar_nome(nome)
        validar_senha(senha)
        usuarios = self._ler()
        if nome in usuarios:
            raise DadosDeAcessoInvalidos(f"O usuário {nome} já existe.")
        usuarios[nome] = {"senha": _codificar(senha), "admin": admin}
        self._gravar(usuarios)
        return nome

    def trocar_senha(self, nome: str, senha: str) -> None:
        validar_senha(senha)
        usuarios = self._existente(nome)
        usuarios[nome]["senha"] = _codificar(senha)
        self._gravar(usuarios)

    def definir_admin(self, nome: str, admin: bool) -> None:
        usuarios = self._existente(nome)
        usuarios[nome]["admin"] = admin
        self._gravar(usuarios)

    def remover(self, nome: str) -> None:
        usuarios = self._existente(nome)
        del usuarios[nome]
        self._gravar(usuarios)
