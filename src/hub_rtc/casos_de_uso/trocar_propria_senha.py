from hub_rtc.dominio.acesso import Sessao
from hub_rtc.dominio.erros import DadosDeAcessoInvalidos
from hub_rtc.portas.acesso import ControleDeTentativas, EmissorDeSessoes, RepositorioDeUsuarios


class TrocarPropriaSenha:
    """Quem está logado troca a própria senha, informando a atual.

    As outras sessões caem; a de quem trocou é renovada.
    """

    def __init__(
        self,
        usuarios: RepositorioDeUsuarios,
        sessoes: EmissorDeSessoes,
        limite: ControleDeTentativas,
    ) -> None:
        self._usuarios = usuarios
        self._sessoes = sessoes
        self._limite = limite

    def executar(self, nome: str, senha_atual: str, senha_nova: str) -> Sessao:
        # Uma sessão esquecida aberta não pode virar adivinhação da senha: conta como no login.
        self._limite.registrar_tentativa(nome)
        try:
            marca = self._usuarios.conferir(nome, senha_atual)
        except Exception:
            self._limite.desfazer_tentativa(nome)
            raise
        if marca is None:
            raise DadosDeAcessoInvalidos("A senha atual não confere.")
        self._limite.registrar_sucesso(nome)
        nova = self._usuarios.trocar_senha(nome, senha_nova, se_marca=marca)
        return self._sessoes.emitir(nome, nova)
