import logging
from collections.abc import Mapping
from dataclasses import replace

from hub_rtc.dominio.acesso import Usuario
from hub_rtc.dominio.erros import RegistroNaoEncontrado
from hub_rtc.dominio.historico import (
    CalculoFeito,
    FiltroDoHistorico,
    PaginaDoHistorico,
    RegistroCompleto,
    TipoDeCalculo,
)
from hub_rtc.portas.historico import HistoricoDeCalculos, VersaoDoMotor

registro_de_eventos = logging.getLogger(__name__)


class RegistrarNoHistorico:
    def __init__(
        self,
        historico: HistoricoDeCalculos,
        versoes: Mapping[TipoDeCalculo, VersaoDoMotor],
    ) -> None:
        self._historico = historico
        self._versoes = versoes

    def executar(self, usuario: str, calculo: CalculoFeito) -> None:
        """Guarda o cálculo. Se não der, o cálculo já feito não pode se perder por isso."""
        try:
            versao = self._versoes[calculo.tipo].versao()
            self._historico.registrar(usuario, calculo, versao)
        except Exception:
            registro_de_eventos.exception("Não consegui gravar o cálculo no histórico")


class ConsultarHistorico:
    """Cada pessoa vê o próprio histórico; o administrador vê o de todos."""

    def __init__(self, historico: HistoricoDeCalculos) -> None:
        self._historico = historico

    def listar(self, quem: Usuario, filtro: FiltroDoHistorico) -> PaginaDoHistorico:
        if not quem.admin:
            filtro = replace(filtro, usuario=quem.nome)
        # Pede um a mais só para saber se há outra página.
        itens = self._historico.listar(replace(filtro, limite=filtro.limite + 1))
        pagina = itens[: filtro.limite]
        proximo = pagina[-1].id if len(itens) > filtro.limite else None
        return PaginaDoHistorico(pagina, proximo)

    def obter(self, quem: Usuario, identificador: int) -> RegistroCompleto:
        registro = self._historico.obter(identificador)
        # Registro de outra pessoa responde como inexistente: não revela que ele existe.
        if registro is None or (not quem.admin and registro.item.usuario != quem.nome):
            raise RegistroNaoEncontrado("Cálculo não encontrado no histórico.")
        return registro
