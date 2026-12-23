from typing import Protocol

from hub_rtc.dominio.acesso import Sessao, Usuario


class RepositorioDeUsuarios(Protocol):
    """Quem guarda os usuários, confere as senhas e sabe quem é administrador."""

    def obter(self, nome: str) -> Usuario | None: ...

    def senha_confere(self, nome: str, senha: str) -> bool: ...

    def listar(self) -> tuple[Usuario, ...]: ...

    def criar(self, nome: str, senha: str, admin: bool = False) -> str: ...

    def trocar_senha(self, nome: str, senha: str) -> None: ...

    def definir_admin(self, nome: str, admin: bool) -> None: ...

    def remover(self, nome: str) -> None: ...


class EmissorDeSessoes(Protocol):
    """Quem cria e confere as sessões (tokens) dos usuários que entraram."""

    def emitir(self, usuario: str) -> Sessao: ...

    def usuario_do_token(self, token: str) -> str | None: ...


class ControleDeTentativas(Protocol):
    """Quem conta as senhas erradas e bloqueia o nome por um tempo.

    O bloqueio vale para qualquer nome digitado, existente ou não, para não revelar quem existe.
    """

    def registrar_tentativa(self, nome: str) -> None: ...

    def desfazer_tentativa(self, nome: str) -> None: ...

    def registrar_sucesso(self, nome: str) -> None: ...

    def desbloquear(self, nome: str) -> bool: ...
