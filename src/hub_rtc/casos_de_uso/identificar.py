from hub_rtc.dominio.erros import NaoAutenticado
from hub_rtc.portas.acesso import EmissorDeSessoes, RepositorioDeUsuarios


class Identificar:
    """Descobre quem é o dono de um token. Usuário removido perde o acesso na hora."""

    def __init__(self, usuarios: RepositorioDeUsuarios, sessoes: EmissorDeSessoes) -> None:
        self._usuarios = usuarios
        self._sessoes = sessoes

    def executar(self, token: str) -> str:
        usuario = self._sessoes.usuario_do_token(token)
        if usuario is None or not self._usuarios.existe(usuario):
            raise NaoAutenticado("Sessão inválida ou expirada. Entre novamente.")
        return usuario
