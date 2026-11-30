"""Operação do Simples Nacional. Valida só o formato; a regra tributária é do motor."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from hub_rtc.dominio.erros import OperacaoInvalida
from hub_rtc.dominio.operacao import exigir_digitos

ANEXOS = ("I", "II", "III", "IV", "V")
CRT_ACEITOS = (1, 2)
ALIQUOTA_MAXIMA = Decimal(100)
TAMANHO_ATIVIDADE = 2
TAMANHO_CLASSIFICACAO = 6
TAMANHO_NBS = 9

NFSE = 91
# Códigos da NFS-e (NT 2026.005), cada um com o significado no comentário.
SITUACOES_NO_SIMPLES = (1, 2, 3, 4)  # não optante, MEI, ME/EPP, opção pendente
REGIMES_IBS_CBS = (1, 2, 3)  # ambos pelo Simples, IBS pelo regular, ambos pelo regular
REGIME_IBS_CBS_REGULAR = 3
REGIMES_TRIBUTOS = (1, 2, 3)  # federais e ISS pelo Simples, só federais, nenhum
TRIBUTACOES_ISS = (1, 2, 3, 4)  # tributável, imunidade, exportação, não incidência
RETENCOES_ISS = (1, 2, 3)  # não retido, retido pelo tomador, retido pelo intermediário
BENEFICIOS_MUNICIPAIS = (1, 2, 3, 4)  # isenção, redução em %, redução em R$, alíquota


def _exigir_codigo(valor: int | None, aceitos: tuple[int, ...], nome: str) -> None:
    if valor is not None and valor not in aceitos:
        lista = ", ".join(str(codigo) for codigo in aceitos)
        raise OperacaoInvalida(f"{nome} deve ser um de {lista}, recebido {valor}")


@dataclass(frozen=True)
class ParAliquotas:
    """Alíquotas efetivas em %. O IBS é nulo quando o sublimite impede recolhê-lo."""

    cbs: Decimal | None
    ibs: Decimal | None

    def __post_init__(self) -> None:
        for valor in (self.cbs, self.ibs):
            if valor is not None and not 0 <= valor <= ALIQUOTA_MAXIMA:
                raise OperacaoInvalida(
                    f"alíquota efetiva deve estar entre 0 e {ALIQUOTA_MAXIMA}%, recebido {valor}"
                )


@dataclass(frozen=True)
class AnexoAliquotas:
    par: ParAliquotas
    # Usado nos anexos III a V quando o ISS não entra no cálculo do Simples.
    sem_redistribuicao_iss: ParAliquotas | None = None


@dataclass(frozen=True)
class AliquotasEfetivas:
    """Linha de alíquotas efetivas do contribuinte no período, por anexo."""

    anexos: Mapping[str, AnexoAliquotas]
    fator_r: bool | None = None
    impedimento_sublimite: bool = False

    def __post_init__(self) -> None:
        for anexo in self.anexos:
            if anexo not in ANEXOS:
                raise OperacaoInvalida(f"anexo '{anexo}' desconhecido; use {', '.join(ANEXOS)}")


@dataclass(frozen=True)
class RegimeNfse:
    """Como o prestador apura os tributos na NFS-e; substitui o CRT dos outros documentos."""

    situacao_simples: int
    regime_ibs_cbs: int | None = None
    regime_tributos: int | None = None

    def __post_init__(self) -> None:
        _exigir_codigo(self.situacao_simples, SITUACOES_NO_SIMPLES, "situação do prestador")
        _exigir_codigo(self.regime_ibs_cbs, REGIMES_IBS_CBS, "regime do IBS e da CBS")
        _exigir_codigo(self.regime_tributos, REGIMES_TRIBUTOS, "regime dos tributos")

    @property
    def ibs_e_cbs_pelo_regime_regular(self) -> bool:
        return self.regime_ibs_cbs == REGIME_IBS_CBS_REGULAR


@dataclass(frozen=True)
class IssNfse:
    """ISS do serviço na NFS-e: decide qual par de alíquotas do anexo o motor usa."""

    tributacao: int | None = None
    retencao: int | None = None
    beneficio_municipal: int | None = None

    def __post_init__(self) -> None:
        _exigir_codigo(self.tributacao, TRIBUTACOES_ISS, "tributação do ISS")
        _exigir_codigo(self.retencao, RETENCOES_ISS, "retenção do ISS")
        _exigir_codigo(self.beneficio_municipal, BENEFICIOS_MUNICIPAIS, "benefício municipal")


@dataclass(frozen=True)
class ItemSimples:
    numero: int
    atividade: str
    classificacao_tributaria: str
    base_calculo: Decimal
    valor_imposto_seletivo: Decimal = Decimal(0)
    ncm: str | None = None
    nbs: str | None = None
    iss: IssNfse | None = None

    def __post_init__(self) -> None:
        if self.numero < 1:
            raise OperacaoInvalida(f"número do item deve ser positivo, recebido {self.numero}")
        exigir_digitos(self.atividade, TAMANHO_ATIVIDADE, "atividade")
        exigir_digitos(
            self.classificacao_tributaria, TAMANHO_CLASSIFICACAO, "classificação tributária"
        )
        if self.nbs is not None:
            exigir_digitos(self.nbs, TAMANHO_NBS, "NBS")
        if self.base_calculo < 0 or self.valor_imposto_seletivo < 0:
            raise OperacaoInvalida("base de cálculo e Imposto Seletivo não podem ser negativos")


@dataclass(frozen=True)
class OperacaoSimples:
    data: date
    tipo_documento: int
    # Documentos com CRT (NF-e, NFC-e, CT-e...): crt preenchido e regime_nfse vazio.
    # NFS-e: o contrário. Ver _validar_regime.
    crt: int | None
    # Dispensadas só quando IBS e CBS são apurados pelo regime regular.
    aliquotas_efetivas: AliquotasEfetivas | None
    itens: tuple[ItemSimples, ...]
    regime_nfse: RegimeNfse | None = None

    @property
    def nfse(self) -> bool:
        return self.tipo_documento == NFSE

    def __post_init__(self) -> None:
        if self.nfse:
            self._validar_regime_da_nfse()
        else:
            self._validar_regime_com_crt()
        self._validar_aliquotas()
        self._validar_itens()

    def _validar_regime_da_nfse(self) -> None:
        if self.crt is not None:
            raise OperacaoInvalida("a NFS-e não tem CRT: informe o regime_nfse do prestador")
        if self.regime_nfse is None:
            raise OperacaoInvalida("a NFS-e exige a situação do prestador no Simples (regime_nfse)")

    def _validar_regime_com_crt(self) -> None:
        if self.crt not in CRT_ACEITOS:
            raise OperacaoInvalida(f"CRT deve ser 1 ou 2, recebido {self.crt}")
        if self.regime_nfse is not None or any(item.iss for item in self.itens):
            raise OperacaoInvalida("o regime do prestador e os dados de ISS só valem na NFS-e")

    def _validar_aliquotas(self) -> None:
        pelo_regime_regular = (
            self.regime_nfse is not None and self.regime_nfse.ibs_e_cbs_pelo_regime_regular
        )
        if self.aliquotas_efetivas is None and not pelo_regime_regular:
            raise OperacaoInvalida("informe as alíquotas efetivas do período")

    def _validar_itens(self) -> None:
        if not self.itens:
            raise OperacaoInvalida("a operação precisa de ao menos um item")
        numeros = [item.numero for item in self.itens]
        if len(set(numeros)) != len(numeros):
            raise OperacaoInvalida("número de item repetido na operação")
