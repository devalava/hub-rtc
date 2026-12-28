// Quando a tela é servida pelo próprio Hub, a API é o mesmo endereço.
// No GitHub Pages (outro domínio) o endereço do Hub é informado e lembrado no navegador.
const noPages = location.hostname.endsWith("github.io");
// Hub de testes publicado pelo Tailscale Funnel; pode ser trocado no campo "Servidor da API".
const HUB_PADRAO = "https://office-mscx.tailbf5033.ts.net";
const $ = (id) => document.getElementById(id);
const guardar = (chave, valor) => { try { localStorage.setItem(chave, valor); } catch {} };
const lembrar = (chave) => { try { return localStorage.getItem(chave) || ""; } catch { return ""; } };
// O campo do endereço só existe na tela de entrada; nas demais vale o que ficou lembrado.
// O endereço nunca vem da URL: a sessão e a senha vão para ele.
const baseApi = () => (noPages ? ($("api")?.value || lembrar("api") || HUB_PADRAO).trim().replace(/\/$/, "") : "");

// Sessão: o token devolvido por /api/entrar fica neste navegador e vai em todo pedido ao Hub.
const naEntrada = location.pathname.endsWith("entrar.html");
const irParaEntrada = () => {
  guardar("hubToken", "");
  guardar("hubUsuario", "");
  guardar("hubAdmin", "");
  location.replace(`entrar.html${noPages ? location.search : ""}`);
};
if (!naEntrada && !lembrar("hubToken")) irParaEntrada();

// fetch com o token; sessão recusada (401) volta para a tela de entrada.
async function pedirAoHub(caminho, opcoes = {}) {
  const token = lembrar("hubToken");
  const cabecalhos = token ? { ...opcoes.headers, Authorization: `Bearer ${token}` } : opcoes.headers;
  const resposta = await fetch(`${baseApi()}${caminho}`, { ...opcoes, headers: cabecalhos });
  if (resposta.status === 401 && !naEntrada) {
    irParaEntrada();
    throw new Error("Sessão expirada. Entre novamente.");
  }
  return resposta;
}

// ---------- cabeçalho ----------
// Um só, montado aqui: cada HTML traz apenas <header class="topo">, com a altura já reservada no CSS.
// "antes" e "depois" são a parte do nome que some na tela estreita.
const MENU = [
  { nome: "Calcular", abas: [
    { pagina: "index.html", antes: "Regime ", nome: "Regular" },
    { pagina: "lote.html", nome: "Planilha" },
    { pagina: "simples.html", nome: "Simples", depois: " Nacional" },
  ] },
  { nome: "Empresa", abas: [
    { pagina: "apuracao.html", nome: "Apuração" },
    { pagina: "comparativo.html", nome: "Comparar Simples" },
  ] },
  { nome: "Consulta", pagina: "consulta.html" },
  { nome: "DANFSe", pagina: "danfse.html" },
  { nome: "Histórico", pagina: "historico.html" },
];
const PAGINA = location.pathname.split("/").pop() || "index.html";

function icone(classe, ...formas) {
  const svg = (tag, atributos) => {
    const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [nome, valor] of Object.entries(atributos)) e.setAttribute(nome, valor);
    return e;
  };
  const desenho = svg("svg", { class: classe, viewBox: "0 0 24 24", "aria-hidden": "true" });
  desenho.append(...formas.map(([tag, atributos]) => svg(tag, atributos)));
  return desenho;
}

function ligacao(pagina, atual, ...filhos) {
  const a = el("a", { href: pagina }, ...filhos);
  if (atual) a.setAttribute("aria-current", atual);
  return a;
}

// Logo "Alava RTC", com as medidas da logo do Alava Finance. O RTC é desenhado em traço,
// inclinado como o A, com os três cortes do A repetidos no R.
function logoAlava() {
  const svg = (tag, atributos, ...filhos) => {
    const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [nome, valor] of Object.entries(atributos)) e.setAttribute(nome, valor);
    e.append(...filhos);
    return e;
  };
  const a = [
    "M50 6 Q56 4 60 9 L90 90 Q91 94 86 94 L74 94 Q70 94 69 90 L46 24 Z",
    "M50 6 L58 12 L38 60 L26 60 Z",
    "M22 66 L44 66 L42 72 L19 72 Z",
    "M17 77 L41 77 L39 83 L14 83 Z",
    "M12 88 L38 88 L36 94 L9 94 Z",
  ];
  const cortes = [60, 68.5, 77].map((y) => svg("path", { d: `M-4 ${y}h22l-1.5 3.6h-22Z`, fill: "#000" }));
  const area = { x: -30, y: 0, width: 120, height: 110 };
  const mascara = svg("mask", { id: "lg-cortes", maskUnits: "userSpaceOnUse", stroke: "none", ...area },
    svg("rect", { ...area, fill: "#fff" }), ...cortes);
  const letra = (x, d, atributos = {}) => svg("g", { transform: `translate(${x} 0)` }, svg("path", { d, ...atributos }));
  const rtc = svg("g", {
    class: "lg-rtc", transform: "translate(17 0) skewX(-13)",
    fill: "none", stroke: "currentColor", "stroke-width": 12, "stroke-linejoin": "round",
  },
    svg("g", { transform: "translate(238 0)" }, mascara,
      svg("path", { d: "M6 30V86M6 36H25Q39 36 39 48.5Q39 61 25 61H6M23 61L39 86", mask: "url(#lg-cortes)" })),
    letra(290, "M0 36H42M21 36V86"),
    letra(343, "M43 43Q36 36 26 36Q6 36 6 58Q6 80 26 80Q36 80 43 73"));
  return svg("svg", { class: "logo", viewBox: "0 0 404 100", "aria-hidden": "true" },
    svg("svg", { class: "lg-a", x: 0, y: 6, width: 86, height: 86, viewBox: "0 0 100 100" }, ...a.map((d) => svg("path", { d }))),
    svg("text", { class: "lg-lava", x: 80, y: 86, "font-size": 78, textLength: 135, lengthAdjust: "spacingAndGlyphs" }, "lava"),
    rtc);
}

function montarCabecalho() {
  const topo = document.querySelector(".topo");
  const marca = el(naEntrada ? "span" : "a", { className: "marca" }, logoAlava(),
    el("span", { className: "significado", textContent: "Reforma Tributária do Consumo" }));
  marca.setAttribute("aria-label", "Alava RTC: Reforma Tributária do Consumo");
  if (naEntrada) marca.setAttribute("role", "img");
  if (!naEntrada) marca.href = "index.html";
  const tema = el("button", { id: "tema", type: "button", title: "Alternar tema claro/escuro" },
    icone("icone-lua", ["path", { d: "M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8z" }]),
    icone("icone-sol", ["circle", { cx: 12, cy: 12, r: 4 }],
      ["path", { d: "M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" }]));
  tema.setAttribute("aria-label", "Alternar tema claro/escuro");
  const conta = el("div", { className: "conta" });
  topo.append(marca);
  if (naEntrada) {
    conta.append(tema);
    topo.append(conta);
    return;
  }

  const grupo = MENU.find((item) => item.abas?.some((aba) => aba.pagina === PAGINA));
  const menu = el("nav", { className: "menu" }, ...MENU.map((item) =>
    ligacao(item.abas ? item.abas[0].pagina : item.pagina,
      item === grupo ? "true" : item.pagina === PAGINA ? "page" : "", item.nome)));
  menu.setAttribute("aria-label", "Menu principal");
  topo.append(menu);
  if (grupo) {
    const sub = el("nav", { className: "sub" }, ...grupo.abas.map((aba) =>
      ligacao(aba.pagina, aba.pagina === PAGINA ? "page" : "",
        el("span", { className: "extra", textContent: aba.antes ?? "" }), aba.nome,
        el("span", { className: "extra", textContent: aba.depois ?? "" }))));
    sub.setAttribute("aria-label", grupo.nome);
    topo.append(sub);
  }

  const usuarios = ligacao("admin.html", PAGINA === "admin.html" ? "page" : "", "Usuários");
  usuarios.id = "link-admin";
  // "Usuários" só aparece para administradores e só no Hub: no Pages a tela de administração não existe.
  usuarios.hidden = !(PAGINA === "admin.html" || (!noPages && lembrar("hubAdmin") === "1"));
  const sair = el("button", { id: "sair", type: "button", textContent: "Sair", onclick: irParaEntrada });
  const quem = ligacao("conta.html", PAGINA === "conta.html" ? "page" : "", lembrar("hubUsuario") || "Minha conta");
  quem.id = "quem";
  quem.title = "Minha conta: trocar a senha";
  conta.append(quem, usuarios, tema, sair);
  topo.append(conta);
}
montarCabecalho();

// Nenhum campo de texto sem limite, inclusive os criados pela tela depois de carregada.
document.addEventListener("focusin", (evento) => {
  const c = evento.target;
  if (c.tagName === "INPUT" && ["text", "search", "url"].includes(c.type) && c.maxLength < 0) c.maxLength = 200;
});

// Cria elementos sem interpretar HTML: o texto vindo do motor nunca vira marcação.
function el(tag, props = {}, ...filhos) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...filhos);
  return e;
}

// Número digitado em português ou com ponto decimal: "12.345,67" e "12345.67" viram "12345.67".
function decimal(texto) {
  const v = String(texto ?? "").trim();
  return v.includes(",") ? v.replace(/\./g, "").replace(",", ".") : v;
}

// Valor em reais digitado. Dinheiro não tem três casas, então "250.000" é duzentos e cinquenta mil.
// Só para dinheiro: numa alíquota, "1.161" continua sendo um vírgula alguma coisa.
// Aceita o valor copiado com o símbolo ("R$ 250.000").
const reais = (texto) => {
  const v = String(texto ?? "").replace(/r\$|\s/gi, "");
  return /^[1-9]\d{0,2}(\.\d{3})+$/.test(v) ? v.replaceAll(".", "") : decimal(v);
};

const dinheiro = (v) => Number(v).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

const hojeLocal = () => new Date().toLocaleDateString("sv-SE");

function mensagemDeErro(corpo) {
  if (corpo && corpo.erro) return corpo.erro;
  if (corpo && Array.isArray(corpo.detail)) return corpo.detail.map((d) => `${d.loc.slice(1).join(".")}: ${d.msg}`).join("\n");
  return "Não foi possível calcular.";
}

// Envia o pedido ao Hub e devolve o corpo; erros viram exceções com mensagem legível.
async function enviarAoHub(caminho, pedido) {
  const resposta = await pedirAoHub(caminho, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(pedido),
  });
  const corpo = await resposta.json().catch(() => null);
  if (!resposta.ok) throw new Error(mensagemDeErro(corpo));
  return corpo;
}

const MENSAGEM_SEM_HUB = "Não consegui falar com o servidor do sistema. Confira se ele está no ar" +
  (noPages ? "; para trocar o endereço, clique em Sair." : " e tente de novo.");

// Na tela de entrada do GitHub Pages, mostra o campo do endereço do Hub. Nas outras telas não há campo.
function prepararServidor(aoMudar) {
  if (noPages && $("api")) {
    $("servidor").hidden = false;
    // O endereço nunca vem do link: a sessão e a senha vão para ele, e um link pronto as entregaria.
    $("api").value = lembrar("api") || HUB_PADRAO;
    $("api").required = true;
    $("api").onchange = () => {
      guardar("api", $("api").value.trim());
      // Sessão de um Hub não vai para outro: trocou o endereço, a sessão guardada é apagada.
      guardar("hubToken", "");
      guardar("hubUsuario", "");
      guardar("hubAdmin", "");
      mostrarVersoes();
      aoMudar();
    };
  }
  mostrarVersoes();
}

const lerJson = async (url) => {
  try {
    const resposta = await fetch(url, { cache: "no-store" });
    return resposta.ok ? await resposta.json() : null;
  } catch { return null; }
};
const quando = (iso) => new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });

// Rodapé com a versão da tela e do Hub: mostra de relance se o que você vê é o que foi publicado.
async function mostrarVersoes() {
  const [tela, hub] = await Promise.all([
    noPages ? lerJson("versao-tela.json") : null,
    lerJson(`${baseApi()}/api/saude`),
  ]);
  const partes = [];
  if (tela) partes.push(`Tela v${tela.versao} · publicada em ${quando(tela.publicado_em)} (${tela.commit})`);
  if (hub) {
    const build = hub.build_em ? ` · build ${quando(hub.build_em)}` : "";
    partes.push(`Alava RTC v${hub.versao}${build}`);
  } else {
    partes.push("Sistema fora do ar ou inacessível");
  }
  if (tela && hub && tela.versao !== hub.versao) {
    partes.push("Tela e servidor em versões diferentes: recarregue com Ctrl+F5 ou atualize o servidor (docker compose up -d --build)");
  }
  $("versao").textContent = partes.join(" · ");
}

// Lista suspensa de exemplos prontos: escolher um preenche a tela e o rótulo passa a dizer
// qual exemplo está carregado. A lista volta ao rótulo para o mesmo exemplo poder ser recarregado.
function prepararExemplos(exemplos, aplicar) {
  const lista = $("exemplo");
  const rotulo = lista.options[0];
  lista.append(...exemplos.map((exemplo, i) => el("option", { value: String(i), textContent: exemplo.nome })));
  lista.onchange = () => {
    const exemplo = exemplos[Number(lista.value)];
    lista.value = "";
    if (!exemplo) return;
    rotulo.textContent = `Exemplo selecionado: ${exemplo.nome}`;
    lista.title = rotulo.textContent;
    aplicar(exemplo);
  };
}

// Depois de carregar um exemplo, calcula na hora: as alíquotas efetivas já aparecem no resultado.
const calcularAgora = () => $("formulario").requestSubmit();

// Campos opcionais de um item, recolhidos; o resumo mostra o que está preenchido.
function camposOpcionais(...campos) {
  const resumo = el("summary");
  const bloco = el("details", { className: "mais" }, resumo, el("div", { className: "grade" }, ...campos));
  const atualizar = () => {
    const preenchidos = campos.filter((c) => !c.hidden)
      .map((c) => [c.querySelector("label").dataset.curto, c.querySelector("input,select").value.trim()])
      .filter(([, valor]) => valor).map(([nome, valor]) => `${nome} ${valor}`);
    resumo.textContent = preenchidos.length ? `Campos opcionais · ${preenchidos.join(" · ")}` : "Campos opcionais";
  };
  bloco.oninput = atualizar;
  bloco.atualizar = atualizar;
  atualizar();
  return bloco;
}

// Rótulo + controle. "curto" é o nome usado no resumo dos campos opcionais.
let numeroDoCampo = 0;
function campo(rotulo, controle, { classe = "", curto = rotulo } = {}) {
  // O rótulo aponta para o controle: clicar nele foca o campo e o leitor de tela o anuncia.
  controle.id ||= `campo-${++numeroDoCampo}`;
  const etiqueta = el("label", { textContent: rotulo, htmlFor: controle.id });
  etiqueta.dataset.curto = curto;
  return el("div", { className: classe }, etiqueta, controle);
}

// Alíquotas que as telas usam como valor inicial, em %. Um lugar só: saiu alíquota nova, muda aqui.
// 2027 e 2028: CBS de referência de 10,5% (Resolução do Senado 61/2026) menos 0,1 ponto (LC 214,
// art. 347); IBS de 0,05% + 0,05% (art. 344). De 2029 em diante nada foi fixado: estimativa com CBS
// de 10,5% e IBS cheio de 17,7%, dos quais 10% a 40% de 2029 a 2032.
// Fornecedor do Simples (exemplo): Anexo I, 3ª faixa, efetiva de 7,49%, partilha da LC 214.
const PRIMEIRO_ANO_COM_ALIQUOTA = 2027;
const ULTIMO_ANO_OFICIAL = 2028;
const IBS_CHEIO_ESTIMADO = { 2029: "0.885", 2030: "1.77", 2031: "2.655", 2032: "3.54", 2033: "8.85" };
const FORNECEDOR_SIMPLES = {
  2027: ["1.1482", "0.0127"], 2029: ["1.161", "0.2509"], 2030: ["1.161", "0.5018"],
  2031: ["1.161", "0.7527"], 2032: ["1.161", "1.0037"], 2033: ["1.161", "2.5092"],
};

// Antes de 2027 devolve null: o motor tem as alíquotas e a tela não manda nenhuma.
function aliquotasDoAno(ano) {
  if (ano < PRIMEIRO_ANO_COM_ALIQUOTA) return null;
  const oficial = ano <= ULTIMO_ANO_OFICIAL;
  const chave = oficial ? PRIMEIRO_ANO_COM_ALIQUOTA : Math.min(ano, 2033);
  const [fornecedorCbs, fornecedorIbs] = FORNECEDOR_SIMPLES[chave];
  const ibs = oficial ? "0.05" : IBS_CHEIO_ESTIMADO[chave];
  return { ano: String(ano), cbs: oficial ? "10.4" : "10.5", ibs_estadual: ibs, ibs_municipal: ibs,
    fornecedor_simples_cbs: fornecedorCbs, fornecedor_simples_ibs: fornecedorIbs };
}

function origemDasAliquotas(ano) {
  if (ano === 2026) return "2026 é o ano de teste: o motor aplica CBS 0,9% e IBS 0,1%, sem você informar alíquota.";
  if (ano < 2026) return "";
  if (ano <= ULTIMO_ANO_OFICIAL) {
    return "Para 2027 e 2028: CBS 10,4% (referência de 10,5% da Resolução do Senado 61/2026, menos 0,1 ponto da LC 214, art. 347) e IBS 0,05% + 0,05% (art. 344). Vale salvo lei federal com alíquota própria.";
  }
  return `Estimativa: ainda não há alíquota fixada para ${ano}. Troque pela oficial quando sair.`;
}

// Troca o ano de uma data ISO. 29/02 não existe em ano comum: vira 28/02.
const noAno = (ano, data) => {
  const dia = data.slice(4);
  return ano + (dia === "-02-29" && Number(ano) % 4 ? "-02-28" : dia);
};

// Escolha do ano no cabeçalho. A data continua mandando: o botão troca o ano dela, e mudar a data
// atualiza o botão. aoMudarAno só é chamado quando o ano muda, para não apagar o que foi digitado.
function prepararAno(aoMudarAno) {
  const data = $("data");
  let anterior = null;
  const botoes = [2026, 2027].map((ano) => el("button", { type: "button", textContent: String(ano), value: String(ano) }));
  const grupo = el("div", { className: "seletor-ano" }, el("span", { textContent: "Ano" }), ...botoes);
  grupo.setAttribute("role", "group");
  grupo.setAttribute("aria-label", "Ano do cálculo");
  document.querySelector(".topo .conta").before(grupo);
  const sincronizar = () => {
    const ano = Number(data.value.slice(0, 4));
    for (const botao of botoes) botao.setAttribute("aria-pressed", String(Number(botao.value) === ano));
    if (ano !== anterior) { anterior = ano; aoMudarAno(ano); }
  };
  for (const botao of botoes) {
    botao.onclick = () => {
      guardar("hubAno", botao.value);
      data.value = noAno(botao.value, data.value || hojeLocal());
      data.dispatchEvent(new Event("change"));
    };
  }
  data.addEventListener("change", sincronizar);
  data.value = noAno(lembrar("hubAno") || hojeLocal().slice(0, 4), hojeLocal());
  sincronizar();
  return sincronizar;
}

// Botão de tema do topo: alterna claro/escuro e lembra a escolha neste navegador.
$("tema").onclick = () => {
  const raiz = document.documentElement;
  const tema = raiz.getAttribute("data-theme") === "dark" ? "light" : "dark";
  raiz.setAttribute("data-theme", tema);
  guardar("hubTema", tema);
};

// Pede um arquivo ao Hub e dispara o download no navegador com o nome indicado.
async function baixarDoHub(caminho, pedido, nomeArquivo) {
  const resposta = await pedirAoHub(caminho, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(pedido),
  });
  if (!resposta.ok) throw new Error(mensagemDeErro(await resposta.json().catch(() => null)));
  const endereco = URL.createObjectURL(await resposta.blob());
  const link = el("a", { href: endereco, download: nomeArquivo });
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(endereco);
}

// ---------- resultado ----------
// Total em destaque no topo do resultado: a resposta antes do detalhe.
function total(rotulo, valor, ...detalhe) {
  return el("div", { className: "total" }, el("span", { textContent: rotulo }),
    el("strong", { textContent: valor }), el("small", {}, ...detalhe));
}

// No celular as linhas viram cartões (estilo.css): cada célula leva o título da sua coluna.
function rotularColunas(tabela) {
  const titulos = [...tabela.querySelectorAll("thead th")].map((th) => th.textContent);
  for (const linha of tabela.querySelectorAll("tbody tr, tfoot tr")) {
    // Na primeira coluna o título só ajuda quando a célula é um número solto ("Item 1", "Linha 3").
    [...linha.cells].forEach((celula, i) => {
      celula.dataset.rotulo = i || /^\d+$/.test(celula.firstChild?.textContent ?? "") ? titulos[i] ?? "" : "";
    });
  }
  tabela.classList.add("cartoes");
  return tabela;
}

// Leva a tela até o resultado quando ele não está à vista (celular e telas de largura cheia).
function irAoResultado() {
  const painel = $("painel-resultado");
  painel.scrollTop = 0;
  const { top } = painel.getBoundingClientRect();
  if (top >= 0 && top < innerHeight * 0.5) return;
  const suave = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  painel.scrollIntoView({ behavior: suave ? "smooth" : "auto", block: "start" });
}

// Resultado velho: guarda os campos como foram enviados e avisa quando a tela deixa de bater com eles.
function vigiarResultado() {
  const fotografar = () => JSON.stringify([...$("formulario").querySelectorAll("input,select,textarea")]
    .map((c) => (c.type === "checkbox" ? c.checked : c.type === "file" ? [...c.files].map((f) => `${f.name} ${f.size}`) : c.value)));
  let calculado = null;
  const conferir = () => setTimeout(() => {
    const velho = calculado !== null && fotografar() !== calculado;
    for (const aviso of document.querySelectorAll(".desatualizado")) aviso.hidden = !velho;
    $("painel-resultado").classList.toggle("velho", velho);
  });
  // Na captura: o seletor de ano dispara um "change" que não borbulha, e adicionar ou remover item é um clique.
  for (const tipo of ["input", "change", "click"]) document.addEventListener(tipo, conferir, true);
  return {
    fotografar,
    calculado: (foto) => { calculado = foto; conferir(); },
    limpar: () => { calculado = null; conferir(); },
  };
}

// Campo inválido dentro de um bloco recolhido: abre o bloco para o navegador poder mostrar o erro.
document.addEventListener("invalid", (evento) => {
  for (let bloco = evento.target.closest("details"); bloco; bloco = bloco.parentElement.closest("details")) bloco.open = true;
}, true);

// A impressão mostra tudo: abre os blocos recolhidos do resultado e devolve como estavam depois.
let abertosParaImprimir = [];
addEventListener("beforeprint", () => {
  abertosParaImprimir = [...document.querySelectorAll("#painel-resultado details:not([open])")];
  for (const bloco of abertosParaImprimir) bloco.open = true;
});
addEventListener("afterprint", () => {
  for (const bloco of abertosParaImprimir) bloco.open = false;
});

// Aviso de propriedade no rodapé de todas as telas.
document.querySelector(".rodape")?.append(el("p", { className: "aviso",
  textContent: `© ${new Date().getFullYear()} Alava Contabilidade. Sistema de propriedade e uso da Alava.` }));
