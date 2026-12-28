"""Usuários guardados num arquivo JSON, com a senha só como hash (scrypt).

As fotos ficam na pasta fotos/, ao lado: o JSON é lido a cada pedido e precisa ser pequeno.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from hub_rtc.dominio.acesso import Usuario, normalizar_nome, validar_senha
from hub_rtc.dominio.erros import DadosDeAcessoInvalidos
from hub_rtc.dominio.perfil import Perfil, sortear_cor

_N, _R, _P = 2**14, 8, 1  # custo do scrypt (~16 MB de memória por conferência)
_TAMANHO_SAL = 16
_TAMANHO_HASH = 32
# Sem teto, uma rajada de logins soma 16 MB por pedido e estoura a memória do container.
MAXIMO_DE_SCRYPT_SIMULTANEOS = 4
_VAGAS_DO_SCRYPT = threading.BoundedSemaphore(MAXIMO_DE_SCRYPT_SIMULTANEOS)


def _hash(senha: str, sal: bytes) -> bytes:
    with _VAGAS_DO_SCRYPT:
        return hashlib.scrypt(senha.encode(), salt=sal, n=_N, r=_R, p=_P, dklen=_TAMANHO_HASH)


if sys.platform == "win32":
    import msvcrt

    def _travar(descritor: int, travar: bool) -> None:
        os.lseek(descritor, 0, os.SEEK_SET)
        msvcrt.locking(descritor, msvcrt.LK_LOCK if travar else msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _travar(descritor: int, travar: bool) -> None:
        fcntl.flock(descritor, fcntl.LOCK_EX if travar else fcntl.LOCK_UN)


_TRAVA_DO_ARQUIVO = threading.Lock()


def _marca(guardado: str) -> str:
    """Muda quando a senha muda (o hash tem sal novo), sem revelar a senha."""
    return hashlib.sha256(guardado.encode()).hexdigest()[:16]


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

    def marca(self, nome: str) -> str:
        registro = self._ler().get(nome)
        return "" if registro is None else _marca(registro["senha"])

    def conferir(self, nome: str, senha: str) -> str | None:
        """A marca da senha que foi conferida (a do mesmo registro), ou None se não confere."""
        registro = self._ler().get(nome)
        resultado = _confere(senha, registro["senha"] if registro else _FALSO)
        return _marca(registro["senha"]) if registro is not None and resultado else None

    @contextmanager
    def _exclusivo(self) -> Iterator[None]:
        """Só um de cada vez lê e regrava o arquivo, inclusive o comando em outro processo."""
        self._arquivo.parent.mkdir(parents=True, exist_ok=True)
        with _TRAVA_DO_ARQUIVO, self._arquivo.with_suffix(".lock").open("a+b") as trava:
            _travar(trava.fileno(), True)
            try:
                yield
            finally:
                _travar(trava.fileno(), False)

    def listar(self) -> tuple[Usuario, ...]:
        usuarios = self._ler()
        return tuple(Usuario(nome, bool(usuarios[nome].get("admin"))) for nome in sorted(usuarios))

    def criar(self, nome: str, senha: str, admin: bool = False) -> str:
        nome = normalizar_nome(nome)
        validar_senha(senha)
        guardado = _codificar(senha)
        with self._exclusivo():
            usuarios = self._ler()
            if nome in usuarios:
                raise DadosDeAcessoInvalidos(f"O usuário {nome} já existe.")
            usuarios[nome] = {"senha": guardado, "admin": admin}
            self._gravar(usuarios)
        return nome

    def trocar_senha(self, nome: str, senha: str, se_marca: str | None = None) -> str:
        """Grava a senha nova e devolve a marca dela.

        Com se_marca, só grava se a senha ainda for a que foi conferida.
        """
        validar_senha(senha)
        guardado = _codificar(senha)  # fora da trava: é a parte demorada
        with self._exclusivo():
            usuarios = self._existente(nome)
            if se_marca is not None and _marca(usuarios[nome]["senha"]) != se_marca:
                raise DadosDeAcessoInvalidos("A senha foi trocada em outro lugar. Entre de novo.")
            usuarios[nome]["senha"] = guardado
            self._gravar(usuarios)
        return _marca(guardado)

    def definir_admin(self, nome: str, admin: bool) -> None:
        with self._exclusivo():
            usuarios = self._existente(nome)
            usuarios[nome]["admin"] = admin
            self._gravar(usuarios)

    def remover(self, nome: str) -> None:
        with self._exclusivo():
            usuarios = self._existente(nome)
            foto = usuarios.pop(nome).get("foto")
            self._gravar(usuarios)
            self._apagar_arquivo(foto)

    def perfil(self, nome: str) -> Perfil:
        registro = self._ler().get(nome, {})
        return Perfil(registro.get("cor"), registro.get("foto"))

    def _caminho_da_foto(self, versao: str) -> Path:
        # Nome sorteado, e não o do usuário: "con" ou "nul" não viram arquivo no Windows.
        return self._arquivo.parent / "fotos" / versao

    def _apagar_arquivo(self, versao: str | None) -> None:
        if versao:
            self._caminho_da_foto(versao).unlink(missing_ok=True)

    def foto(self, nome: str) -> bytes | None:
        versao = self.perfil(nome).foto_versao
        if versao is None:
            return None
        try:
            return self._caminho_da_foto(versao).read_bytes()
        except FileNotFoundError:
            return None

    def salvar_foto(self, nome: str, dados: bytes) -> None:
        versao = secrets.token_hex(16)
        with self._exclusivo():
            usuarios = self._existente(nome)
            caminho = self._caminho_da_foto(versao)
            caminho.parent.mkdir(exist_ok=True)
            caminho.write_bytes(dados)
            if os.name == "posix":
                caminho.chmod(0o600)
            anterior = usuarios[nome].get("foto")
            usuarios[nome]["foto"] = versao
            self._gravar(usuarios)
            self._apagar_arquivo(anterior)

    def apagar_foto(self, nome: str) -> None:
        with self._exclusivo():
            usuarios = self._existente(nome)
            anterior = usuarios[nome].pop("foto", None)
            self._gravar(usuarios)
            self._apagar_arquivo(anterior)

    def trocar_cor(self, nome: str) -> int:
        with self._exclusivo():
            usuarios = self._existente(nome)
            cor = sortear_cor(usuarios[nome].get("cor"))
            usuarios[nome]["cor"] = cor
            self._gravar(usuarios)
        return cor
