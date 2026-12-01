from hub_rtc.dominio.acesso import Usuario, normalizar_nome
from hub_rtc.dominio.erros import DadosDeAcessoInvalidos
from hub_rtc.portas.acesso import RepositorioDeUsuarios


class AdministrarUsuarios:
    """O que um administrador pode fazer com os usuários, sem se trancar para fora."""

    def __init__(self, usuarios: RepositorioDeUsuarios) -> None:
        self._usuarios = usuarios

    def listar(self) -> tuple[Usuario, ...]:
        return self._usuarios.listar()

    def criar(self, nome: str, senha: str, admin: bool) -> Usuario:
        return Usuario(self._usuarios.criar(nome, senha, admin), admin)

    def trocar_senha(self, nome: str, senha: str) -> None:
        self._usuarios.trocar_senha(normalizar_nome(nome), senha)

    def definir_admin(self, nome: str, admin: bool) -> None:
        nome = normalizar_nome(nome)
        if not admin:
            self._garantir_outro_admin(nome)
        self._usuarios.definir_admin(nome, admin)

    def remover(self, nome: str, quem_pede: str) -> None:
        nome = normalizar_nome(nome)
        if nome == quem_pede:
            raise DadosDeAcessoInvalidos("Você não pode remover o seu próprio usuário.")
        self._garantir_outro_admin(nome)
        self._usuarios.remover(nome)

    def _garantir_outro_admin(self, nome: str) -> None:
        """Quem perde o poder de administrar (ou some) não pode ser o último administrador."""
        administradores = {u.nome for u in self._usuarios.listar() if u.admin}
        if administradores == {nome}:
            raise DadosDeAcessoInvalidos("Precisa existir ao menos um administrador.")
