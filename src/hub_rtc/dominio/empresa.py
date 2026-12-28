"""Dados de uma empresa a partir do CNPJ: nome, UF, município e o regime que a Receita informa.

O regime vem do que a empresa declarou à Receita (opção pelo Simples ou pelo MEI e, para as demais,
a forma de tributação do último ano com escrituração entregue). Serve de ponto de partida: pode não
ser o regime de hoje, e muitas empresas não têm essa informação.
"""

import re
from dataclasses import dataclass
from enum import StrEnum

from hub_rtc.dominio.erros import OperacaoInvalida

TAMANHO_DO_CNPJ = 14
PESOS_DO_PRIMEIRO_DIGITO = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
PESOS_DO_SEGUNDO_DIGITO = (6, *PESOS_DO_PRIMEIRO_DIGITO)
CODIGO_DO_ZERO = 48
MENSAGEM_CNPJ = (
    "CNPJ inválido: informe os 14 caracteres (os 12 primeiros com números ou letras e os 2 "
    "últimos, números, são o dígito verificador)"
)


def _digito_verificador(base: str, pesos: tuple[int, ...]) -> int:
    # Letras valem o código ASCII menos 48 (A = 17), como nos CNPJs alfanuméricos de 2026.
    soma = sum((ord(c) - CODIGO_DO_ZERO) * p for c, p in zip(base, pesos, strict=True))
    resto = soma % 11
    return 0 if resto < 2 else 11 - resto  # noqa: PLR2004


def normalizar_cnpj(texto: str) -> str:
    """CNPJ só com os 14 caracteres (maiúsculas), conferido pelo dígito verificador."""
    cnpj = re.sub(r"[.\-/\s]", "", texto).upper()
    if not re.fullmatch(r"[0-9A-Z]{12}\d{2}", cnpj) or len(set(cnpj)) == 1:
        raise OperacaoInvalida(MENSAGEM_CNPJ)
    primeiro = _digito_verificador(cnpj[:12], PESOS_DO_PRIMEIRO_DIGITO)
    segundo = _digito_verificador(cnpj[:13], PESOS_DO_SEGUNDO_DIGITO)
    if cnpj[12:] != f"{primeiro}{segundo}":
        raise OperacaoInvalida(MENSAGEM_CNPJ)
    return cnpj


class RegimeCadastral(StrEnum):
    SIMPLES = "simples"
    MEI = "mei"
    PRESUMIDO = "presumido"
    REAL = "real"
    # Arbitrado, imune, isenta ou outra forma que não é Presumido nem Real.
    OUTRO = "outro"
    NAO_INFORMADO = "nao_informado"


def regime_cadastral(
    optante_simples: bool | None,
    optante_mei: bool | None,
    formas_por_ano: list[tuple[int, str]],
) -> tuple[RegimeCadastral, int | None]:
    """Regime informado à Receita e o ano a que ele se refere (só para Presumido, Real e outro).

    Pega o último ano com forma de tributação; se o ano tem várias, vale a última da lista.
    """
    if optante_mei:
        return RegimeCadastral.MEI, None
    if optante_simples:
        return RegimeCadastral.SIMPLES, None
    if not formas_por_ano:
        return RegimeCadastral.NAO_INFORMADO, None
    ano = max(a for a, _ in formas_por_ano)
    forma = [f for a, f in formas_por_ano if a == ano][-1].upper()
    if "PRESUMIDO" in forma:
        return RegimeCadastral.PRESUMIDO, ano
    if "REAL" in forma:
        return RegimeCadastral.REAL, ano
    return RegimeCadastral.OUTRO, ano


@dataclass(frozen=True)
class DadosDaEmpresa:
    cnpj: str
    razao_social: str
    uf: str | None
    municipio_ibge: int | None
    situacao: str | None
    cnae_descricao: str | None
    regime: RegimeCadastral
    ano_do_regime: int | None = None

    @property
    def orientacao(self) -> str:
        """O que o regime informado significa para o uso no Hub."""
        ano = self.ano_do_regime
        if self.regime is RegimeCadastral.SIMPLES:
            return (
                "Optante do Simples Nacional: use a aba Comparativo, ou a Apuração se a "
                "empresa recolher IBS e CBS por fora do DAS."
            )
        if self.regime is RegimeCadastral.MEI:
            return "MEI: o sistema não calcula o MEI (o motor do Simples o recusa)."
        if self.regime in (RegimeCadastral.PRESUMIDO, RegimeCadastral.REAL):
            nome = "Lucro Presumido" if self.regime is RegimeCadastral.PRESUMIDO else "Lucro Real"
            return (
                f"{nome}, segundo a última escrituração informada à Receita ({ano}). "
                "Confirme com a empresa: o regime pode ter mudado."
            )
        if self.regime is RegimeCadastral.OUTRO:
            return (
                f"A forma de tributação informada em {ano} não é Presumido nem Real "
                "(arbitrado, imune ou isenta): escolha o regime à mão."
            )
        return (
            "A Receita não informa o regime desta empresa (comum quando ela não entrega "
            "escrituração): escolha o regime à mão."
        )
