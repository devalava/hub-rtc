from datetime import UTC, datetime, timedelta
from pathlib import Path

from hub_rtc.adaptadores.sessoes_hmac import SessoesHmac, segredo_do_arquivo

SEGREDO = b"s" * 32


class AgoraFalso:
    def __init__(self) -> None:
        self.agora = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.agora


def sessoes(agora: AgoraFalso, segredo: bytes = SEGREDO) -> SessoesHmac:
    return SessoesHmac(segredo, timedelta(hours=12), agora)


def test_token_emitido_identifica_o_usuario_e_expira_em_12_horas() -> None:
    agora = AgoraFalso()
    sessao = sessoes(agora).emitir("maria")

    assert sessao.expira_em == agora.agora + timedelta(hours=12)
    assert sessoes(agora).usuario_do_token(sessao.token) == "maria"


def test_token_vencido_nao_vale() -> None:
    agora = AgoraFalso()
    token = sessoes(agora).emitir("maria").token

    agora.agora += timedelta(hours=12, seconds=1)

    assert sessoes(agora).usuario_do_token(token) is None


def test_token_com_corpo_adulterado_nao_vale() -> None:
    agora = AgoraFalso()
    token = sessoes(agora).emitir("maria").token
    outro = sessoes(agora).emitir("joao").token

    adulterado = outro.split(".")[0] + "." + token.split(".")[1]

    assert sessoes(agora).usuario_do_token(adulterado) is None


def test_token_assinado_com_outro_segredo_nao_vale() -> None:
    agora = AgoraFalso()
    token = sessoes(agora, b"x" * 32).emitir("maria").token

    assert sessoes(agora).usuario_do_token(token) is None


def test_lixo_nao_vale_e_nao_quebra() -> None:
    for token in ["", "abc", "a.b", ".", "não-ascii-ç.é", "e30.e30"]:
        assert sessoes(AgoraFalso()).usuario_do_token(token) is None


def test_segredo_e_criado_uma_vez_e_reaproveitado(tmp_path: Path) -> None:
    arquivo = tmp_path / "dados" / "segredo"

    primeiro = segredo_do_arquivo(arquivo)

    assert len(primeiro) == 32
    assert segredo_do_arquivo(arquivo) == primeiro


def test_sessao_encerrada_continua_recusada_depois_de_reiniciar(tmp_path: Path) -> None:
    arquivo = tmp_path / "sessoes_encerradas.json"
    antes = SessoesHmac(b"segredo-de-teste", timedelta(hours=1))
    antes.guardar_encerradas_em(arquivo)
    token = antes.emitir("maria").token
    antes.revogar(token)

    depois = SessoesHmac(b"segredo-de-teste", timedelta(hours=1))
    depois.guardar_encerradas_em(arquivo)

    assert depois.usuario_do_token(token) is None
