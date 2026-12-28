import asyncio

from hub_rtc.entrada.limite_de_pedidos import LimiteDePedidos
from hub_rtc.entrada.protecao import Enviar, Mensagem, Receber


async def _ok(scope: Mensagem, receive: Receber, send: Enviar) -> None:
    await send({"type": "http.response.start", "status": 200, "headers": []})


async def _receber() -> Mensagem:
    return {"type": "http.request"}


def _pedir(limite: LimiteDePedidos, caminho: str = "/api/x", sessao: str = "Bearer a") -> int:
    saida: list[Mensagem] = []

    async def enviar(mensagem: Mensagem) -> None:
        saida.append(mensagem)

    escopo = {"type": "http", "path": caminho, "headers": [(b"authorization", sessao.encode())]}
    asyncio.run(limite(escopo, _receber, enviar))
    return int(saida[0]["status"])


def test_recusa_depois_do_teto_sem_afetar_outra_sessao_e_libera_com_o_tempo() -> None:
    agora = [0.0]
    limite = LimiteDePedidos(_ok, por_minuto=3, relogio=lambda: agora[0])
    assert [_pedir(limite) for _ in range(4)] == [200, 200, 200, 429]
    assert _pedir(limite, sessao="Bearer outra") == 200
    assert _pedir(limite, caminho="/index.html") == 200
    agora[0] = 61.0
    assert _pedir(limite) == 200
