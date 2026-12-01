from typing import Protocol

from hub_rtc.dominio.acesso import Sessao


class RepositorioDeUsuarios(Protocol):
    """Quem guarda os usuários e confere as senhas."""

    def existe(self, nome: str) -> bool: ...

    def senha_confere(self, nome: str, senha: str) -> bool: ...


class EmissorDeSessoes(Protocol):
    """Quem cria e confere as sessões (tokens) dos usuários que entraram."""

    def emitir(self, usuario: str) -> Sessao: ...

    def usuario_do_token(self, token: str) -> str | None: ...
