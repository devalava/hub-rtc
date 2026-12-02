"""Erros que o Hub sabe explicar ao usuário, sem detalhes de HTTP."""


class ErroDoHub(Exception):
    """Base de todos os erros esperados do Hub."""


class OperacaoInvalida(ErroDoHub):
    """Os dados informados não formam uma operação válida."""


class MotorRejeitouOperacao(ErroDoHub):
    """O motor oficial recusou a operação (regra tributária ou dado inconsistente)."""


class MotorIndisponivel(ErroDoHub):
    """Não foi possível obter resposta do motor oficial."""


class DadosDeAcessoInvalidos(ErroDoHub):
    """Nome de usuário ou senha fora das regras (ao cadastrar)."""


class NaoAutenticado(ErroDoHub):
    """Credenciais ou sessão inválidas: é preciso entrar."""


class TentativasDemais(ErroDoHub):
    """Muitas tentativas de entrar erradas: o acesso fica bloqueado por um tempo."""


class RegistroNaoEncontrado(ErroDoHub):
    """O cálculo pedido não existe no histórico (ou não é de quem pede)."""


class AcessoNegado(ErroDoHub):
    """O usuário entrou, mas não tem permissão para isso (ex.: não é administrador)."""
