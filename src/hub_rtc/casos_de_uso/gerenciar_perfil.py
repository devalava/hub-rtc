from hub_rtc.dominio.erros import RegistroNaoEncontrado
from hub_rtc.dominio.perfil import Perfil, tipo_da_imagem
from hub_rtc.portas.acesso import RepositorioDePerfis


class GerenciarPerfil:
    """A foto e a cor do próprio usuário."""

    def __init__(self, perfis: RepositorioDePerfis) -> None:
        self._perfis = perfis

    def obter(self, nome: str) -> Perfil:
        return self._perfis.perfil(nome)

    def foto(self, nome: str) -> tuple[bytes, str]:
        """Os bytes e o tipo da foto."""
        dados = self._perfis.foto(nome)
        if dados is None:
            raise RegistroNaoEncontrado("Sem foto.")
        return dados, tipo_da_imagem(dados)

    def salvar_foto(self, nome: str, dados: bytes) -> Perfil:
        tipo_da_imagem(dados)  # recusa o que não é imagem antes de gravar
        self._perfis.salvar_foto(nome, dados)
        return self._perfis.perfil(nome)

    def apagar_foto(self, nome: str) -> Perfil:
        self._perfis.apagar_foto(nome)
        return self._perfis.perfil(nome)

    def trocar_cor(self, nome: str) -> int:
        return self._perfis.trocar_cor(nome)
