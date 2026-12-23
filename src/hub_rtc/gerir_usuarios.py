"""Comando para cadastrar quem pode usar o Hub.

Com o Hub no Docker:  docker compose exec hub python -m hub_rtc.gerir_usuarios criar maria
Subcomandos: criar NOME [--admin] | senha NOME | desbloquear NOME | admin NOME | comum NOME |
remover NOME | listar
Para automação (CI), a senha pode vir da entrada padrão: --senha-stdin.
"""

import argparse
import getpass
import os
import sys
from collections.abc import Sequence

from hub_rtc.adaptadores.sessoes_hmac import segredo_do_arquivo
from hub_rtc.adaptadores.tentativas_sqlite import TentativasEmSqlite
from hub_rtc.adaptadores.usuarios_em_arquivo import UsuariosEmArquivo
from hub_rtc.configuracao import diretorio_de_dados
from hub_rtc.dominio.acesso import normalizar_nome
from hub_rtc.dominio.erros import ErroDoHub


def _ler_senha(da_entrada_padrao: bool) -> str:
    if da_entrada_padrao:
        return sys.stdin.readline().rstrip("\r\n")
    senha = getpass.getpass("Senha: ")
    if senha != getpass.getpass("Repita a senha: "):
        raise ErroDoHub("As senhas não são iguais.")
    return senha


def _argumentos(argv: Sequence[str]) -> argparse.Namespace:
    analisador = argparse.ArgumentParser(prog="hub_rtc.gerir_usuarios")
    comandos = analisador.add_subparsers(dest="comando", required=True)
    for nome in ("criar", "senha"):
        comando = comandos.add_parser(nome)
        comando.add_argument("usuario")
        comando.add_argument("--senha-stdin", action="store_true")
        if nome == "criar":
            comando.add_argument("--admin", action="store_true")
    comandos.add_parser("desbloquear").add_argument("usuario")
    comandos.add_parser("admin").add_argument("usuario")
    comandos.add_parser("comum").add_argument("usuario")
    comandos.add_parser("remover").add_argument("usuario")
    comandos.add_parser("listar")
    return analisador.parse_args(argv)


def _desbloquear(nome: str, tentativas: TentativasEmSqlite) -> str:
    if not tentativas.desbloquear(nome):
        raise ErroDoHub("Não foi possível gravar o desbloqueio. Reinicie o Hub ou espere 5 min.")
    return f"{nome} desbloqueado."


def executar(
    argv: Sequence[str], usuarios: UsuariosEmArquivo, tentativas: TentativasEmSqlite
) -> str:
    args = _argumentos(argv)
    match args.comando:
        case "criar":
            nome = usuarios.criar(args.usuario, _ler_senha(args.senha_stdin), args.admin)
            return f"Usuário {nome} criado" + (" como administrador." if args.admin else ".")
        case "admin" | "comum":
            nome = normalizar_nome(args.usuario)
            usuarios.definir_admin(nome, args.comando == "admin")
            return (
                f"{nome} agora é {'administrador' if args.comando == 'admin' else 'usuário comum'}."
            )
        case "senha":
            nome = normalizar_nome(args.usuario)
            usuarios.trocar_senha(nome, _ler_senha(args.senha_stdin))
            tentativas.desbloquear(nome)
            return f"Senha de {nome} trocada."
        case "desbloquear":
            return _desbloquear(normalizar_nome(args.usuario), tentativas)
        case "remover":
            nome = normalizar_nome(args.usuario)
            usuarios.remover(nome)
            return f"Usuário {nome} removido: as sessões abertas dele deixam de valer."
        case _:
            linhas = (f"{u.nome}{' (administrador)' if u.admin else ''}" for u in usuarios.listar())
            return "\n".join(linhas) or "Nenhum usuário cadastrado."


def main() -> int:
    diretorio = diretorio_de_dados(os.environ)
    usuarios = UsuariosEmArquivo(diretorio / "usuarios.json")
    segredo = segredo_do_arquivo(diretorio / "segredo")
    tentativas = TentativasEmSqlite(diretorio / "tentativas.sqlite3", segredo)
    try:
        print(executar(sys.argv[1:], usuarios, tentativas))
    except ErroDoHub as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
