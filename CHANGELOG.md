# Histórico de mudanças

Tudo o que muda no Hub RTC entra aqui, no mesmo commit da mudança. A versão atual também
aparece no rodapé das telas e em `GET /api/saude`.

Como registrar: suba a versão em `pyproject.toml` (novidade = 0.X.0; só correção = 0.X.Y),
escreva o que mudou **para quem usa** no topo deste arquivo e atualize o README se o
comportamento descrito lá mudou. Um teste confere que a versão do `pyproject.toml` é a mesma
da primeira entrada abaixo.

As versões 0.0.1 a 0.6.0 foram numeradas depois, em 01/12/2026, a partir do histórico do git.

## [0.7.0] — 2026-12-01

### Adicionado
- Rodapé das telas com a versão e a data do build. No GitHub Pages mostra também a versão da
  tela e avisa quando a tela e o Hub estão em versões diferentes.
- `GET /api/saude` passa a devolver `versao` e `build_em`.
- Este histórico de mudanças.

## [0.6.0] — 2026-11-30

### Adicionado
- Regime Regular: botão **Baixar CSV** no resultado. Planilha com o cabeçalho da operação, um
  item por linha (CST, classificação, NCM, NBS, base, alíquotas e tributos) e o total, com
  separador `;` e vírgula decimal para abrir direto no Excel. Rota `POST /api/calculos/regime-regular/csv`.

## [0.5.1] — 2026-11-30

### Corrigido
- O build das imagens dos motores não depende mais do `apt-get` (o CI caiu quando o repositório
  do Ubuntu ficou fora do ar). O código da Receita é baixado pelo próprio Docker e os health
  checks usam o bash da imagem.

## [0.5.0] — 2026-11-30

### Alterado
- Telas mais enxutas: topo numa linha (Hub RTC, abas e botão de tema), exemplos numa lista
  suspensa ao lado de "Operação", itens numerados automaticamente e campos opcionais recolhidos
  com resumo do que está preenchido. Melhorias para celular.

### Adicionado
- Tema claro/escuro, lembrado no navegador (sem escolha, segue o do sistema).

## [0.4.0] — 2026-11-30

### Adicionado
- Simples Nacional: **NFS-e** (tipo 91), com o regime do prestador e o ISS por item (tributação,
  retenção e benefício municipal). Com IBS e CBS pelo regime regular, as alíquotas efetivas são dispensadas.
- Valores **pendentes/suspensos** quando a opção pelo Simples está pendente
  (`cbs_pendente`/`ibs_pendente` por item e `totais_pendentes`), também na tela.
- Quatro exemplos prontos de NFS-e na tela.

## [0.3.0] — 2026-11-27

### Adicionado
- **Simples Nacional**: cálculo de CBS e IBS para NF-e, NFC-e e CT-e (CRT 1 ou 2), por API
  (`POST /api/calculos/simples-nacional`, `GET /api/atividades-simples`) e pela tela `simples.html`.
- Alíquotas efetivas por anexo, atividade escolhida numa lista do motor e itens recusados
  mostrados com a mensagem do motor, sem derrubar os demais.
- Navegação entre as telas do Regime Regular e do Simples Nacional.

### Alterado
- Erros dos motores passam a mostrar o detalhe de cada recusa.

## [0.2.0] — 2026-11-27

### Adicionado
- Alíquotas nominais de CBS e IBS para fatos geradores a partir de 01/01/2027, com aviso de simulação.
- **Imposto Seletivo** por item (ad valorem e ad rem); o motor passa a calcular a base de CBS e IBS.
- **NBS** por item e **tipo de documento** (NF-e, NFC-e, CT-e); recusas do motor chegam com a mensagem dele.

## [0.1.0] — 2026-11-27

### Adicionado
- **Cálculo do Regime Regular** (CBS, IBS e Imposto Seletivo) pelo motor oficial, por API e por tela.
- Listas de CST e classificação tributária vindas do motor, resultado com alíquota efetiva e
  memória de cálculo, e exemplos prontos (integral, medicamento, bares e restaurantes, isenção,
  imunidade, obras e bens imóveis, oficina automotiva).
- Tela publicada no GitHub Pages, com o Hub publicado pelo Tailscale Funnel como servidor padrão.
- Município padrão: Rio de Janeiro (RJ).
- Licença MIT.

## [0.0.1] — 2026-11-26

### Adicionado
- Estrutura inicial: Python/FastAPI com arquitetura hexagonal, motores oficiais no Docker
  (Regime Regular e Simples Nacional), CI e registros de decisão (ADR).
