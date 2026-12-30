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

// "Sair" encerra a sessão também no servidor. Sem resposta, sai do navegador do mesmo jeito.
async function sairDaConta() {
  try { await pedirAoHub("/api/sair", { method: "POST", signal: AbortSignal.timeout(5000) }); } catch {}
  irParaEntrada();
}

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

// ---------- cabeçalho e menu ----------
// Um só, montado aqui: cada HTML traz apenas <header class="topo">. O menu lateral entra antes dele,
// e o espaço dos dois já é reservado no CSS.
const MENU = [
  { nome: "Calcular", resumo: "Calculadora de CBS, IBS e Imposto Seletivo.", itens: [
    { pagina: "regime-regular.html", nome: "Regime Regular", sobre: "Calcula CBS, IBS e Imposto Seletivo de uma operação. Você informa data, local, CST, classificação e valor de cada item.", desenho: "M6 3h12v18H6zM9 7h6M9 12h.01M12 12h.01M15 12h.01M9 16h.01M12 16h.01M15 16h.01" },
    { pagina: "lote.html", nome: "Planilha", sobre: "Calcula muitos itens de uma vez no Regime Regular. Envie um CSV, uma linha por item, e baixe o resultado.", desenho: "M4 4h16v16H4zM4 10h16M10 4v16" },
    { pagina: "simples.html", nome: "Simples Nacional", sobre: "Calcula CBS e IBS das operações de quem é do Simples, a partir de 2027, com as alíquotas efetivas por anexo.", desenho: "M4 10l2-6h12l2 6M5 10v10h14V10M9 20v-5h6v5" },
  ] },
  { nome: "Empresas", resumo: "Apuração do período e comparação com o Simples.", itens: [
    { pagina: "apuracao.html", nome: "Apuração", sobre: "Mostra o IBS e a CBS a recolher no mês, ano a ano: Regime Regular ou Simples que recolhe por fora.", desenho: "M4 20V4M4 20h16M8 16v-5M12 16V8M16 16v-3" },
    { pagina: "comparativo.html", nome: "Comparar Simples", sobre: "Compara o custo do optante: tudo dentro do Simples ou IBS e CBS recolhidos por fora.", desenho: "M12 4v16M5 7h14M5 7l-3 7h6zM19 7l-3 7h6zM8 20h8" },
  ] },
  { nome: "Ferramentas", resumo: "Códigos, DANFSe e os cálculos já feitos.", itens: [
    { pagina: "consulta.html", nome: "Consulta", sobre: "Procura códigos (NCM, NBS, classificação) e mostra o que o motor oficial diz sobre cada um.", desenho: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4" },
    { pagina: "danfse.html", nome: "DANFSe", sobre: "Gera o PDF de uma NFS-e já emitida, a partir do XML. Não cria nem altera a nota.", desenho: "M7 3h7l4 4v14H7zM14 3v4h4M10 12h5M10 16h5" },
    { pagina: "historico.html", nome: "Histórico", sobre: "Lista os cálculos já feitos, para rever e refazer.", desenho: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2" },
  ] },
];
const DESENHO_INICIO = "M4 11l8-7 8 7M6 10v10h12V10";
const DESENHO_CONFIGURACOES = "M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4";
const DESENHO_USUARIOS = "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2 20c1-4 3.5-5 7-5s6 1 7 5M16 4.5a3.5 3.5 0 0 1 0 6.5M18 15c2 .6 3.3 2.3 4 5";
// O "A" da Alava, usado na logo e no avatar.
const DESENHO_DO_A = [
  "M50 6 Q56 4 60 9 L90 90 Q91 94 86 94 L74 94 Q70 94 69 90 L46 24 Z",
  "M50 6 L58 12 L38 60 L26 60 Z",
  "M22 66 L44 66 L42 72 L19 72 Z",
  "M17 77 L41 77 L39 83 L14 83 Z",
  "M12 88 L38 88 L36 94 L9 94 Z",
];
// Fundos do "A" branco. Sem cor escolhida, o login escolhe um destes, sempre o mesmo para a mesma pessoa.
const CORES_DO_AVATAR = ["#1d6fa5", "#2e7d4f", "#6b3fa0", "#a1501b", "#a23b62", "#0f766e", "#4652b0", "#7a5c0f"];
// Cores do "Trocar cor": escuro, claro, azul claro, ciano, rosa-choque, vermelho, verde, lilás e as de cima.
const PALETA_DO_AVATAR = ["#343538", "#dfe1e7", "#4aa8ff", "#00b8d4", "#ff2d8a", "#e8262d", "#14b85a", "#a97cf0",
  ...CORES_DO_AVATAR];
let meuPerfil = null; // {cor, tem_foto, foto_versao, foto: "blob:…"}; null = o servidor não informou
const PAGINA = location.pathname.split("/").pop() || "index.html";
let filtrosDoAvatar = 0; // cada avatar tem o seu filtro, com id próprio
let numeroDoCampo = 0; // ids de campos e painéis criados pela tela

function svg(tag, atributos, ...filhos) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [nome, valor] of Object.entries(atributos)) e.setAttribute(nome, valor);
  e.append(...filhos);
  return e;
}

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
    svg("svg", { class: "lg-a", x: 0, y: 6, width: 86, height: 86, viewBox: "0 0 100 100" }, ...DESENHO_DO_A.map((d) => svg("path", { d }))),
    svg("text", { class: "lg-lava", x: 80, y: 86, "font-size": 78, textLength: 135, lengthAdjust: "spacingAndGlyphs" }, "lava"),
    rtc);
}

// O "A" do avatar em 3D suave: branco, com duas sombras embaixo e uma "beira" escura por dentro.
function letraDoAvatar() {
  const id = `sombra-do-a-${++filtrosDoAvatar}`;
  const sombra = (dx, dy, desfoque, opacidade, result) => svg("feDropShadow",
    { in: "SourceAlpha", dx, dy, stdDeviation: desfoque, "flood-color": "#000", "flood-opacity": opacidade, result });
  const camada = (entrada) => svg("feMergeNode", { in: entrada });
  const filtro = svg("filter",
    { id, x: "-50%", y: "-50%", width: "200%", height: "200%", "color-interpolation-filters": "sRGB" },
    sombra(2, 3, 1.6, 0.3, "perto"),
    sombra(6, 10, 7, 0.26, "longe"),
    svg("feGaussianBlur", { in: "SourceAlpha", stdDeviation: 1.4, result: "desfocado" }),
    svg("feOffset", { in: "desfocado", dx: -1.6, dy: -2, result: "deslocado" }),
    svg("feComposite", { in: "SourceAlpha", in2: "deslocado", operator: "out", result: "borda" }),
    svg("feFlood", { "flood-color": "#1d2b4a", "flood-opacity": 0.22 }),
    svg("feComposite", { in2: "borda", operator: "in", result: "beira" }),
    svg("feMerge", {}, camada("perto"), camada("longe"), camada("SourceGraphic"), camada("beira")));
  const tracos = DESENHO_DO_A.map((d) => svg("path",
    { d, stroke: "#fff", "stroke-width": 2.6, "stroke-linejoin": "round" }));
  return svg("svg", { viewBox: "0 0 160 160", "aria-hidden": "true" },
    svg("defs", {}, filtro),
    svg("g", { transform: "translate(28 23)" }, svg("g", { filter: `url(#${id})` }, ...tracos)));
}

// Cor guardada de 100 a 459: o número menos 100, no resto da divisão pelo tamanho da paleta, diz a cor.
function fundoDoAvatar(cor, login) {
  if (Number.isInteger(cor) && cor >= 100 && cor < 460) {
    return PALETA_DO_AVATAR[(cor - 100) % PALETA_DO_AVATAR.length];
  }
  const soma = [...String(login)].reduce((total, letra) => (total * 31 + letra.codePointAt(0)) >>> 0, 0);
  return CORES_DO_AVATAR[soma % CORES_DO_AVATAR.length];
}

// Avatar: a foto da pessoa ou, sem foto, o "A" branco da Alava num círculo colorido. Foto e cor
// escolhida só se conhecem de quem está usando (meuPerfil); os demais ficam com a cor do login.
function avatarDe(login, classe = "") {
  const meu = login === lembrar("hubUsuario") ? meuPerfil : null;
  const desenho = letraDoAvatar();
  const circulo = el("span", { className: `avatar ${classe}`.trim() }, desenho);
  circulo.style.backgroundColor = fundoDoAvatar(meu?.cor, login);
  if (meu?.foto) {
    const imagem = el("img", { alt: "", src: meu.foto });
    imagem.onerror = () => imagem.replaceWith(desenho); // foto ilegível: volta o "A"
    desenho.replaceWith(imagem);
  }
  return circulo;
}

// Guarda o perfil novo, redesenha o avatar do topo e avisa as telas (evento "perfil").
function publicarPerfil(perfil) {
  if (meuPerfil?.foto && meuPerfil.foto !== perfil.foto) URL.revokeObjectURL(meuPerfil.foto);
  meuPerfil = perfil;
  $("quem")?.querySelector(".avatar").replaceWith(avatarDe(lembrar("hubUsuario")));
  document.dispatchEvent(new Event("perfil"));
}

// A foto é pedida com o token (um <img src> não o enviaria) e mostrada por um endereço blob:.
// Servidor sem essas rotas, ou fora do ar: fica o avatar padrão.
async function carregarPerfil() {
  try {
    const resposta = await pedirAoHub("/api/eu/perfil");
    if (!resposta.ok) return;
    const perfil = await resposta.json();
    let foto = "";
    if (perfil.tem_foto) {
      const imagem = await pedirAoHub(`/api/eu/foto?v=${encodeURIComponent(perfil.foto_versao ?? "")}`);
      if (imagem.ok) foto = URL.createObjectURL(await imagem.blob());
    }
    publicarPerfil({ ...perfil, foto });
  } catch { /* sem perfil: nada muda na tela */ }
}

// Traz a escolha do Hub. Se mudou desde a última visita, a tela recarrega uma vez, já com ela.
async function atualizarEstimativa() {
  try {
    const resposta = await pedirAoHub("/api/estimativa-ibs");
    if (!resposta.ok) return;
    const { ibs_cheio: valor } = await resposta.json();
    if (valor === String(IBS_CHEIO)) return;
    guardar("hubIbsCheio", valor);
    // Sem armazenamento no navegador, recarregar não adiantaria e repetiria sem parar.
    if (lembrar("hubIbsCheio") === valor) location.reload();
  } catch { /* Hub fora do ar: fica a última escolha conhecida */ }
}

// Botão que abre um painel (grupos do menu no topo e conta): fecha com Esc, clique fora ou saindo com o Tab.
function suspenso(caixa, botao, painel) {
  painel.id ||= `painel-${++numeroDoCampo}`;
  botao.setAttribute("aria-controls", painel.id);
  const mostrar = (sim) => {
    caixa.classList.toggle("aberto", sim);
    botao.setAttribute("aria-expanded", String(sim));
  };
  const aberto = () => caixa.classList.contains("aberto");
  mostrar(false);
  botao.onclick = () => mostrar(!aberto());
  document.addEventListener("click", (evento) => { if (!caixa.contains(evento.target)) mostrar(false); }, true);
  caixa.addEventListener("click", (evento) => { if (evento.target.closest("a")) mostrar(false); });
  caixa.addEventListener("focusout", (evento) => {
    if (evento.relatedTarget && !caixa.contains(evento.relatedTarget)) mostrar(false);
  });
  document.addEventListener("keydown", (evento) => {
    if (evento.key !== "Escape" || !aberto()) return;
    mostrar(false);
    botao.focus();
  });
  // Trocar o modo do menu ou voltar pelo navegador deixa tudo fechado.
  document.addEventListener("menu", () => mostrar(false));
  addEventListener("pageshow", () => mostrar(false));
  return mostrar;
}

// No menu do topo, o grupo abre só de passar o mouse (no toque e no teclado continua no clique).
function abrirAoPassar(grupo, botao, mostrar) {
  let porMouse = false;
  let espera = 0; // atraso para fechar: dá tempo de levar o mouse do botão à lista
  grupo.addEventListener("pointerenter", (evento) => {
    if (evento.pointerType !== "mouse" || document.documentElement.getAttribute("data-menu") !== "topo") return;
    clearTimeout(espera);
    porMouse = true;
    document.dispatchEvent(new Event("menu")); // fecha o que estiver aberto
    mostrar(true);
  });
  grupo.addEventListener("pointerleave", () => {
    if (!porMouse) return;
    porMouse = false;
    espera = setTimeout(() => mostrar(false), 250);
  });
  // Clicar no nome com o mouse em cima não fecha o que o próprio mouse abriu.
  botao.onclick = () => mostrar(porMouse || !grupo.classList.contains("aberto"));
}

// Menu lateral, recolhido (só ícones) ou no topo. A escolha fica em "hubMenu"; o <head> de cada tela
// já a aplica em data-menu no <html>, para nada saltar. No celular nada disso vale (estilo.css).
function prepararModoDoMenu(menu, recolher) {
  const raiz = document.documentElement;
  const escolha = () => raiz.getAttribute("data-menu") || "lateral";
  function pintar(modo) {
    if (modo === "recolhido" || modo === "topo") raiz.setAttribute("data-menu", modo);
    else raiz.removeAttribute("data-menu");
    // No topo, em tela média, alguns nomes somem: aparecem na dica do mouse. No recolhido o nome abre ao lado.
    for (const a of menu.querySelectorAll("a")) {
      if (escolha() === "topo") a.title = a.textContent;
      else a.removeAttribute("title");
    }
    recolher.querySelector(".rotulo").textContent = escolha() === "recolhido" ? "Expandir menu" : "Recolher menu";
    document.dispatchEvent(new Event("menu"));
  }
  const aplicar = (modo) => { guardar("hubMenu", modo); pintar(modo); };
  recolher.onclick = () => aplicar(escolha() === "recolhido" ? "lateral" : "recolhido");
  addEventListener("storage", (evento) => { if (evento.key === "hubMenu") pintar(evento.newValue); });
  // A tela Configurações usa a mesma escolha.
  window.menuDaTela = { escolha, aplicar };
  pintar(lembrar("hubMenu"));
}

// No celular o menu fica fechado atrás do botão "Menu" e abre a lista inteira (estilo.css).
function prepararMenuDoCelular(lateral, menu) {
  menu.id = "menu-principal";
  const botao = el("button", { type: "button", className: "abrir-menu" },
    icone("icone-menu", ["path", { d: "M4 6h16M4 12h16M4 18h16" }]), "Menu");
  botao.setAttribute("aria-controls", menu.id);
  const mostrar = (aberto) => {
    lateral.classList.toggle("aberto", aberto);
    botao.setAttribute("aria-expanded", String(aberto));
  };
  const aberto = () => lateral.classList.contains("aberto");
  mostrar(false);
  botao.onclick = () => mostrar(!aberto());
  menu.before(botao);
  // Fecha ao escolher, tocar fora, sair com o Tab, apertar Esc ou alargar a janela.
  menu.addEventListener("click", (evento) => { if (evento.target.closest("a")) mostrar(false); });
  document.addEventListener("click", (evento) => { if (aberto() && !lateral.contains(evento.target)) mostrar(false); }, true);
  lateral.addEventListener("focusout", (evento) => {
    if (evento.relatedTarget && !lateral.contains(evento.relatedTarget)) mostrar(false);
  });
  document.addEventListener("keydown", (evento) => {
    if (evento.key !== "Escape" || !aberto()) return;
    mostrar(false);
    botao.focus();
  });
  matchMedia("(max-width: 760px)").addEventListener("change", () => mostrar(false));
  // Voltando pelo navegador, a página volta com o menu fechado.
  addEventListener("pageshow", () => mostrar(false));
}

function montarCabecalho() {
  const topo = document.querySelector(".topo");
  const marca = el(naEntrada ? "span" : "a", { className: "marca" }, logoAlava(),
    el("span", { className: "significado", textContent: "Reforma Tributária do Consumo" }));
  marca.setAttribute("aria-label", "Alava RTC: Reforma Tributária do Consumo");
  if (naEntrada) marca.setAttribute("role", "img");
  if (!naEntrada) marca.href = "index.html";
  const tema = el("button", { id: "tema", type: "button", className: "icone" },
    icone("icone-lua", ["path", { d: "M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8z" }]),
    icone("icone-sol", ["circle", { cx: 12, cy: 12, r: 4 }],
      ["path", { d: "M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" }]));
  const conta = el("div", { className: "conta" });
  if (naEntrada) {
    conta.append(tema);
    topo.append(marca, conta);
    return;
  }

  const item = (pagina, nome, desenho) =>
    ligacao(pagina, pagina === PAGINA ? "page" : "", icone("icone-menu", ["path", { d: desenho }]),
      el("span", { className: "rotulo", textContent: nome }));
  const grupos = MENU.map(({ nome, itens }) => {
    const titulo = el("span", { className: "grupo-nome", textContent: nome });
    titulo.setAttribute("aria-hidden", "true");
    // No modo topo o título vira botão e os itens, um painel suspenso.
    const botao = el("button", { type: "button", className: "grupo-botao" }, nome,
      icone("icone-menu", ["path", { d: "M7 10l5 5 5-5" }]));
    const lista = el("div", { className: "grupo-itens" }, ...itens.map((i) => item(i.pagina, i.nome, i.desenho)));
    const grupo = el("div", { className: "grupo" }, titulo, botao, lista);
    grupo.classList.toggle("atual", itens.some((i) => i.pagina === PAGINA));
    grupo.setAttribute("role", "group");
    grupo.setAttribute("aria-label", nome);
    abrirAoPassar(grupo, botao, suspenso(grupo, botao, lista));
    return grupo;
  });
  const usuarios = item("admin.html", "Usuários", DESENHO_USUARIOS);
  usuarios.id = "link-admin";
  // "Usuários" só aparece para administradores e só no Hub: no Pages a tela de administração não existe.
  usuarios.hidden = !(PAGINA === "admin.html" || (!noPages && lembrar("hubAdmin") === "1"));
  const recolher = el("button", { type: "button", className: "recolher" },
    icone("icone-menu", ["path", { d: "M4 4h16v16H4zM9 4v16M16 9l-3 3 3 3" }]), el("span", { className: "rotulo" }));
  const fim = el("div", { className: "menu-fim" },
    usuarios, item("configuracoes.html", "Configurações", DESENHO_CONFIGURACOES), recolher);
  const menu = el("nav", { className: "menu" }, item("index.html", "Início", DESENHO_INICIO), ...grupos, fim);
  menu.setAttribute("aria-label", "Menu principal");
  const lateral = el("aside", { className: "lateral" }, marca, menu);
  const principal = document.querySelector("main");
  principal.id ||= "principal";
  principal.tabIndex = -1;
  topo.before(el("a", { className: "pular", href: `#${principal.id}`, textContent: "Pular para o conteúdo" }), lateral);

  const login = lembrar("hubUsuario");
  const quem = el("button", { id: "quem", type: "button", title: "Sua conta" }, avatarDe(login),
    el("span", { className: "identidade" }, el("b", { textContent: login || "Minha conta" }),
      el("small", { textContent: lembrar("hubAdmin") === "1" ? "Administrador" : "Usuário" })));
  const minhaConta = ligacao("configuracoes.html#conta", "",
    icone("icone-menu", ["path", { d: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c1-4 4-6 8-6s7 2 8 6" }]), "Minha conta");
  const sair = el("button", { id: "sair", type: "button", onclick: sairDaConta },
    icone("icone-menu", ["path", { d: "M9 4H5v16h4M14 8l4 4-4 4M18 12H9" }]), "Sair");
  const painel = el("div", { className: "suspenso-painel" }, minhaConta, sair);
  const daConta = el("div", { className: "da-conta" }, quem, painel);
  suspenso(daConta, quem, painel);
  conta.append(tema, daConta);
  topo.append(conta);

  prepararModoDoMenu(menu, recolher);
  prepararMenuDoCelular(lateral, menu);
}
montarCabecalho();
const perfilPronto = naEntrada ? Promise.resolve() : carregarPerfil();
if (!naEntrada) atualizarEstimativa();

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
// de 10,5% e IBS cheio escolhido em Configurações (17,7% ou 18,7%), dos quais 10% a 40% de 2029 a 2032.
// Fornecedor do Simples (exemplo): Anexo I, 3ª faixa, efetiva de 7,49%, partilha da LC 214.
const PRIMEIRO_ANO_COM_ALIQUOTA = 2027;
const ULTIMO_ANO_OFICIAL = 2028;
// A escolha vale para todos e mora no Hub; o navegador guarda a última para as telas já abrirem com ela.
const IBS_CHEIO = lembrar("hubIbsCheio") === "18.7" ? 18.7 : 17.7;
const ibsCheioEscrito = String(IBS_CHEIO).replace(".", ",");
// Metade para o estado e metade para o município, na fração que já entrou em cada ano.
const IBS_CHEIO_ESTIMADO = Object.fromEntries(Object.entries({ 2029: 0.1, 2030: 0.2, 2031: 0.3, 2032: 0.4, 2033: 1 })
  .map(([ano, parte]) => [ano, String(Number((IBS_CHEIO * parte / 2).toFixed(4)))]));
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

// Fonte dos 17,7% e do número mais novo: Resolução CGIBS nº 14/2026, que cita os dois.
const BASE_DA_ESTIMATIVA = `Base: CBS de 10,5% (referência de 2027, Resolução do Senado 61/2026) e IBS cheio de ${ibsCheioEscrito}%, ${IBS_CHEIO === 18.7
  ? "a estimativa atualizada citada na Resolução CGIBS 14/2026 (a de 2024 era de 17,7%)"
  : "a parte dele na estimativa de 26,5% do Ministério da Fazenda (2024); a Resolução CGIBS 14/2026 já usa uma mais nova, de 18,7%"}; de 2029 a 2032 entram 10%, 20%, 30% e 40% do IBS.`;

// Notas fixas das telas de Apuração e Comparar.
document.querySelectorAll(".base-do-ibs").forEach((trecho) => {
  const em = (ano) => IBS_CHEIO_ESTIMADO[ano] * 2;
  trecho.textContent = `IBS de ${String(Number(em(2029).toFixed(4))).replace(".", ",")}% em 2029 e ${ibsCheioEscrito}% em 2033, a estimativa ${IBS_CHEIO === 18.7 ? "atualizada" : "de 2024"} escolhida em Configurações`;
});

function origemDasAliquotas(ano) {
  if (ano === 2026) return "2026 é o ano de teste: o motor aplica CBS 0,9% e IBS 0,1%, sem você informar alíquota.";
  if (ano < 2026) return "";
  if (ano <= ULTIMO_ANO_OFICIAL) {
    return "Para 2027 e 2028: CBS 10,4% (referência de 10,5% da Resolução do Senado 61/2026, menos 0,1 ponto da LC 214, art. 347) e IBS 0,05% + 0,05% (art. 344). Vale salvo lei federal com alíquota própria.";
  }
  return `Estimativa: ainda não há alíquota fixada para ${ano}. ${BASE_DA_ESTIMATIVA} Troque pela oficial quando sair.`;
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
  // De 2029 em diante as alíquotas ainda não são oficiais: a lista avisa que é estimativa.
  const escolha = el("select", {}, ...[2026, 2027, 2028, 2029, 2030, 2031, 2032, 2033].map((ano) =>
    el("option", { value: String(ano), textContent: ano > ULTIMO_ANO_OFICIAL ? `${ano} (estimativa)` : String(ano) })));
  escolha.setAttribute("aria-label", "Ano do cálculo");
  const grupo = el("div", { className: "seletor-ano" }, el("span", { textContent: "Ano" }), escolha);
  document.querySelector(".topo .conta").before(grupo);
  const sincronizar = () => {
    const ano = Number(data.value.slice(0, 4));
    escolha.value = String(ano); // ano fora da lista deixa a caixa em branco
    if (ano !== anterior) { anterior = ano; aoMudarAno(ano); }
  };
  escolha.onchange = () => {
    guardar("hubAno", escolha.value);
    data.value = noAno(escolha.value, data.value || hojeLocal());
    data.dispatchEvent(new Event("change"));
  };
  data.addEventListener("change", sincronizar);
  data.value = noAno(lembrar("hubAno") || hojeLocal().slice(0, 4), hojeLocal());
  sincronizar();
  return sincronizar;
}

// ---------- tema ----------
// Clique alterna claro/escuro; com o mouse em cima (ou seta para baixo) abre o menu Claro / Escuro /
// Automático; no toque, o toque abre o menu. A escolha fica em "hubTema" neste navegador; o que
// vale na tela (claro ou escuro) fica em data-theme no <html>.
(function prepararTema() {
  const raiz = document.documentElement;
  const sistema = matchMedia("(prefers-color-scheme: dark)");
  const botao = $("tema");
  const OPCOES = [
    ["light", "Claro", "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M19.1 4.9l-1.4 1.4M6.3 17.7l-1.4 1.4"],
    ["dark", "Escuro", "M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"],
    ["auto", "Automático", "M3 4h18v12H3zM8 20h8M12 16v4"],
  ];
  const lida = () => { const t = lembrar("hubTema"); return t === "light" || t === "dark" ? t : "auto"; };
  let escolha = lida();
  let menu = null;
  let espera = 0; // atraso para fechar: dá tempo de levar o mouse do botão ao menu
  let toque = false; // o último aperto no botão foi com dedo ou caneta
  let clicado = false; // depois do clique, só volta a abrir quando o mouse sair do botão

  function pintar() {
    raiz.setAttribute("data-theme", escolha === "auto" ? (sistema.matches ? "dark" : "light") : escolha);
    document.dispatchEvent(new Event("tema"));
    const outro = raiz.getAttribute("data-theme") === "dark" ? "claro" : "escuro";
    botao.setAttribute("aria-label", `Tema: ${OPCOES.find((o) => o[0] === escolha)[1].toLowerCase()}. Mudar para ${outro}; seta para baixo abre as opções`);
  }

  function aplicar(nova) {
    escolha = nova;
    guardar("hubTema", nova);
    if (document.startViewTransition && !matchMedia("(prefers-reduced-motion: reduce)").matches) document.startViewTransition(pintar).ready.catch(() => {}); // troca em sequência pula a animação
    else pintar();
  }

  function fechar(devolverFoco) {
    clearTimeout(espera);
    if (!menu) return;
    menu.remove();
    menu = null;
    botao.setAttribute("aria-expanded", "false");
    if (devolverFoco) botao.focus();
  }

  function abrir(focar) {
    fechar(false);
    menu = el("div", { className: "tema-menu" }, ...OPCOES.map(([valor, nome, desenho]) => {
      const texto = el("span", {}, nome);
      if (valor === "auto") texto.append(el("small", { textContent: "segue o computador" }));
      const marcado = el("b", { textContent: "✓" });
      marcado.setAttribute("aria-hidden", "true");
      const opcao = el("button", { type: "button", tabIndex: -1, onclick: () => { fechar(true); aplicar(valor); } },
        icone("icone-menu", ["path", { d: desenho }]), texto, marcado);
      opcao.setAttribute("role", "menuitemradio");
      opcao.setAttribute("aria-checked", String(valor === escolha));
      return opcao;
    }));
    menu.setAttribute("role", "menu");
    menu.setAttribute("aria-label", "Tema");
    menu.addEventListener("keydown", (evento) => {
      const itens = [...menu.children];
      const n = itens.indexOf(document.activeElement);
      if (evento.key === "Tab") return fechar(true);
      const destino = { ArrowDown: n + 1, ArrowUp: n - 1, Home: 0, End: itens.length - 1 }[evento.key];
      if (destino === undefined) return;
      evento.preventDefault();
      itens[(destino + itens.length) % itens.length].focus();
    });
    menu.addEventListener("pointerenter", () => clearTimeout(espera));
    menu.addEventListener("pointerleave", fecharDepois);
    document.body.append(menu);
    const r = botao.getBoundingClientRect();
    menu.style.top = `${r.bottom + 6}px`;
    menu.style.left = `${Math.max(8, Math.min(r.right - menu.offsetWidth, raiz.clientWidth - menu.offsetWidth - 8))}px`;
    botao.setAttribute("aria-expanded", "true");
    if (focar) menu.querySelector('[aria-checked="true"]').focus();
  }

  function fecharDepois(evento) {
    if (evento.pointerType !== "mouse") return;
    clearTimeout(espera);
    espera = setTimeout(() => fechar(menu?.contains(document.activeElement)), 300);
  }

  botao.setAttribute("aria-haspopup", "menu");
  botao.setAttribute("aria-expanded", "false");
  botao.addEventListener("pointerenter", (evento) => {
    if (evento.pointerType !== "mouse" || clicado) return;
    clearTimeout(espera);
    if (!menu) abrir(false);
  });
  botao.addEventListener("pointerleave", fecharDepois);
  botao.addEventListener("pointerdown", (evento) => { toque = evento.pointerType !== "mouse"; });
  botao.addEventListener("keydown", (evento) => {
    toque = false;
    if (evento.key !== "ArrowDown") return;
    evento.preventDefault();
    abrir(true);
  });
  // Por coordenadas: durante a troca de tema o alvo do ponteiro vira o <html>.
  document.addEventListener("pointermove", (evento) => {
    if (!clicado) return;
    const r = botao.getBoundingClientRect();
    if (evento.clientX < r.left || evento.clientX > r.right || evento.clientY < r.top || evento.clientY > r.bottom) clicado = false;
  });
  botao.onclick = (evento) => {
    if (toque) return menu ? fechar(true) : abrir(true);
    fechar(false);
    clicado = evento.detail > 0; // pelo teclado não há mouse para esperar
    aplicar(raiz.getAttribute("data-theme") === "dark" ? "light" : "dark");
  };
  document.addEventListener("click", (evento) => {
    if (menu && !menu.contains(evento.target) && !botao.contains(evento.target)) fechar(false);
  }, true);
  document.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape" && menu) { evento.preventDefault(); fechar(menu.contains(document.activeElement) || document.activeElement === botao); }
  });
  addEventListener("resize", () => fechar(false));
  addEventListener("scroll", () => fechar(false), { passive: true });
  // A tela Configurações usa a mesma escolha.
  window.temaDaTela = { escolha: () => escolha, aplicar };
  sistema.addEventListener("change", pintar);
  addEventListener("storage", (evento) => {
    if (evento.key === "hubTema") { escolha = lida(); pintar(); }
  });
  pintar();
})();

// Brilho que segue o mouse: atrás dos blocos no fundo e, sobre um bloco, passa para dentro dele.
// Só com mouse, sem "reduzir movimento" e se não foi desligado em Configurações. O do fundo é um elemento só, movido por transform.
(function prepararBrilho() {
  const semMovimento = matchMedia("(prefers-reduced-motion: reduce)");
  const fundo = el("div", { className: "brilho-fundo" });
  fundo.setAttribute("aria-hidden", "true");
  document.body.append(fundo);
  let cartao = null;
  let ponteiro = null;
  let quadro = 0;

  function acender(novo) {
    if (novo === cartao) return;
    cartao?.classList.remove("aceso");
    novo?.classList.add("aceso");
    cartao = novo;
  }

  function apagar() {
    cancelAnimationFrame(quadro);
    quadro = 0;
    acender(null);
    fundo.classList.remove("aceso");
  }

  function desenhar() {
    quadro = 0;
    const { clientX: x, clientY: y, target } = ponteiro;
    acender(target.closest?.("section, details.bloco, .barra, .total") ?? null);
    fundo.style.transform = `translate3d(${x}px, ${y}px, 0)`;
    fundo.classList.toggle("aceso", !target.closest?.(".lateral"));
    fundo.classList.toggle("atras", cartao !== null);
    if (!cartao) return;
    const r = cartao.getBoundingClientRect();
    cartao.style.setProperty("--x", `${x - r.left}px`);
    cartao.style.setProperty("--y", `${y - r.top}px`);
  }

  document.addEventListener("pointermove", (evento) => {
    if (evento.pointerType !== "mouse" || semMovimento.matches || lembrar("hubBrilho") === "0") return apagar();
    ponteiro = evento;
    quadro ||= requestAnimationFrame(desenhar);
  }, { passive: true });
  document.documentElement.addEventListener("pointerleave", apagar);
  // Clique em área vazia: o brilho pulsa dali. Nunca em controle, tabela, cartão ou menu.
  document.addEventListener("pointerdown", (evento) => {
    if (evento.button !== 0 || evento.pointerType !== "mouse" || semMovimento.matches || lembrar("hubBrilho") === "0") return;
    if (evento.target.closest("a, button, input, select, textarea, label, summary, table, dialog, section, details, .barra, .total, .lateral, .tema-menu, .suspenso-painel")) return;
    const pulso = el("div", { className: "brilho-pulso", onanimationend: () => pulso.remove() });
    pulso.setAttribute("aria-hidden", "true");
    pulso.style.left = `${evento.clientX}px`;
    pulso.style.top = `${evento.clientY}px`;
    document.body.append(pulso);
  }, { passive: true });
})();

// UF e município padrão (tela Configurações), nas telas que têm esses campos. Rodando aqui, antes
// do script da tela, exemplos carregados e pedidos reabertos continuam mandando.
(function aplicarPadroes() {
  const uf = lembrar("hubUF");
  const municipio = lembrar("hubMunicipio");
  if (!/^[A-Z]{2}$/.test(uf) || !/^\d{7}$/.test(municipio)) return;
  for (const [id, valor] of [["uf", uf], ["municipio", municipio]]) {
    if ($(id)) $(id).value = $(id).defaultValue = valor;
  }
})();

// Legenda abaixo dos campos: diz qual UF e município o cálculo está usando e de onde vieram.
(function legendaDoLocal() {
  const uf = $("uf");
  const municipio = $("municipio");
  if (!uf || !municipio) return;
  const texto = el("span");
  const nota = el("p", { className: "nota" }, texto,
    el("a", { href: "configuracoes.html", textContent: "Mudar o padrão em Configurações" }));
  (municipio.closest(".grade") ?? municipio.parentElement).after(nota);

  function escrever() {
    const sigla = uf.value.trim().toUpperCase();
    const codigo = municipio.value.trim();
    const salvo = lembrar("hubUF") && lembrar("hubMunicipio");
    const padrao = salvo ? [lembrar("hubUF"), lembrar("hubMunicipio")] : ["RJ", "3304557"];
    const origem = sigla !== padrao[0] || codigo !== padrao[1] ? "Usando"
      : salvo ? "Usando o seu padrão salvo:" : "Usando o padrão do sistema:";
    const nome = codigo === "3304557" ? "Rio de Janeiro (3304557)" : codigo || "não informado";
    texto.textContent = `${origem} UF ${sigla || "não informada"}, município ${nome}. `;
  }
  for (const evento of ["input", "change", "click", "reset"]) {
    document.addEventListener(evento, () => setTimeout(escrever));
  }
  window.addEventListener("load", escrever);
  setTimeout(escrever);
})();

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
