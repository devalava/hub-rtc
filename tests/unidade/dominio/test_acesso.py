import pytest

from hub_rtc.dominio.acesso import LimiteDeTentativas, normalizar_nome, validar_senha
from hub_rtc.dominio.erros import DadosDeAcessoInvalidos, TentativasDemais


def test_nome_vira_minusculo_e_sem_espacos_nas_pontas() -> None:
    assert normalizar_nome("  Maria.Silva ") == "maria.silva"


@pytest.mark.parametrize("nome", ["ab", "com espaco", "a" * 33, "-comeca-com-hifen", "açúcar", ""])
def test_nome_fora_da_regra_e_recusado(nome: str) -> None:
    with pytest.raises(DadosDeAcessoInvalidos):
        normalizar_nome(nome)


def test_senha_precisa_de_10_caracteres() -> None:
    validar_senha("1234567890")
    with pytest.raises(DadosDeAcessoInvalidos):
        validar_senha("123456789")


def test_senha_muito_longa_e_recusada() -> None:
    with pytest.raises(DadosDeAcessoInvalidos):
        validar_senha("a" * 257)


class RelogioFalso:
    def __init__(self) -> None:
        self.agora = 1000.0

    def __call__(self) -> float:
        return self.agora


def test_bloqueia_depois_de_cinco_falhas_e_libera_depois_do_prazo() -> None:
    relogio = RelogioFalso()
    limite = LimiteDeTentativas(maximo=5, bloqueio_segundos=300, relogio=relogio)
    for _ in range(4):
        limite.registrar_falha("maria")
    limite.verificar("maria")  # ainda pode tentar

    limite.registrar_falha("maria")
    with pytest.raises(TentativasDemais, match="5 min"):
        limite.verificar("maria")

    relogio.agora += 301
    limite.verificar("maria")


def test_bloqueio_vale_so_para_o_usuario_que_errou() -> None:
    limite = LimiteDeTentativas(maximo=2, relogio=RelogioFalso())
    limite.registrar_falha("maria")
    limite.registrar_falha("maria")

    limite.verificar("joao")
    with pytest.raises(TentativasDemais):
        limite.verificar("maria")


def test_acerto_zera_a_contagem_de_falhas() -> None:
    limite = LimiteDeTentativas(maximo=3, relogio=RelogioFalso())
    limite.registrar_falha("maria")
    limite.registrar_falha("maria")
    limite.registrar_sucesso("maria")
    limite.registrar_falha("maria")
    limite.registrar_falha("maria")

    limite.verificar("maria")


def test_falhas_antigas_saem_da_contagem() -> None:
    relogio = RelogioFalso()
    limite = LimiteDeTentativas(maximo=3, relogio=relogio)
    limite.registrar_falha("maria")
    limite.registrar_falha("maria")
    relogio.agora += 901
    limite.registrar_falha("maria")

    limite.verificar("maria")
