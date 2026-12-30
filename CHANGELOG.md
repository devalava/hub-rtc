# Histórico de mudanças

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

Tudo o que muda no Hub RTC entra aqui, no mesmo commit da mudança. A versão atual também
aparece no rodapé das telas e em `GET /api/saude`.

Como registrar: suba a versão em `pyproject.toml` (novidade = 0.X.0; só correção = 0.X.Y),
escreva o que mudou **para quem usa** no topo deste arquivo e atualize o README se o
comportamento descrito lá mudou. Um teste confere que a versão do `pyproject.toml` é a mesma
da primeira entrada abaixo.

As versões 0.0.1 a 0.6.0 foram numeradas depois, em 01/12/2026, a partir do histórico do git.

## [0.33.0] — 2026-12-30

### Novidades

- Em **Configurações**, o administrador escolhe o IBS cheio estimado de 2029 em diante: **17,7%** (padrão, estimativa de 2024) ou **18,7%** (atualizada, Resolução CGIBS 14/2026). Vale para todos; as telas dizem qual está em uso. A CBS estimada continua em 10,5%.

## [0.32.1] — 2026-12-30

### Mudado

- As telas dizem em que as estimativas de 2029 a 2033 se baseiam e avisam que há uma estimativa mais nova do IBS (18,7%, Resolução CGIBS 14/2026). As alíquotas usadas não mudaram.

## [0.32.0] — 2026-12-30

### Mudado

- O seletor de ano do cabeçalho vai até 2033. De 2029 em diante aparece como **estimativa**, porque as alíquotas ainda não foram fixadas.

## [0.31.0] — 2026-12-30

### Adicionado

- Tela **Início**, com os blocos Calcular, Empresas e Ferramentas; é para onde se vai depois de entrar e ao clicar na logo. Sob o mouse, cada item abre um resumo do que dá para fazer nele. O Regime Regular passou para `regime-regular.html`.
- O menu pode ficar lateral, recolhido (só ícones) ou no topo: **Configurações → Aparência**.
- No menu recolhido, o botão sob o mouse estica e mostra o nome; no menu do topo, os grupos abrem só de passar o mouse.
- No login, **Mostrar senha**, um resumo do sistema e uma transição de entrada.

### Mudado

- Visual no padrão dos sistemas Alava: fundo neutro, moldura neon sob o mouse e pulso do brilho ao clicar no fundo.
- **Minha conta** e **Sair** ficam no botão com a sua foto e o seu nome.

## [0.30.0] — 2026-12-30

### Adicionado

- No Regime Regular, o **valor diferido** (CST 510 e 515) aparece na tela: por item, no total e no destaque do resultado. Ele não entra no total a recolher. A exportação em CSV, o lote e o comparativo ainda não o mostram.

## [0.29.0] — 2026-12-29

### Segurança

- Pelo endereço publicado (através de um proxy), quem erra a senha de outra pessoa de fora já não a bloqueia: os 5 erros contam por usuário **e endereço de onde vêm**, com mais um limite de 20 erros por endereço e de 30 por usuário somando todos. No acesso direto pela rede local nada muda: 5 erros bloqueiam o nome.
- **Sair** agora encerra a sessão também no servidor: uma cópia do acesso deixa de valer na hora, mesmo antes das 12 horas.

## [0.28.3] — 2026-12-28

### Adicionado

- Legenda abaixo de UF e município, nas telas de cálculo, dizendo qual local está sendo usado e onde mudar o padrão.

## [0.28.2] — 2026-12-28

### Removido

- Licença MIT do repositório: o código passa a ser de uso interno da Alava. Os motores da Receita Federal seguem com as licenças deles.

## [0.28.1] — 2026-12-28

### Ajustes

- Ícone da aba com o "A" da Alava em todas as telas.

## [0.28.0] — 2026-12-28

### Alterado

- Sem foto, o "A" do avatar ganha um 3D suave (sombras e borda arredondada).
- Na animação de pixels da **Trocar cor ↻**, o "A" também se desmancha e se remonta.
- **Trocar cor ↻** passa a sortear entre 16 cores, com fundo escuro, claro e tons mais vivos (azul
  claro, ciano, rosa-choque, vermelho, verde e lilás). Quem já tinha cor escolhida pode ver outra.

## [0.27.0] — 2026-12-28

### Adicionado

- Foto de perfil em **Configurações**: enviar, remover e, sem foto, o "A" da Alava em fundo colorido.
- **Trocar cor ↻**, com quatro animações sorteadas, desligadas para quem reduz animações no sistema.
- Tutorial no README: menu, tema, Configurações, foto de perfil e como alterar ou criar animações.

### Alterado

- Visual novo em todas as telas, no padrão dos outros sistemas da Alava: paleta azul-marinho e
  azul, cartões arredondados e tela de entrada centralizada.
- O menu passa para a lateral, com ícones e grupos (Calcular, Empresa e Ferramentas). No celular
  um botão **Menu** abre a lista inteira.
- Na barra de cima ficam o tema, o seu usuário (clique para trocar a senha) e o Sair.
- O botão de tema: clique troca entre claro e escuro, com transição suave; com o mouse em cima
  (ou seta para baixo) abre **Claro**, **Escuro** e **Automático** (segue o computador). No
  celular, o toque abre essas opções.
- Com o mouse, um brilho azul bem leve acompanha o cursor no fundo e passa para dentro do bloco
  em que ele está; no Histórico, a linha acende na cor do tipo. Não aparece no toque, na impressão
  nem com "reduzir movimento" ligado.

### Adicionado

- Tela **Configurações** (no menu): trocar a senha, escolher o tema, ligar ou desligar o brilho do
  mouse, guardar UF e município padrão neste navegador, ver a versão e, para administradores, abrir
  Usuários. O link antigo de "Minha conta" leva para ela.
- Histórico: busca no que já está carregado na lista, número do cálculo, selo colorido por tipo,
  avatar de quem fez e o botão **Calcular no Regime Regular**. O cálculo aberto aparece no lugar
  da lista, com **Voltar** (filtros e posição ficam como estavam), e recalcular não recarrega a
  lista. Em telas estreitas a lista fica compacta.

## [0.26.0] — 2026-12-28

### Alterado

- O nome nas telas passa a ser **Alava RTC** (antes, Alava Hub RTC), com o significado
  "Reforma Tributária do Consumo" logo abaixo da logo.
- Logo nova: RTC inclinado como o A, com três cortes no R.
- Os textos das telas e o arquivo CSV não falam mais em "Hub": agora é "o sistema" ou "Alava RTC".

### Adicionado

- Aviso de propriedade da Alava no rodapé das telas.

## [0.25.2] — 2026-12-28

### Alterado

- A logo da Alava aparece no canto superior esquerdo das telas, como nos outros sistemas.

## [0.25.1] — 2026-12-28

### Segurança

- Limite de 600 pedidos por minuto por sessão nas rotas `/api/`.

## [0.25.0] — 2026-12-28

### Adicionado
- **Minha conta** (no nome de usuário, no topo): cada pessoa troca a própria senha.
- "Esqueci a senha" na tela de entrada: quem administra o Hub define uma senha nova.

### Mudou
- **Segurança:** trocar a senha encerra as outras sessões daquele usuário. Depois desta atualização,
  todo mundo precisa entrar de novo uma vez.
- **Segurança:** a sessão dura 12 horas (antes, 30 dias).
- **Segurança:** senha nova de 10 a 24 caracteres; as que já existem continuam valendo.
- **Segurança:** cabeçalhos de proteção nas telas e na API, envio limitado a 512 KB (8 MB para arquivos) e limite de
  tamanho nos textos, números e listas recebidos.
- **Segurança:** a documentação automática (`/docs`) fica desligada; liga com `HUB_RTC_DOCS=1`.

### Corrigido
- Planilha do lote com célula gigante agora recebe uma mensagem, em vez de erro interno.

## [0.24.0] — 2026-12-23

### Corrigido
- **Segurança:** o bloqueio por senha errada agora continua valendo depois de reiniciar o Hub.
- **Segurança:** várias tentativas enviadas ao mesmo tempo não passam mais do limite de 5.
- Uma rajada de logins não derruba mais o Hub por falta de memória.

### Adicionado
- Comando `desbloquear NOME`. Trocar a senha (comando ou tela Usuários) também libera o bloqueio.

### Mudou
- **Calculadora do Regime Regular 1.7.3** da Receita Federal (ajuste de vigência dos códigos de
  indicador de operação), lançada na 0.23.1. No Hub já instalado, o banco oficial precisa ser
  gerado de novo.

## [0.23.0] — 2026-12-21

### Corrigido
- **Alíquotas de 2027.** As telas vinham com CBS de 8,8% e, no Regime Regular, IBS de 17,7%.
  Agora: CBS 10,4% (10,5% da Resolução do Senado 61/2026 menos 0,1 ponto, LC 214, art. 347) e IBS
  0,05% + 0,05% (art. 344). R$ 100,00 passam de R$ 26,50 para R$ 10,50 de CBS e IBS.
- **Ponto de milhar sem vírgula.** "250.000" em campo de dinheiro (telas e planilha do lote) era lido
  como 250,00. Agora é duzentos e cinquenta mil.
- **Segurança:** o endereço do Hub não vem mais do link (`?api=`), que podia levar a senha e a sessão
  para outro servidor. Trocar o endereço no campo encerra a sessão.
- **Comparativo acima de R$ 3,6 milhões:** "tudo no Simples" não cobrava IBS. Agora o IBS aparece
  por fora (LC 123, art. 13-A, redação da LC 214) e o cenário deixa de parecer mais barato.
- Lote: a alíquota padrão só vale de 2027 em diante e para o período da data padrão (2027/2028 ou
  o mesmo ano). Preço com ponto e três casas ("5.899") é recusado por ser ambíguo.

### Adicionado
- Escolha **2026 / 2027** no cabeçalho do Regime Regular e do Lote.
- **Tabelas do Simples da LC 214** no Comparativo (2027 em diante): partilha por ano, IBS de teste
  saindo da CBS, 6ª faixa própria em 2027 e 2028 e teto do ISS de 4,5% a 3% de 2029 a 2032.
- A premissa de que o DAS reduz ICMS e ISS na proporção da transição está confirmada pelas tabelas.

### Mudou
- **Visual novo.** Um cabeçalho só, com Calcular (Regime Regular, Planilha, Simples), Empresa
  (Apuração, Comparar Simples), Consulta, DANFSe e Histórico. O total aparece em destaque no topo do
  resultado, o botão principal fica sempre à vista, há aviso quando os valores mudam depois do
  cálculo, as explicações longas ficam em "Como funciona" e as tabelas viram cartões no celular.
- A aba "Lote" agora é "Planilha" e "Comparativo" é "Comparar Simples".
- O endereço do Hub (GitHub Pages) é informado só na tela de entrada.
- O exemplo de escritório de contabilidade do Comparativo e os testes usam números inventados.

## [0.22.0] — 2026-12-11

### Adicionado
- **Comparativo do Simples agora simula 2029 a 2032** (a transição do ICMS e do ISS). Nesses anos
  ICMS e ISS caem para 90%, 80%, 70% e 60% — no DAS e no que se paga fora dele, como o ISS fixo —
  e o IBS ocupa o resto: dentro do DAS no cenário "tudo no Simples" e por fora, no regime regular,
  no híbrido. A tela traz 2029 entre os anos iniciais e a fase "transição".
- Premissa a confirmar: o Hub assume que o DAS reduz ICMS e ISS na mesma proporção da transição.

### Mudou
- A API do Comparativo passa a aceitar 2029 a 2032 (antes recusava) e devolve `fase: "transicao"`.
  Só anos anteriores a 2027 são recusados.

## [0.21.0] — 2026-12-10

### Adicionado
- **A Apuração IBS/CBS agora fica no Histórico**, com o nome e o CNPJ da empresa (campos da tela) e
  um resumo como "Construtora · 4 lançamento(s) · 2029: a recolher R$ 1.234,00". Dá para filtrar por
  "Apuração IBS/CBS", **recalcular** (compara débito, crédito e a recolher de cada ano com o que
  estava guardado) e **abrir na Apuração** para ajustar e apurar de novo.
- `POST /api/apuracoes/ibs-cbs` aceita `empresa` e `cnpj` (opcionais; só identificam no histórico).

## [0.20.0] — 2026-12-10

### Adicionado
- **Importar NFS-e de prefeitura (padrão ABRASF)**, versões 1.x e 2.x (`CompNfse`/`InfNfse`), pelo
  mesmo campo "Importar notas" da Apuração. O XML pode trazer **várias notas** (lista exportada do
  portal da prefeitura): as legíveis entram, e as canceladas, de terceiros ou sem valor aparecem como
  ignoradas, cada uma com o motivo. Fornecedor do Simples vem de `OptanteSimplesNacional`.
  - O padrão ABRASF não traz a classificação do IBS e da CBS: a nota entra como 000001, com um aviso
    (uma linha só, mesmo com muitas notas) para ajustar se o serviço tiver redução.
  - Layouts próprios de prefeitura (como o de São Paulo) continuam sem suporte.

### Alterado
- `POST /api/documentos/xml` agora devolve `documentos` (lista) e `recusadas`, porque um XML pode
  trazer várias notas.

## [0.19.0] — 2026-12-09

### Adicionado
- **Importar XML na Apuração** (campo "Importar notas" e `POST /api/documentos/xml`): escolha um ou
  vários XML de **NF-e** (modelo 55) ou **NFS-e nacional**; o Hub lê cada nota, monta os lançamentos
  e já apura. Os valores ficam editáveis.
  - O CNPJ da empresa diz de que lado ela está: NF-e que ela emite de saída é venda de mercadoria
    (débito); NF-e destinada a ela é compra; NFS-e em que presta é serviço prestado; em que toma é
    serviço tomado. Nota em que a empresa não aparece é recusada, com a mensagem.
  - Do próprio XML vêm o valor, a classificação tributária (quando a nota traz `cClassTrib`; senão
    000001) e se o fornecedor é do Simples (CRT da NF-e, `opSimpNac` da NFS-e), sem consultar ninguém.
    Os itens de uma NF-e são somados por classificação.
  - Notas repetidas (mesma chave) são ignoradas; avisa quando as notas são de mais de um mês, NF-e sem
    protocolo de autorização, CFOP de remessa e entrada emitida pela própria empresa.
  - Recusa NF-e de devolução e não autorizada, NFS-e de layout municipal (ABRASF), XML em UTF-16 e
    XML com DOCTYPE ou ENTITY. O XML vai ao Hub em base64, byte a byte, e não é guardado.

## [0.18.0] — 2026-12-09

### Adicionado
- **Consulta de CNPJ** na aba Apuração (botão "Consultar CNPJ") e `GET /api/empresas/{cnpj}`. Pela
  BrasilAPI (dados públicos da Receita), preenche nome, UF, município e o regime informado:
  - Simples ou MEI: avisa para usar o Comparativo (o MEI o Hub não calcula);
  - Presumido ou Real: vem da forma de tributação do último ano com escrituração entregue, e a tela
    escolhe o "Regime de hoje" (o aviso lembra de confirmar, pois o regime pode ter mudado);
  - sem informação, arbitrado, imune ou isenta: a tela pede para escolher o regime à mão.
- O CNPJ é conferido pelo dígito verificador antes de sair do Hub, inclusive o **CNPJ alfanumérico**
  de 2026 (12 letras ou números mais 2 dígitos). Só o CNPJ digitado vai à BrasilAPI.

## [0.17.1] — 2026-12-09

### Corrigido
- Campos de valor do Regime Regular, do Lote e do Simples Nacional aceitam ponto de milhar
  (`50.000,00`), como a Apuração e o Comparativo já faziam; antes davam erro.
- Apuração: o ano do meio da transição passa a ser **2029** (IBS a 10% do cheio, 1,77%) em vez de
  2030.
- Apuração: a tabela hoje × reforma mostra também o débito das vendas e o crédito das entradas de
  IBS e CBS, e a lista de lançamentos cabe na tela sem rolagem lateral.

### Adicionado
- Exemplo "Construção civil · Lucro Presumido, redução de 50%" na Apuração.

## [0.17.0] — 2026-12-08

### Adicionado
- **Apuração: hoje × reforma para o Lucro Presumido e o Real.** Novo bloco "Tributos de hoje"
  (regime, ISS em % ou fixo do mês, ICMS efetivo). Com ele, cada ano mostra PIS, Cofins, ISS e ICMS
  de hoje ao lado do que se paga na reforma (IBS e CBS a recolher mais o ISS e o ICMS que restam),
  com a diferença em R$ e %.
  - Presumido: PIS e Cofins cumulativos (0,65% + 3% da receita). Real: não cumulativos (1,65% +
    7,6% da receita menos o das compras e serviços tomados com crédito).
  - Transição: PIS e Cofins acabam em 2027; ISS e ICMS cheios até 2028, depois 90%, 80%, 70% e 60%
    de 2029 a 2032, e zero em 2033.
  - Serviço prestado pode ser marcado "venda de mercadoria" (hoje paga ICMS, não ISS).
  - Exemplos com Lucro Presumido (ISS de 5% e ISS fixo) e Lucro Real (comércio com ICMS).
- Alíquotas por ano da Apuração com 2030 (meio da transição) além de 2027 e 2033.

## [0.16.0] — 2026-12-03

### Adicionado
- **Apuração do mês de IBS e CBS por lançamentos** (nova aba "Apuração" e
  `POST /api/apuracoes/ibs-cbs`), para empresa do Lucro Presumido ou Real e para o optante do
  Simples que recolhe IBS e CBS por fora. Cada evento do mês é um lançamento: **serviço prestado ou
  venda** (débito), **serviço tomado** ou **compra** (crédito), com descrição e valor.
  - A redução de alíquota é só de quem presta (ex.: profissão regulamentada, 30%): o tomado entra
    com tributação integral, salvo se a nota do fornecedor veio com redução.
  - Fornecedor do Simples dá só o crédito que pagou no DAS; gasto de uso ou consumo pessoal pode
    ser marcado "sem crédito" (aparece na lista, mas não abate o débito).
  - Resultado por ano: débito, crédito, valor a recolher e saldo credor de CBS e IBS, e o efeito de
    cada lançamento, pelo motor oficial. Exemplos prontos e botão "Imprimir".

### Alterado
- Comparativo: as compras passam a ser "compras e serviços tomados", com descrição e a marcação
  "uso ou consumo pessoal" (sem crédito no cenário com IBS e CBS por fora). Receitas também
  ganham descrição.

## [0.15.0] — 2026-12-03

### Adicionado
- **Comparativo regime atual x reforma** (nova aba "Comparativo" e
  `POST /api/comparativos/simples-reforma`), para o optante do Simples Nacional. A partir de um mês
  da empresa (receita dos últimos 12 meses, receitas por anexo, compras e ISS/ICMS pago fora do DAS),
  compara três cenários em 2027/2028 e em 2033:
  - **hoje**: o DAS pelas tabelas da LC 123 (faixa, alíquota efetiva e partilha por tributo);
  - **reforma, tudo no Simples**: a CBS ocupa a parte de PIS e Cofins e, em 2033, o IBS a de ICMS
    e ISS (o ISS fixo deixa de existir);
  - **reforma, IBS e CBS por fora** (LC 214, art. 41, § 3º): débito das vendas e crédito das compras
    calculados pelo motor oficial do Regime Regular; crédito de fornecedor do Simples limitado ao
    que ele pagou no DAS (art. 47, § 9º, II).
- Mostra total, diferença (R$ e %), cenário de menor custo, DAS por tributo, débito, crédito, valor a
  recolher e saldo credor de CBS e IBS, enquadramento (faixa e alíquota efetiva) e as premissas.
  Botão "Imprimir" para guardar como relatório.
- Exemplos prontos, entre eles um escritório de contabilidade com ISS fixo (números inventados).
  O cálculo do DAS foi conferido contra um relatório do Domínio.

### Corrigido
- O menu do topo quebra linha em telas estreitas, em vez de alargar a página no celular.

## [0.14.2] — 2026-12-03

### Alterado
- Regime Regular: o exemplo "Profissão regulamentada · advocacia" passa a se chamar
  "Profissão regulamentada (redução de 30%)", porque a redução do art. 127 vale para qualquer
  profissão regulamentada. O exemplo continua com o NBS de serviços jurídicos (113012000).

## [0.14.1] — 2026-12-03

### Corrigido
- Depois de atualizar o Hub, o navegador podia continuar usando o código antigo da tela (ex.: a
  lista de exemplos voltava a "Carregar um exemplo" em vez de mostrar "Exemplo selecionado").
  As telas agora saem com `Cache-Control: no-cache`: o navegador confere a versão a cada carga
  e só baixa de novo o que mudou.

## [0.14.0] — 2026-12-03

### Adicionado
- Regime Regular: novos exemplos de **profissão regulamentada** (advocacia, redução de 30%,
  classificação 200052), **serviços de construção civil** e **cessão de mão de obra para
  construção civil** (redução de 50%). A tabela oficial não tem classificação própria para
  construção civil: as duas usam a 200046 ("Operações com bens imóveis", art. 261 da LC 214) e se
  diferenciam pelo NBS (101011200 e 118012100).
- Regime Regular: **NFS-e (91)** na lista de documentos. A classificação 200052 só é aceita em NFS-e.
- Simples Nacional: exemplos de **construção civil (Anexo IV)** e **fator "r" abaixo de 28% (Anexo V)**.

### Corrigido
- Simples Nacional: as **alíquotas efetivas** eram as mesmas em todos os exemplos. Agora cada
  exemplo carrega as do seu cenário (anexo, faixa de receita, fator "r", impedimento pelo
  sublimite), mostradas no resumo do bloco e com a origem dos valores. São ilustrativas: a CBS é a
  parcela de PIS e Cofins da faixa da LC 123; o IBS e o par sem redistribuição do ISS seguem a
  proporção do exemplo do motor.
- Ao carregar um exemplo (Regime Regular e Simples Nacional), a tela configura tudo o que muda nele
  (documento, local, NBS/NCM, alíquotas) e volta ao padrão o que o exemplo não usa, **calcula na
  hora** e a lista passa a mostrar "Exemplo selecionado: …" em vez de voltar a "Carregar um exemplo".

## [0.13.0] — 2026-12-01

### Adicionado
- **Histórico de cálculos** (nova aba "Histórico" e `GET /api/historico`): cada cálculo do Regime
  Regular, do Simples Nacional e cada lote fica guardado com **quem fez, quando e a versão do
  motor oficial** (e da base de dados dele) usada na hora. Cálculos que o motor recusou não entram.
- Cada pessoa vê o próprio histórico; o administrador vê o de todos e pode filtrar por usuário.
- Ao abrir um item, o Hub mostra o pedido e a resposta exatamente como foram e oferece
  **Recalcular agora**: refaz o mesmo pedido no motor e compara, valor a valor, com o que foi
  guardado, avisando se o resultado mudou e se o motor foi atualizado desde então.
- Os dados ficam em `historico.sqlite3` no volume `hub-dados` (o mesmo dos usuários). Se a gravação
  falhar, o cálculo continua e o erro vai para o log do Hub.

## [0.12.0] — 2026-12-01

### Adicionado
- **Consulta de códigos** (nova aba "Consulta" e `GET /api/consulta/ncm`, `/nbs` e `/classificacao`),
  com os dados abertos do motor oficial do Regime Regular:
  - **NCM** (4 a 8 dígitos, com ou sem pontos): descrição do capítulo ao item e se o Imposto
    Seletivo incide.
  - **NBS** (9 dígitos): descrição e a lista das classificações tributárias que o motor aceita
    nela, cada uma com o CST e a descrição. Um botão "Ver" abre o detalhe.
  - **Busca de classificação** por parte da descrição ou pelo código do CST ou do cClassTrib.
  - **Detalhe da classificação**: tratamento tributário e redução de CBS e IBS.
- O motor oficial **não relaciona NCM a classificação** (o único mapa dele é o do Imposto
  Seletivo), então o Hub mostra o que o motor sabe e não sugere uma classificação por NCM.

## [0.11.0] — 2026-12-01

### Adicionado
- **Cálculo em lote do Regime Regular** (nova aba "Lote" e `POST /api/calculos/regime-regular/lote`):
  suba uma planilha CSV, uma linha por item, e receba tudo calculado, com o total de CBS e IBS.
  Cada linha é calculada à parte: uma linha com erro mostra o motivo e não impede as outras.
  Até 2.000 linhas por planilha.
- Colunas no estilo do simulador do Conta Azul (Data, UF, Município, CST, Classificação/cClassTrib,
  NCM, NBS, Preço e Quantidade, ou Base), com sinônimos; "Referência" opcional volta no resultado
  para você achar a linha. Alíquotas nominais (2027 em diante) por coluna ou como valor padrão.
- Aceita o CSV que o Excel em português salva (`;`, vírgula decimal, ANSI ou UTF-8, data
  `DD/MM/AAAA`) e devolve os zeros à esquerda que o Excel apaga (CST `0` vira `000`).
- Valores padrão na tela (data, UF, município, alíquotas) para o que a planilha não trouxer.
- Modelo da planilha para baixar, "Só as linhas com erro" e **Baixar resultado (CSV)** com os
  dados de cada linha, as alíquotas, os tributos e a situação.

## [0.10.1] — 2026-12-01

### Alterado
- O rodapé de todas as telas traz os links dos repositórios oficiais da Receita Federal dos três
  motores (Regime Regular, Simples Nacional e Gerador de DANFSe).

## [0.10.0] — 2026-12-01

### Adicionado
- **Gerador de DANFSe** (Fase 5): nova tela `danfse.html` (aba "DANFSe") e rota `POST /api/danfse`.
  Escolha o arquivo `.xml` de uma NFS-e já emitida (ou cole o conteúdo), indique a situação
  (válida, substituída ou cancelada) e se quer o canhoto, e o Hub devolve o PDF pelo gerador
  oficial da Receita Federal, com prévia na tela e botões para abrir e baixar.
- Botão "Carregar exemplo", com uma NFS-e fictícia de homologação para testar.
- O XML é enviado ao motor sem alteração, e a recusa dele (XML inválido, nota sem `Id`)
  chega com a mensagem do próprio motor. Limite de 5 MB, o mesmo do motor.

## [0.9.1] — 2026-12-01

### Corrigido
- O CI criava o usuário de teste com um nome curto demais (`ci`, mínimo de 3 caracteres); agora é `ci-teste`.

## [0.9.0] — 2026-12-01

### Adicionado
- **Tela de administração de usuários** (`admin.html`, aba "Usuários"): criar usuário, trocar a
  senha de qualquer um, tornar administrador ou usuário comum e remover. O botão "Remover"
  derruba a sessão da pessoa na hora.
- **Papéis:** administrador (gerencia usuários) e usuário comum (só calcula). O papel é lido
  a cada pedido, então promover ou rebaixar vale imediatamente.
- Rotas `/api/admin/usuarios` (só para administradores) e o campo `admin` em `GET /api/eu`.
- Comando: `criar NOME --admin`, `admin NOME` e `comum NOME`; `listar` mostra quem é administrador.
- Salvaguardas: ninguém remove o próprio usuário, e o último administrador não pode ser
  removido nem virar usuário comum.

### Alterado
- A administração **só funciona pelo endereço do próprio Hub**: a tela não é publicada no
  GitHub Pages, o link "Usuários" não aparece lá e a API recusa (403) pedidos de administração
  vindos de outro site. O arquivo de usuários mudou de formato (guarda o papel de cada um).

## [0.8.1] — 2026-12-01

### Alterado
- O login passa a durar **30 dias** (antes, 12 horas), então não é preciso entrar todo dia.
  Dá para mudar com `HUB_RTC_VALIDADE_SESSAO_HORAS` no `.env`.

## [0.8.0] — 2026-12-01

### Adicionado
- **Login por usuário e senha.** Toda a API (cálculos, listas de CST e de atividades) passa a
  exigir login; só `GET /api/saude`, `POST /api/entrar` e as telas continuam abertas.
  Nova tela `entrar.html`; as demais telas mandam para ela quem não entrou e mostram o
  usuário com o botão **Sair**. Na tela do GitHub Pages o login funciona do mesmo jeito.
- Rotas `POST /api/entrar` (devolve o token, válido por 12 horas) e `GET /api/eu`.
- Cadastro pelo comando `docker compose exec hub python -m hub_rtc.gerir_usuarios`
  (`criar`, `senha`, `remover`, `listar`). As senhas ficam só como hash (scrypt) num volume
  do Docker, que sobrevive a rebuilds. Usuário removido perde o acesso na hora.
- Proteção contra adivinhação de senha: 5 erros seguidos bloqueiam o usuário por 5 minutos.

### Alterado
- **Atenção:** depois desta versão, o Hub não deixa ninguém entrar até existir um usuário
  cadastrado. Veja "Acesso" no README.
- O teste de fumaça e o CI passam a entrar no Hub (o CI cria um usuário de teste).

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
