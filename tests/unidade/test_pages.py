"""O GitHub Pages publica a tela, mas a administração de usuários fica só no Hub."""

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def test_workflow_do_pages_tira_a_tela_de_administracao_do_que_publica() -> None:
    workflow = (RAIZ / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")

    remocao = workflow.index("admin.html")
    envio = workflow.index("upload-pages-artifact")

    assert "rm -f" in workflow[remocao - 40 : remocao + 20]
    assert remocao < envio
