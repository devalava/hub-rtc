from hub_rtc.dominio.acesso import Usuario
from hub_rtc.dominio.erros import NaoAutenticado
from hub_rtc.portas.acesso import EmissorDeSessoes, RepositorioDeUsuarios


class Identificar:
    """Descobre quem é o dono de um token.

    Usuário removido ou com a senha trocada perde o acesso na hora.

    O papel (administrador ou não) é lido a cada pedido, não vai dentro do token:
    tirar o poder de alguém vale imediatamente.
    """

    def __init__(self, usuarios: RepositorioDeUsuarios, sessoes: EmissorDeSessoes) -> None:
        self._usuarios = usuarios
        self._sessoes = sessoes

    def executar(self, token: str) -> Usuario:
        nome = self._sessoes.usuario_do_token(token)
        usuario = self._usuarios.obter(nome) if nome is not None else None
        if usuario is None or self._sessoes.marca_do_token(token) != self._usuarios.marca(
            usuario.nome
        ):
            raise NaoAutenticado("Sessão inválida ou expirada. Entre novamente.")
        return usuario
