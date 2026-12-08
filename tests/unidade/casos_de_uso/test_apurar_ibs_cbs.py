from decimal import Decimal

from hub_rtc.casos_de_uso.apurar_ibs_cbs import ApurarIbsCbs
from hub_rtc.dominio.apuracao import AnoDaApuracao, Lancamento, PedidoApuracao, TipoDeLancamento
from hub_rtc.dominio.operacao import AliquotasNominais, Operacao
from hub_rtc.dominio.resultado import ResultadoCalculo, TributosDoItem

D = Decimal


class MotorFalso:
    """10% de CBS e 1% de IBS sobre a base de cada item."""

    def __init__(self) -> None:
        self.recebidas: list[Operacao] = []

    def calcular(self, operacao: Operacao) -> ResultadoCalculo:
        self.recebidas.append(operacao)
        return ResultadoCalculo(
            tuple(
                TributosDoItem(
                    i.numero,
                    D(0),
                    (i.base_calculo or D(0)) / 10,
                    (i.base_calculo or D(0)) / 100,
                    D(0),
                    D(0),
                )
                for i in operacao.itens
            )
        )


def ano(numero: int) -> AnoDaApuracao:
    return AnoDaApuracao(numero, AliquotasNominais(D(10), D("0.5"), D("0.5")))


def test_uma_chamada_ao_motor_por_ano_e_debito_menos_credito() -> None:
    motor = MotorFalso()
    pedido = PedidoApuracao(
        "RJ",
        3304557,
        (
            Lancamento(TipoDeLancamento.PRESTADO, D(1000)),
            Lancamento(TipoDeLancamento.TOMADO, D(400), "Advogado"),
        ),
        (ano(2027), ano(2033)),
    )

    resultado = ApurarIbsCbs(motor).executar(pedido)

    assert [o.fato_gerador.year for o in motor.recebidas] == [2027, 2033]
    iva = resultado.anos[0].iva
    assert iva.debito.cbs == D(100)
    assert iva.credito_fornecedor_regular.cbs == D(40)
    assert iva.a_recolher.total == D(66)  # (100 + 10) - (40 + 4)
    assert resultado.anos[0].lancamentos[1].lancamento.descricao == "Advogado"


def test_sem_lancamento_para_o_motor_nao_o_chama() -> None:
    motor = MotorFalso()
    pedido = PedidoApuracao(
        "RJ",
        3304557,
        (Lancamento(TipoDeLancamento.TOMADO, D(400), gera_credito=False),),
        (ano(2027),),
    )

    resultado = ApurarIbsCbs(motor).executar(pedido)

    assert motor.recebidas == []
    assert resultado.anos[0].iva.credito.total == D(0)
    assert resultado.avisos
