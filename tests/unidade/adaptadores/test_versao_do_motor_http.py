import httpx

from hub_rtc.adaptadores.versao_do_motor_http import (
    VALIDADE_PADRAO,
    FonteDaVersao,
    VersaoDoMotorHttp,
)

CORPO = {"versaoApp": "1.7.2", "versaoDb": "V0073", "dataVersaoDb": "2026-11-09"}


class Motor:
    def __init__(self, status: int = 200) -> None:
        self.status = status
        self.chamadas = 0

    def responder(self, requisicao: httpx.Request) -> httpx.Response:
        self.chamadas += 1
        return httpx.Response(self.status, json=CORPO)


class Relogio:
    def __init__(self) -> None:
        self.segundos = 1000.0

    def __call__(self) -> float:
        return self.segundos


def versao_do(motor: Motor, relogio: Relogio | None = None) -> VersaoDoMotorHttp:
    cliente = httpx.Client(base_url="http://motor", transport=httpx.MockTransport(motor.responder))
    fonte = FonteDaVersao(cliente, "/api/versao", "Regime Regular")
    return VersaoDoMotorHttp(fonte, relogio or Relogio())


def test_diz_motor_versao_e_base() -> None:
    assert versao_do(Motor()).versao() == "Regime Regular 1.7.2 · base V0073 (2026-11-09)"


def test_nao_pergunta_ao_motor_a_cada_calculo() -> None:
    motor = Motor()
    versao = versao_do(motor)

    versao.versao()
    versao.versao()

    assert motor.chamadas == 1


def test_pergunta_de_novo_depois_da_validade() -> None:
    motor, relogio = Motor(), Relogio()
    versao = versao_do(motor, relogio)

    versao.versao()
    relogio.segundos += VALIDADE_PADRAO.total_seconds() + 1
    versao.versao()

    assert motor.chamadas == 2


def test_motor_com_erro_vira_versao_desconhecida_e_nao_fica_guardada() -> None:
    motor = Motor(status=500)
    versao = versao_do(motor)

    assert versao.versao() == "Regime Regular (versão desconhecida)"
    versao.versao()

    assert motor.chamadas == 2
