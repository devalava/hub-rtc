from hub_rtc.dominio.acesso import Sessao
from hub_rtc.dominio.erros import NaoAutenticado
from hub_rtc.portas.acesso import ControleDeTentativas, EmissorDeSessoes, RepositorioDeUsuarios


class Entrar:
    def __init__(
        self,
        usuarios: RepositorioDeUsuarios,
        sessoes: EmissorDeSessoes,
        limite: ControleDeTentativas,
    ) -> None:
        self._usuarios = usuarios
        self._sessoes = sessoes
        self._limite = limite

    def executar(self, nome: str, senha: str, origem: str = "") -> Sessao:
        chave = nome.strip().lower()
        self._limite.registrar_tentativa(chave, origem)
        try:
            marca = self._usuarios.conferir(chave, senha)
        except Exception:
            self._limite.desfazer_tentativa(chave, origem)  # falha nossa não é senha errada
            raise
        if marca is None:
            # A mesma mensagem para usuário inexistente e senha errada.
            raise NaoAutenticado("Usuário ou senha incorretos.")
        self._limite.registrar_sucesso(chave, origem)
        return self._sessoes.emitir(chave, marca)
