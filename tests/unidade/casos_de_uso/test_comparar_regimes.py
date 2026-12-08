from decimal import Decimal

from hub_rtc.casos_de_uso.comparar_regimes import CompararRegimes
from hub_rtc.dominio.comparativo import (
    AliquotasDoAno,
    Cenario,
    Compra,
    PedidoComparativo,
    Receita,
)
from hub_rtc.dominio.operacao import AliquotasNominais, Operacao
from hub_rtc.dominio.resultado import ResultadoCalculo, TributosDoItem

D = Decimal


class MotorFalso:
    """Cobra 10% de CBS e 1% de IBS sobre a base de cada item, como faria o motor."""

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
            ),
            simulado=True,
        )


def pedido() -> PedidoComparativo:
    def ano(numero: int) -> AliquotasDoAno:
        return AliquotasDoAno(numero, AliquotasNominais(D(10), D("0.5"), D("0.5")))

    return PedidoComparativo(
        receita_bruta_12_meses=D(100_000),
        uf="RJ",
        municipio=3304557,
        receitas=(Receita("I", D(1000)),),
        anos=(ano(2027), ano(2033)),
        compras=(Compra(D(400)),),
    )


def test_compara_cada_ano_com_uma_chamada_ao_motor() -> None:
    motor = MotorFalso()

    resultado = CompararRegimes(motor).executar(pedido())

    assert [o.fato_gerador.year for o in motor.recebidas] == [2027, 2033]
    assert [a.ano for a in resultado.anos] == [2027, 2033]
    assert [c.cenario for c in resultado.anos[0].cenarios] == [
        Cenario.ATUAL,
        Cenario.SIMPLES,
        Cenario.HIBRIDO,
    ]


def test_iva_do_hibrido_vem_do_motor() -> None:
    resultado = CompararRegimes(MotorFalso()).executar(pedido())

    iva = resultado.anos[0].cenarios[2].iva

    assert iva is not None
    assert iva.debito.cbs == D(100)  # 10% de 1.000 de venda
    assert iva.credito_fornecedor_regular.cbs == D(40)  # 10% de 400 de compra
    assert iva.a_recolher.cbs == D(60)


def test_devolve_o_enquadramento_de_cada_anexo() -> None:
    resultado = CompararRegimes(MotorFalso()).executar(pedido())

    assert [(e.anexo, e.faixa) for e in resultado.enquadramentos] == [("I", 1)]
    assert resultado.avisos == ()


def test_compra_sem_credito_nao_abate_o_debito_do_hibrido() -> None:
    motor = MotorFalso()
    base = pedido()
    com_pessoal = PedidoComparativo(
        receita_bruta_12_meses=base.receita_bruta_12_meses,
        uf=base.uf,
        municipio=base.municipio,
        receitas=base.receitas,
        anos=base.anos,
        compras=(
            Compra(D(400), descricao="Advogado"),
            Compra(D(300), descricao="Despesa pessoal", gera_credito=False),
            Compra(D(200), fornecedor_do_simples=True, gera_credito=False),
        ),
    )

    resultado = CompararRegimes(motor).executar(com_pessoal)

    assert len(motor.recebidas[0].itens) == 2  # a venda e só a compra com crédito
    iva = resultado.anos[0].cenarios[2].iva
    assert iva is not None
    assert iva.credito_fornecedor_regular.cbs == D(40)
    assert iva.credito_fornecedor_simples.total == D(0)
