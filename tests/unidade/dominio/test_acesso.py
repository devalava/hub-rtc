import pytest

from hub_rtc.dominio.acesso import normalizar_nome, validar_senha
from hub_rtc.dominio.erros import DadosDeAcessoInvalidos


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
