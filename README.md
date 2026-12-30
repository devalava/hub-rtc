# Hub RTC

Ferramenta interna que reúne, num só lugar, as três ferramentas oficiais da Receita
Federal para a Reforma Tributária do Consumo (CBS, IBS e Imposto Seletivo, LC 214/2025):

| Motor | Versão | Porta | Repositório |
| --- | --- | --- | --- |
| Calculadora Regime Regular | 1.7.3 | 8081 | [calculadora-rtc-regime-regular](https://github.com/ReceitaFederal/calculadora-rtc-regime-regular) |
| Calculadora Simples Nacional | 1.0.2 | 8082 | [calculadora-rtc-simples-nacional](https://github.com/ReceitaFederal/calculadora-rtc-simples-nacional) |
| Gerador de DANFSe | 1.0.0 | 8083 | [calculadora-rtc-gerador-danfse](https://github.com/ReceitaFederal/calculadora-rtc-gerador-danfse) |

> Os resultados são simulações feitas com os motores oficiais. Não substituem a
> emissão nem a autorização de documentos fiscais.

## O que funciona hoje

**Cálculo do Regime Regular** (CBS, IBS estadual e municipal, Imposto Seletivo) pelo motor
oficial, por API e por tela web (`regime-regular.html`):

- Listas de seleção de CST e classificação tributária, vindas do motor para a data informada.
- Resultado por item e em total, com a alíquota efetiva (já com a redução) e a memória de
  cálculo do motor.
- Exemplos prontos: tributação integral, medicamento (redução de 60%), bares e restaurantes
  (40%), profissão regulamentada (30%), serviços de construção civil, cessão de mão de obra para
  construção civil e operações com bens imóveis (50%), isenção, imunidade, oficina automotiva,
  operações em 2027 e vários itens. Cada exemplo configura documento, NBS/NCM e alíquotas, calcula
  na hora e fica indicado na lista ("Exemplo selecionado: …").
- Fatos geradores a partir de 01/01/2027: a tela preenche as alíquotas nominais (CBS 10,4% e IBS
  0,05% + 0,05% em 2027 e 2028; estimativas de 2029 em diante), que podem ser trocadas, e avisa que
  o cálculo usa os valores dos campos. O seletor de ano do cabeçalho (2026 a 2033) troca o ano da data; de 2029 em diante as alíquotas são estimativas.
- Imposto Seletivo por item (ad valorem e ad rem), a partir de 2027: com ele, o motor calcula a
  base de CBS e IBS (base do IS + imposto) e a tela deixa de pedir essa base.
- NBS por item (serviços) e tipo de documento (NF-e, NFC-e, CT-e, NFS-e) opcionais. Com tipo de documento,
  o motor confere se NCM ou NBS são permitidos para a classificação (ex.: NF-e com a classificação
  000001 não aceita NBS) e a tela mostra a mensagem dele.
- Erros do motor traduzidos: 422 para recusa (ex.: CST inexistente), 503 para motor fora do ar.
- Botão **Baixar CSV** no resultado: planilha com o cabeçalho da operação, um item por linha
  (CST, classificação, NCM, NBS, base, alíquotas e tributos) e o total. Separador `;` e vírgula
  decimal, para abrir direto no Excel em português.

**Histórico de cálculos** pela API e pela tela `historico.html` (aba "Histórico"):

- Todo cálculo (Regime Regular, Simples Nacional, lote e Apuração IBS/CBS) é guardado com quem fez, quando, o pedido,
  a resposta e a versão do motor oficial (e da base dele) naquele momento.
- Cada pessoa vê o próprio histórico; o administrador vê o de todos. Dá para filtrar por tipo (e,
  para administradores, por usuário) e ir abrindo os mais antigos.
- "Recalcular agora" refaz o pedido no motor e compara com o resultado guardado: serve para auditar
  e para ver o efeito de uma atualização do motor.
- A Apuração guarda também o nome e o CNPJ da empresa (campos da tela): o resumo da lista mostra a
  empresa e o IBS/CBS a recolher do ano do meio. "Abrir na Apuração" devolve o pedido guardado à
  tela, para ajustar e apurar de novo.
- Os dados ficam em `historico.sqlite3`, no volume `hub-dados` (guarde esse volume nos backups).
  Não há limpeza automática: o arquivo cresce com o uso (um lote de 2.000 linhas ocupa algumas
  centenas de KB, comprimido).

**Consulta de códigos** pela API e pela tela `consulta.html` (aba "Consulta"), com os dados abertos do
motor do Regime Regular:

- NCM (4 a 8 dígitos): descrição e se o Imposto Seletivo incide. NBS (9 dígitos): descrição e as
  classificações tributárias que o motor aceita nela.
- Busca de classificação por descrição, CST ou cClassTrib, com o tratamento tributário e as reduções.
- O motor oficial não relaciona NCM a classificação tributária: o Hub não sugere a classificação de
  uma NCM, só mostra o que o motor informa.

**Cálculo em lote do Regime Regular** pela API e pela tela `lote.html` (aba "Planilha"):

- Planilha CSV, uma linha por item, com as colunas do simulador do Conta Azul: Data, UF, Município
  (IBGE), CST, Classificação (cClassTrib), Preço e Quantidade (ou Base); opcionais Referência, NCM,
  NBS, tipo de documento e alíquotas nominais. [Modelo para baixar](src/hub_rtc/entrada/web/modelo-lote.csv).
- Aceita o CSV do Excel em português (`;`, vírgula decimal, ANSI ou UTF-8, data `DD/MM/AAAA`) e
  restaura os zeros à esquerda que o Excel apaga.
- Cada linha é uma operação própria, calculada em paralelo: o erro de uma linha (CST inexistente,
  campo inválido) aparece só nela. Se o motor sair do ar, o lote inteiro falha com 503.
- Resultado na tela e em CSV (`Baixar resultado`), com totais. Limites: 2.000 linhas e 2 MB.
- Ainda fora do lote: Imposto Seletivo e várias linhas na mesma operação (cada linha é um item avulso).

**DANFSe** (PDF da NFS-e) pelo gerador oficial, por API e por tela web (`danfse.html`):

- Escolha o arquivo `.xml` da NFS-e já emitida ou cole o conteúdo; o Hub o envia ao gerador sem
  alterar (a codificação original é preservada).
- Situação impressa (válida, substituída ou cancelada) e canhoto opcional.
- Prévia do PDF na tela, com botões para abrir em outra aba e baixar (`danfse-<número>.pdf`).
- "Carregar exemplo": uma NFS-e fictícia de homologação, para testar sem uma nota real.
- A recusa do gerador (XML inválido, nota sem `Id`) chega como 422 com a mensagem dele.

**Cálculo do Simples Nacional** (CBS e IBS) pelo motor oficial, por API e por tela web
(`simples.html`, com navegação entre as duas telas):

- NF-e, NFC-e e CT-e, com CRT 1 (Simples) ou 2 (excesso de sublimite, sem IBS).
- NFS-e (tipo 91), que não tem CRT: no lugar dele vai o regime do prestador (`regime_nfse`:
  ME/EPP ou opção pendente, e como apura IBS/CBS e tributos federais/ISS). Um único serviço por
  nota, com tributação, retenção e benefício municipal do ISS (`iss`). Retenção, imunidade,
  exportação ou isenção municipal fazem o motor usar o par sem redistribuição do ISS. Com IBS e
  CBS pelo regime regular, as alíquotas efetivas são dispensadas e o motor não calcula o item.
- Opção pelo Simples pendente: o motor zera o valor devido e calcula o pendente/suspenso, que o
  Hub devolve em `cbs_pendente`/`ibs_pendente` por item e em `totais_pendentes`.
- Alíquotas efetivas do período informadas por anexo (I a V, com o par sem redistribuição do
  ISS nos anexos III a V), fator "r" e impedimento pelo sublimite. Cada exemplo pronto traz as
  alíquotas do seu cenário (anexo e faixa de receita), mostradas no resumo do bloco.
- Atividade do Simples Nacional escolhida numa lista vinda do motor, filtrada pelo tipo de documento.
- Item que o motor não consegue calcular (atividade inexistente, alíquota do anexo ausente,
  classificação incompatível) aparece com a mensagem dele, sem derrubar os demais itens.
- Mostra o regime de apuração, os avisos e a memória de cálculo. O cálculo vale a partir de 2027.

**Comparativo regime atual x reforma** do optante do Simples, por API e pela tela
`comparativo.html` (aba "Comparar Simples"):

- Um mês da empresa: receita dos últimos 12 meses, receitas do mês por anexo (com a classificação
  que teriam no regime regular), compras e serviços tomados do mês (de fornecedor do regime regular
  ou do Simples, com descrição e a marcação "uso ou consumo pessoal", que não dá crédito) e
  ISS/ICMS pago fora do DAS (ex.: ISS fixo).
- O DAS de hoje sai das tabelas da LC 123 (faixa, alíquota efetiva, partilha por tributo e teto de
  5% do ISS); o de 2027 em diante, das tabelas da LC 214 (Anexos XVIII a XXII), conferidas por testes.
- Três cenários em 2027/2028 e em 2033: **hoje**, **reforma com tudo no Simples** (a CBS ocupa a
  parte de PIS e Cofins; em 2033 o IBS ocupa a de ICMS e ISS, e o ISS fixo acaba) e **reforma com
  IBS e CBS por fora** (LC 214, art. 41, § 3º: débito e crédito pelo motor oficial do Regime Regular,
  crédito de fornecedor do Simples limitado ao que ele pagou no DAS).
- Total, diferença em R$ e % e o cenário de menor custo no mês; DAS por tributo; débito, crédito,
  valor a recolher e saldo credor de CBS e IBS. Botão **Imprimir** para guardar como relatório.
- Alíquotas editáveis: as de 2027 são as oficiais; as de 2029 e 2033 são estimativas.

**Consulta de CNPJ** na aba Apuração e `GET /api/empresas/{cnpj}`: nome, UF, município, atividade,
situação e o regime informado à Receita (Simples, MEI, Presumido, Real ou "não informado"), pela
[BrasilAPI](https://brasilapi.com.br). **Só o CNPJ digitado sai do Hub** (dado público da Receita).
O regime de Presumido e Real vem da última escrituração entregue, então pode estar desatualizado ou
faltar: a tela só sugere e o usuário confirma. Aceita o CNPJ alfanumérico de 2026. Para trocar o
endereço da BrasilAPI (por exemplo, um espelho interno), use `URL_BRASILAPI`.

**Importar XML na Apuração** (`POST /api/documentos/xml`): NF-e (modelo 55) e NFS-e nacional, uma ou
várias de uma vez. Pelo CNPJ da empresa, o Hub decide se a nota é serviço prestado, venda, compra ou
serviço tomado; o valor, a classificação (`cClassTrib`, quando a nota traz) e o fornecedor do Simples
(CRT ou `opSimpNac`) vêm do próprio XML. Itens de uma NF-e são somados por classificação, notas
repetidas são ignoradas e NF-e de devolução, não autorizada ou NFS-e de layout municipal são
recusadas com a explicação. A NFS-e de prefeitura no padrão ABRASF (1.x e 2.x) também é lida, e o
XML pode trazer várias notas (as canceladas e as de terceiros ficam como ignoradas); como o ABRASF
não traz a classificação do IBS e da CBS, a nota entra como 000001, com aviso. O XML não é guardado.

**Apuração do mês de IBS e CBS por lançamentos**, por API e pela tela `apuracao.html` (aba
"Apuração"), para empresa do Lucro Presumido ou Real e para o optante do Simples que recolhe IBS e
CBS por fora:

- Cada evento do mês é um lançamento: **serviço prestado ou venda** (nota emitida, gera débito),
  **serviço tomado** (advogado, contador, oficina, médico… gera crédito) ou **compra** (mercadoria,
  bem ou nota fiscal-fatura, como cartão de benefícios; gera crédito), com descrição e valor.
- A redução de alíquota é de quem presta: o prestado usa a classificação dele (ex.: 200052,
  profissões intelectuais, 30%) e o tomado entra com tributação integral (000001), a menos que a nota
  do fornecedor tenha vindo com redução. Crédito de fornecedor do Simples: só o que ele pagou no DAS.
  Gasto de uso ou consumo pessoal pode ser marcado "sem crédito" (LC 214, art. 57).
- Débito e crédito pelo motor oficial do Regime Regular, um ou mais anos (2027 em diante, com as
  alíquotas informadas): débito, crédito de fornecedor regular e do Simples, valor a recolher e saldo
  credor de CBS e IBS, e o efeito de cada lançamento. Botão **Imprimir** para guardar como relatório.
- **Hoje × reforma** (opcional): com o regime de hoje (Lucro Presumido ou Real), ISS (alíquota ou
  fixo do mês) e ICMS efetivo, cada ano compara os tributos de hoje com os da reforma. PIS e Cofins:
  cumulativos no Presumido (0,65% + 3%), não cumulativos no Real (1,65% + 7,6%, menos o crédito das
  entradas). Na reforma, PIS e Cofins dão lugar à CBS em 2027 e o ISS e o ICMS caem um décimo por ano
  de 2029 a 2032 (acabam em 2033). Prestado marcado "venda de mercadoria" paga ICMS hoje, não ISS.

### API do Hub

| Rota | O que faz |
| --- | --- |
| `POST /api/calculos/regime-regular` | Calcula os tributos de uma operação |
| `POST /api/calculos/regime-regular/csv` | Mesmo cálculo, como planilha CSV para baixar |
| `POST /api/calculos/regime-regular/lote` | Recebe uma planilha CSV (várias linhas) e devolve cada linha calculada ou com o erro dela |
| `GET /api/historico?tipo=&usuario=&antes_do_id=&limite=` | Lista os cálculos guardados (os seus; todos, para administradores) |
| `GET /api/historico/{id}` | Um cálculo: pedido, resposta e versão do motor da época |
| `GET /api/consulta/ncm?codigo=&data=` | Descrição da NCM e se o Imposto Seletivo incide |
| `GET /api/consulta/nbs?codigo=&data=` | Descrição da NBS e as classificações que o motor aceita nela |
| `GET /api/consulta/classificacao?codigo=&data=` | Tratamento tributário e reduções de uma classificação |
| `POST /api/danfse?situacao=0&canhoto=true` | Recebe o XML da NFS-e (`application/xml`) e devolve o DANFSe em PDF |
| `GET /api/situacoes-tributarias?data=AAAA-MM-DD` | Lista CSTs e classificações vigentes na data |
| `POST /api/calculos/simples-nacional` | Calcula CBS e IBS de uma operação do Simples Nacional |
| `GET /api/atividades-simples?data=AAAA-MM-DD` | Lista as atividades do Simples Nacional vigentes na data |
| `POST /api/comparativos/simples-reforma` | Compara um mês do optante do Simples: hoje x reforma (tudo no Simples ou IBS e CBS por fora), em 2027/2028 e 2033+ |
| `POST /api/apuracoes/ibs-cbs` | Apura IBS e CBS do mês por lançamentos: débito dos serviços prestados menos crédito dos tomados e compras |
| `POST /api/entrar` | Entra com usuário e senha e devolve o token da sessão |
| `GET /api/estimativa-ibs`, `PUT /api/admin/estimativa-ibs` | Lê e escolhe (administrador) o IBS estimado de 2029 em diante: 17,7 ou 18,7 |
| `GET /api/eu` | Diz quem está logado e se é administrador |
| `POST /api/eu/senha` | Troca a própria senha (pede a atual) |
| `/api/admin/usuarios` | Lista, cria, troca senha, muda papel e remove usuários (só administrador, só pelo próprio Hub) |
| `GET /api/saude` | Confere se o Hub está no ar e informa a versão e a data do build (aberta) |

Todas as rotas, menos `/api/saude` e `/api/entrar`, exigem o cabeçalho
`Authorization: Bearer <token>`. A documentação interativa (`/docs`) fica desligada; para ligar, `HUB_RTC_DOCS=1` no `.env`. Valores monetários e alíquotas saem
como texto, para não perder casas decimais.

### Versão e histórico

A versão e a data do build aparecem no rodapé das telas e em `/api/saude`. No GitHub Pages o
rodapé mostra também a versão da tela e avisa se ela difere da do Hub (tela em cache ou Hub
sem rebuild). Tudo o que muda está no [CHANGELOG](CHANGELOG.md).

### Roteiro

Fases e pendências em [docs/roadmap.md](docs/roadmap.md).

### Limitações conhecidas

- Regime Regular: o tipo de documento da tela lista só NF-e, NFC-e, CT-e e NFS-e (os demais ficam para depois). O CST e a
  classificação do Imposto Seletivo são digitados (padrão 000 / 000001), sem lista de seleção.
- Diferimento (CST 510 e 515): testado no motor oficial 1.7.3; o tributo sai zerado e a tela
  mostra o valor diferido, mas o CSV, o lote e o comparativo ainda não. Monofasia (620), transferência de crédito (800) e crédito
  presumido da ZFM (810): o próprio motor recusa como ainda não implementados. O crédito
  presumido da operação não foi testado (o motor não tem campo para informá-lo), nem a compra
  governamental.
- Login: não há cadastro pela própria pessoa nem recuperação por e-mail (quem administra define uma
  senha nova); a sessão dura 12 horas e não renova; não há verificação em duas etapas; quem atacar um usuário de muitos
  endereços ao mesmo tempo ainda consegue bloqueá-lo por 5 minutos. Não há limite de uso por pessoa.
- Simples Nacional: a compra governamental (`tpEnteGov`) ainda não existe. MEI e não optante
  são recusados pelo próprio motor (fora do escopo do cálculo do Simples). As alíquotas efetivas
  são digitadas pelo usuário: o Hub não as calcula a partir da receita acumulada.
- Comparativo: IPI mantido como hoje; não fica no histórico. Não foi conferida a LC 242/2026.
- Importar XML: NFS-e no layout nacional ou ABRASF (layouts próprios de prefeitura, como o de São
  Paulo, não são lidos); a NFS-e ABRASF não traz `cClassTrib`, então entra como 000001; o valor da
  NF-e é produto + frete + seguro + outras despesas − desconto de cada item, sem separar IPI e ICMS; NF-e de
  devolução não é lida (lance à mão); só `cClassTrib` indica a redução (sem ele, 000001).
- Apuração: IRPJ e CSLL fora (não mudam com a reforma); no Lucro Real, todo tomado e compra com
  crédito dá crédito de PIS e Cofins (sem as regras de insumo); o ICMS de hoje é uma alíquota efetiva
  informada, não apurado nota a nota; lançamentos digitados na tela (até 500), sem importação de
  planilha; cada apuração fica no histórico (sem agrupar por empresa nem competência ainda).
- DANFSe: o Hub não emite nem autoriza a NFS-e. Ele só desenha o PDF a partir do XML de uma nota já
  emitida (o gerador exige o XML completo, com a raiz `NFSe`). O limite do XML é 5 MB.

## Acesso (login e usuários)

O Hub só responde a quem entrou. Cada pessoa tem o seu usuário e senha (de 10 a 24
caracteres). Há dois papéis: **administrador** (gerencia usuários) e **usuário comum** (só calcula).

**Pela tela:** o administrador entra no Hub (`http://localhost:8000` ou o endereço do Funnel) e
abre a aba **Usuários**: ali cria usuários, troca senhas, muda o papel e remove. Essa tela
**só existe no Hub**, não no GitHub Pages, e a API de administração recusa pedidos vindos de
outro site. Ninguém remove o próprio usuário, e o último administrador não pode ser removido
nem rebaixado.

**Pelo terminal** (serve para criar o primeiro administrador, ou se alguém perder o acesso),
com o Hub no ar:

```bash
docker compose exec hub python -m hub_rtc.gerir_usuarios criar maria   # pede a senha duas vezes
docker compose exec hub python -m hub_rtc.gerir_usuarios criar chefe --admin   # já como administrador
docker compose exec hub python -m hub_rtc.gerir_usuarios admin maria   # vira administrador (comum: volta ao normal)
docker compose exec hub python -m hub_rtc.gerir_usuarios senha maria   # troca a senha
docker compose exec hub python -m hub_rtc.gerir_usuarios desbloquear maria   # libera quem errou a senha
docker compose exec hub python -m hub_rtc.gerir_usuarios remover maria # tira o acesso na hora
docker compose exec hub python -m hub_rtc.gerir_usuarios listar
```

Os usuários (senhas só em hash) e o segredo que assina as sessões ficam no volume `hub-dados`,
que sobrevive a `docker compose up --build`. **Apagar esse volume** (`docker compose down -v`)
apaga os usuários e desconecta todo mundo. Quem entra recebe uma sessão de 12 horas
(`HUB_RTC_VALIDADE_SESSAO_HORAS` no `.env`); depois disso é só entrar de novo.

**Minha senha:** clicando no nome de usuário, no topo, e depois em **Minha conta**, cada pessoa troca a própria senha.
Trocar a senha (por qualquer caminho) encerra as sessões abertas daquele usuário. Quem esqueceu
pede ao administrador uma senha nova.

**Senha errada:** 5 erros em 15 minutos, do mesmo endereço, bloqueiam aquele nome **para aquele
endereço** por 5 minutos; quem entra de outro lugar não é afetado. Há mais dois limites: 20 erros de
um endereço (em qualquer nome) bloqueiam o endereço, e 30 erros num nome, somando todos os
endereços, bloqueiam o nome. O bloqueio vale mesmo com a senha certa e mesmo que o Hub reinicie.
O endereço é o último do `X-Forwarded-For`, o que o proxy acrescenta. No acesso direto (sem proxy)
não há endereço confiável: valem os 5 erros por nome, sem o limite por endereço.

**Sair:** encerra a sessão no servidor (guardada em `sessoes_encerradas.json` até vencer). Para liberar antes, troque a senha (na tela **Usuários** ou pelo
comando) ou rode `gerir_usuarios desbloquear NOME`. Falha interna do Hub não conta como erro.
Mais de 5 logins certos do mesmo usuário ao mesmo tempo podem ser recusados por um instante.

A contagem fica em `tentativas.sqlite3`, no mesmo volume, sem senhas nem nomes (só um código
derivado do nome), com no máximo 30.000 falhas e 10.000 bloqueios (passando disso, saem os mais
antigos). O prazo usa o relógio do servidor: acertar o relógio em mais de alguns minutos pode
liberar um bloqueio antes da hora.

- Arquivo apagado com o Hub no ar: é recriado.
- Arquivo estragado ou com outro formato: é guardado com o final `.corrompido` e a contagem
  recomeça, com aviso no log.
- Disco cheio, arquivo travado ou sem permissão: o login continua e a contagem passa para a
  memória, com aviso no log. Nesse período ela se perde se o Hub reiniciar, o que já estava no
  disco pode não ser visto (até 5 tentativas a mais) e um bloqueio feito na memória não sai pelo
  comando `desbloquear`, só trocando a senha pela tela, reiniciando ou esperando.

O Hub confere no máximo 4 senhas ao mesmo tempo; as outras esperam na fila, para uma rajada de
logins não derrubar o container por falta de memória.

## Telas: menu, tema e Configurações

As telas são HTML, CSS e JavaScript puros, sem framework e sem passo de compilação, em
`src/hub_rtc/entrada/web/`. Cada tela é um `.html`; o que é comum a todas fica em dois arquivos:

| Arquivo | O que tem |
| --- | --- |
| `comum.js` | menu, barra do topo, tema, brilho do mouse, avatar, sessão e pedidos ao servidor |
| `estilo.css` | cores (no começo, `:root` para o claro e `[data-theme=dark]` para o escuro), menu, blocos, tabelas, celular e impressão |

A versão que roda no Docker é copiada na construção da imagem: depois de mexer, rode
`docker compose up -d --build --no-deps --wait hub` e recarregue com Ctrl+F5.

**Início.** `index.html` é a primeira tela depois de entrar (e para onde a logo leva). Os blocos
Calcular, Empresas e Ferramentas saem da constante `MENU`, com o `resumo` de cada grupo.

**Menu.** A lista de itens é a constante `MENU`, em `comum.js`: cada grupo tem `nome`, `resumo` e `itens`,
e cada item tem `pagina` (o arquivo), `nome` e `desenho` (o ícone, um caminho SVG numa área de
24 por 24). Para incluir uma tela, crie o `.html` (copie uma simples, como `consulta.html`) e
acrescente o item. "Início", "Usuários" e "Configurações" são montados à parte, em `montarCabecalho`.
O menu pode ficar lateral, recolhido (só ícones) ou no topo: escolhe-se em Configurações
(chave `hubMenu`, atributo `data-menu` na página; a linha `<script>` do `<head>` o aplica).
Até 760 px de largura o menu vira o botão **Menu** (`prepararMenuDoCelular`; no `estilo.css`,
`@media screen and (max-width: 760px)`).

**Tema.** O clique no botão do topo alterna claro e escuro; o mouse em cima (ou a seta para
baixo) abre Claro, Escuro e Automático; no toque, o toque abre as opções. Está em
`prepararTema`, em `comum.js`. A escolha fica no navegador (`localStorage`, chave `hubTema`) e o
resultado vai no atributo `data-theme` da página. A linha `<script>` no começo de cada `.html`
aplica o tema antes de a tela aparecer: ao criar uma tela, copie-a junto. A velocidade da troca é
`animation-duration` em `::view-transition-old(root)`, no `estilo.css`.

**Brilho do mouse.** `prepararBrilho` (`comum.js`) e o trecho "brilho do mouse" do `estilo.css`;
a força da cor são `--brilho` e `--brilho-cartao`. Desliga em Configurações (chave `hubBrilho`).

**Configurações** (`configuracoes.html`):

- **Minha conta:** foto, cor e senha.
- **Aparência:** tema, posição do menu e brilho.
- **Padrões de cálculo:** UF e município já preenchidos nas telas que têm esses campos. Ficam só
  naquele navegador (chaves `hubUF` e `hubMunicipio`; quem aplica é `aplicarPadroes`, em
  `comum.js`). Os exemplos prontos continuam usando os valores deles.
- **Usuários:** aparece só para administrador e só no Hub (no Pages a tela não é publicada).
- **Sistema:** a versão.

O endereço antigo `conta.html` redireciona para Configurações.

## Foto de perfil, Trocar cor e animações

### Como funciona para quem usa

Em **Configurações → Minha conta → Foto**: **Enviar foto** troca o avatar pela imagem (o meio
dela, num quadrado) e **Remover** volta ao "A". Sem foto aparecem o "A" da Alava num fundo
colorido e o botão **Trocar cor ↻**, que sorteia outra cor com uma animação.

### Onde está cada parte

| O que | Arquivo | Nome no código |
| --- | --- | --- |
| Desenho do avatar (foto ou "A" e cor) | `web/comum.js` | `avatarDe`, `DESENHO_DO_A` |
| "A" em 3D (sombras e beira) | `web/comum.js` | `letraDoAvatar` |
| Cores de fundo | `web/comum.js` | `PALETA_DO_AVATAR`, `CORES_DO_AVATAR`, `fundoDoAvatar` |
| Leitura do perfil e da foto | `web/comum.js` | `carregarPerfil`, `publicarPerfil` |
| Botões, redução da foto e a voltinha do ↻ | `web/configuracoes.html` | `desenharFoto`, `reduzir`, `botaoDeCor` |
| Animações | `web/configuracoes.html` | `revela`, `pixela`, `EFEITOS`, `trocaAnimada` |
| Estilo | `web/estilo.css` | `.avatar`, `.linha-foto`, `.av-troca`, `.av-pixels`, `.giro` |
| Rotas | `entrada/api_perfil.py` | `criar_roteador_perfil` |
| Sorteio da cor e tipos de imagem aceitos | `dominio/perfil.py` | `sortear_cor`, `tipo_da_imagem`, `TAMANHO_MAXIMO_DA_FOTO` |
| Regras de cada ação | `casos_de_uso/gerenciar_perfil.py` | `GerenciarPerfil` |
| Guarda em disco | `adaptadores/usuarios_em_arquivo.py` | `salvar_foto`, `apagar_foto`, `trocar_cor` |

Os caminhos que começam em `web/` ficam em `src/hub_rtc/entrada/`; os demais, em `src/hub_rtc/`.

Rotas do servidor (todas pedem a sessão e valem só para quem está conectado):

| Rota | O que faz |
| --- | --- |
| `GET /api/eu/perfil` | devolve `cor`, `tem_foto` e `foto_versao` |
| `GET`, `PUT`, `DELETE /api/eu/foto` | lê, troca e apaga a foto (o `PUT` recebe a imagem JPG, PNG ou WebP, até 1 MB) |
| `POST /api/eu/cor` | sorteia outra cor e devolve `{"cor": número}` |

A cor é um número de 100 a 459. A tela tira 100 e usa o resto da divisão por 16 para escolher uma
das cores de `PALETA_DO_AVATAR`: escuro, claro, azul claro, ciano, rosa-choque, vermelho vivo, verde
vibrante, lilás e as oito de `CORES_DO_AVATAR`. O "A" é sempre branco. Se o número sorteado cair na
cor que já está na tela, `botaoDeCor` pede outro (até 6 vezes). Sem cor guardada, ela sai do nome de
usuário (`CORES_DO_AVATAR`).

**Como acrescentar ou tirar uma cor:** edite `PALETA_DO_AVATAR` (ou `CORES_DO_AVATAR`, que entra no
fim dela) em `comum.js`. O tamanho da lista é calculado sozinho. Mudar o tamanho ou a ordem muda a
cor que cada pessoa já tinha escolhido.

A foto e a cor escolhida
aparecem só para a própria pessoa; no Histórico, os colegas ficam com a cor do nome.

**Onde ficam os dados:** no volume `hub-dados`, o mesmo dos usuários. A cor e o nome do arquivo da
foto vão no cadastro de cada usuário (o JSON); as imagens ficam na pasta `fotos/`, ao lado dele,
com nomes sorteados. O backup do volume leva tudo; remover o usuário apaga a foto dele.

### Como a troca de cor acontece

1. O clique gira o ↻ e pede a cor nova ao servidor.
2. `trocaAnimada` recebe o avatar antigo e o novo e sorteia um efeito de `EFEITOS`, nunca o mesmo
   da vez anterior.
3. Terminado o efeito, `publicarPerfil` redesenha o bloco **Foto** e o avatar do topo.

Os efeitos, feitos com `element.animate` (a Web Animations API, do próprio navegador):

- `revela("0 0")`: o avatar novo fica por cima do antigo e aparece dentro de um círculo que
  cresce (`clip-path`) a partir do canto de cima, à esquerda.
- `revela("100% 100%")`: o mesmo, a partir do canto de baixo, à direita.
- `revela("50% 50%")`: o mesmo, a partir do meio.
- `pixela`: 64 quadradinhos (8 × 8) da cor nova cobrem o avatar, com o "A" junto, em tempos
  sorteados; o avatar novo entra por baixo e eles somem, também sorteados, remontando o "A".

Quem pede menos movimento no sistema (`prefers-reduced-motion`) vê a cor trocar na hora.

### O "A" em 3D

Vale só para o avatar sem foto; as logos não mudam. O desenho usa um filtro SVG em
`letraDoAvatar`: duas `sombra(dx, dy, desfoque, opacidade)` (mais opacidade ou desfoque dá mais
volume) e a "beira", uma sombra por dentro (`#1d2b4a`, `flood-opacity`). Cada avatar gera um `id`
de filtro próprio.

### Como alterar uma animação

- **Velocidade:** mude `duration` (milissegundos). Em `revela` é o tempo do círculo; em `pixela`,
  `duration` é o de cada quadradinho e `delay` espalha o começo; em `botaoDeCor` é o giro do ↻.
- **Ponto de partida do círculo:** mude o texto passado a `revela`; `revela("100% 0")` é o canto
  de cima, à direita.
- **Tamanho dos quadradinhos:** em `pixela`, 64 é o total; em `.av-pixels`, os dois
  `repeat(8, 1fr)` são linhas e colunas. Os dois precisam combinar (ex.: 36 e `repeat(6, 1fr)`).

### Como criar uma animação

Em `configuracoes.html`, escreva uma função que receba o avatar antigo (`velho`) e o novo
(`novo`), anime com `element.animate(...)`, só termine quando a animação acabar
(`await ....finished`) e coloque o nome dela em `EFEITOS`. Exemplo, um esmaecimento:

```js
const esmaece = async (velho, novo) => {
  const troca = el("span", { className: "av-troca" }); // os dois no mesmo lugar
  velho.replaceWith(troca);
  troca.append(velho, novo);
  await novo.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 600 }).finished;
};

const EFEITOS = [revela("0 0"), revela("100% 100%"), revela("50% 50%"), pixela, esmaece];
```

### Como tirar uma animação

Apague o nome dela da lista `EFEITOS` (e a função, se mais ninguém usar). Deixe pelo menos
**duas**: com uma só, a regra de não repetir trava a página.

### Como testar

Entre no sistema, abra **Configurações** e clique em **Trocar cor** algumas vezes. Para ver um
efeito só, deixe na lista duas cópias dele (`[pixela, pixela]`) enquanto experimenta. Confira
também o console do navegador (F12) e volte a lista ao normal. Depois rode os testes (seção
Desenvolvimento).

## Subir o Hub e os motores

Requisito: Docker com Compose. Java, Maven e Go **não** são necessários.

```bash
cp .env.example .env
docker compose up -d --build --wait
```

O primeiro build leva alguns minutos (baixa dependências e gera o banco).
Com tudo no ar, a tela e a API do Hub ficam em <http://localhost:8000>
(a documentação em `/docs` só com `HUB_RTC_DOCS=1`). Swagger de cada motor:

- Regime Regular: <http://localhost:8081/api/swagger-ui.html>
- Simples Nacional: <http://localhost:8082/api/swagger-ui.html>
- Gerador de DANFSe: <http://localhost:8083/api/swagger-ui/index.html>

Para atualizar um motor, troque a versão no `.env` e rode
`docker compose up -d --build` (ver [ADR003](docs/adr/ADR003-versoes-fixadas-e-banco-gerado-em-conteiner.md)).

## Tela de testes no GitHub Pages

O Pages só serve arquivos estáticos: ele hospeda a **tela**, não a API nem os motores.
Para o funcionário testar:

1. No servidor Docker da empresa, no `.env`, defina
   `HUB_RTC_ORIGENS_PERMITIDAS=https://<usuario>.github.io` e rode `docker compose up -d --build`.
   O Hub precisa estar acessível a quem vai testar (endereço HTTPS público ou VPN).
2. No GitHub: *Settings → Pages → Source: GitHub Actions*. O workflow
   [pages.yml](.github/workflows/pages.yml) publica a tela a cada mudança em `src/hub_rtc/entrada/web/`.
3. O funcionário abre `https://<usuario>.github.io/<repositorio>/`, informa o endereço do
   Hub uma vez, no campo "Servidor da API" (fica lembrado no navegador). Trocar o endereço encerra a sessão.

Endereço atual dos testes: tela em <https://mauricioscc.github.io/hub-rtc/>, Hub no
endereço gravado em `HUB_PADRAO` (`src/hub_rtc/entrada/web/comum.js`), publicado pelo Tailscale
Funnel a partir do PC do desenvolvedor (`tailscale funnel --bg 8000`; para desligar: `tailscale funnel --https=443 off`).
O Hub só responde enquanto esse PC e o Docker estiverem ligados.
Atenção: em computadores que fazem parte da rede Tailscale do desenvolvedor, o nome do Hub
resolve para um IP da rede privada e o navegador bloqueia a chamada vinda do Pages
(`LocalNetworkAccessPermissionDenied`). Nesses computadores use <http://localhost:8000>.
Quem está fora dessa rede (o caso do funcionário) não é afetado.

Sem Pages, basta abrir o endereço do próprio Hub: ele serve a mesma tela.

## Desenvolvimento

```bash
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"   # Linux: .venv/bin/pip

pytest              # testes de unidade (rápidos, sem Docker)
HUB_RTC_USUARIO=nome HUB_RTC_SENHA=senha pytest -m fumaca   # motores no ar (Docker local); use um usuário só de teste
ruff check . && ruff format --check .
mypy src tests
lint-imports        # garante que as camadas não se misturam
```

Para testar o servidor Docker da empresa em vez do local:
`HUB_RTC_HOST=<endereco-do-servidor> pytest -m fumaca`.

Ao mudar o Hub: suba a versão em `pyproject.toml` e descreva a mudança no topo do
[CHANGELOG](CHANGELOG.md), no mesmo commit (um teste confere que as duas batem).

## Arquitetura

```
src/hub_rtc/
  dominio/        entidades e regras, sem I/O
  portas/         interfaces (Protocol) que os casos de uso exigem
  casos_de_uso/   um caso de uso por arquivo
  adaptadores/    clientes HTTP dos motores (Regime Regular e Simples Nacional)
  entrada/        rotas FastAPI e tela web
  composicao.py   único ponto que liga portas a adaptadores
```

Dependências só apontam para dentro (camadas de baixo não conhecem as de cima).
Decisões registradas em [docs/adr](docs/adr).

## Licença

Uso interno da Alava; todos os direitos reservados. Os motores da Receita Federal usados pelo Hub são projetos separados,
compilados das tags oficiais sem alteração (ver [ADR001](docs/adr/ADR001-nao-fazer-fork-dos-motores.md)),
e seguem as licenças dos seus próprios repositórios.
