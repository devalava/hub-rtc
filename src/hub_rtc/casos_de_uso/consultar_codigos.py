from datetime import date

from hub_rtc.dominio.consulta import (
    ClassificacaoDaNbs,
    ConsultaDeNbs,
    DetalheDaClassificacao,
    Nomenclatura,
    normalizar_nbs,
    normalizar_ncm,
)
from hub_rtc.portas.catalogo_tributario import CatalogoTributario
from hub_rtc.portas.consulta_de_codigos import ConsultaDeCodigos


class ConsultarCodigos:
    def __init__(self, consulta: ConsultaDeCodigos, catalogo: CatalogoTributario) -> None:
        self._consulta = consulta
        self._catalogo = catalogo

    def ncm(self, codigo: str, data: date) -> Nomenclatura:
        return self._consulta.ncm(normalizar_ncm(codigo), data)

    def nbs(self, codigo: str, data: date) -> ConsultaDeNbs:
        limpo = normalizar_nbs(codigo)
        nomenclatura = self._consulta.nbs(limpo, data)
        aceitas = self._consulta.codigos_de_classificacao_da_nbs(limpo, data)
        # Cada classificação com a descrição e o CST do catálogo; o que o catálogo não
        # conhece ainda aparece, só com o código.
        do_catalogo = {
            classificacao.codigo: ClassificacaoDaNbs(
                classificacao.codigo, classificacao.descricao, situacao.codigo
            )
            for situacao in self._catalogo.situacoes_tributarias(data)
            for classificacao in situacao.classificacoes
        }
        return ConsultaDeNbs(
            nomenclatura,
            tuple(
                do_catalogo.get(codigo, ClassificacaoDaNbs(codigo, "", "")) for codigo in aceitas
            ),
        )

    def classificacao(self, codigo: str, data: date) -> DetalheDaClassificacao:
        return self._consulta.classificacao(codigo.strip(), data)
