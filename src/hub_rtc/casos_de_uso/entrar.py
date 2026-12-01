from hub_rtc.dominio.acesso import LimiteDeTentativas, Sessao
from hub_rtc.dominio.erros import NaoAutenticado
from hub_rtc.portas.acesso import EmissorDeSessoes, RepositorioDeUsuarios


class Entrar:
    def __init__(
        self,
        usuarios: RepositorioDeUsuarios,
        sessoes: EmissorDeSessoes,
        limite: LimiteDeTentativas,
    ) -> None:
        self._usuarios = usuarios
        self._sessoes = sessoes
        self._limite = limite

    def executar(self, nome: str, senha: str) -> Sessao:
        chave = nome.strip().lower()
        self._limite.verificar(chave)
        if not self._usuarios.senha_confere(chave, senha):
            self._limite.registrar_falha(chave)
            # A mesma mensagem para usuário inexistente e senha errada.
            raise NaoAutenticado("Usuário ou senha incorretos.")
        self._limite.registrar_sucesso(chave)
        return self._sessoes.emitir(chave)
