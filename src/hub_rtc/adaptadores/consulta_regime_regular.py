"""Consulta de NCM, NBS e classificações nos dados abertos do motor Regime Regular."""

import re
from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from html import unescape
from typing import Any

import httpx

from hub_rtc.adaptadores.http_motor import requisitar
from hub_rtc.dominio.consulta import DetalheDaClassificacao, Nomenclatura

BASE = "/api/calculadora/dados-abertos"
NOME_DO_MOTOR = "Regime Regular"
# Do mais geral ao mais específico; o motor repete o mesmo texto em vários níveis.
NIVEIS_DA_DESCRICAO = ("capitulo", "posicao", "subposicao", "item", "subitem")
MARCAS_HTML = re.compile(r"<[^>]+>")

Json = Mapping[str, Any]


def _texto(bruto: str) -> str:
    return " ".join(unescape(MARCAS_HTML.sub("", bruto)).split())


def _descricoes(corpo: Json) -> tuple[str, ...]:
    textos: list[str] = []
    for nivel in NIVEIS_DA_DESCRICAO:
        texto = _texto(str(corpo.get(nivel) or ""))
        if texto and texto not in textos:
            textos.append(texto)
    return tuple(textos)


def _nomenclatura(codigo: str, corpo: Json) -> Nomenclatura:
    return Nomenclatura(
        codigo=codigo,
        descricoes=_descricoes(corpo),
        tributada_pelo_imposto_seletivo=bool(corpo.get("tributadoPeloImpostoSeletivo")),
    )


def _percentual(corpo: Json, chave: str) -> Decimal:
    return Decimal(str(corpo.get(chave) or 0))


class ConsultaRegimeRegular:
    """Cumpre a porta de consulta conversando com os dados abertos do motor."""

    def __init__(self, cliente: httpx.Client) -> None:
        self._cliente = cliente

    def _obter(self, caminho: str, **parametros: str) -> Any:  # noqa: ANN401 (JSON do motor)
        resposta = requisitar(
            lambda: self._cliente.get(f"{BASE}/{caminho}", params=parametros), NOME_DO_MOTOR
        )
        return resposta.json()

    def ncm(self, codigo: str, data: date) -> Nomenclatura:
        return _nomenclatura(codigo, self._obter("ncm", ncm=codigo, data=data.isoformat()))

    def nbs(self, codigo: str, data: date) -> Nomenclatura:
        return _nomenclatura(codigo, self._obter("nbs", nbs=codigo, data=data.isoformat()))

    def codigos_de_classificacao_da_nbs(self, codigo: str, data: date) -> tuple[str, ...]:
        corpo = self._obter("classificacoes-tributarias/nbs", nbs=codigo, data=data.isoformat())
        return tuple(str(c) for c in corpo)

    def classificacao(self, codigo: str, data: date) -> DetalheDaClassificacao:
        corpo = self._obter(
            f"classificacoes-tributarias/cbs-ibs/class-trib/{codigo}", data=data.isoformat()
        )
        return DetalheDaClassificacao(
            codigo=corpo["codigo"],
            descricao=corpo["descricao"],
            tratamento=corpo.get("descricaoTratamentoTributario") or "",
            nomenclatura=corpo.get("nomenclatura") or "",
            reducao_cbs=_percentual(corpo, "percentualReducaoCbs"),
            reducao_ibs_uf=_percentual(corpo, "percentualReducaoIbsUf"),
            reducao_ibs_municipal=_percentual(corpo, "percentualReducaoIbsMun"),
        )
