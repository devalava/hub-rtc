// Quando a tela é servida pelo próprio Hub, a API é o mesmo endereço.
// No GitHub Pages (outro domínio) o endereço do Hub é informado e lembrado no navegador.
const noPages = location.hostname.endsWith("github.io");
// Hub de testes publicado pelo Tailscale Funnel; pode ser trocado no campo "Servidor da API".
const HUB_PADRAO = "https://office-mscx.tailbf5033.ts.net";
const $ = (id) => document.getElementById(id);
const guardar = (chave, valor) => { try { localStorage.setItem(chave, valor); } catch {} };
const lembrar = (chave) => { try { return localStorage.getItem(chave) || ""; } catch { return ""; } };
const baseApi = () => (noPages ? $("api").value.trim().replace(/\/$/, "") : "");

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

if ($("sair")) {
  $("quem").textContent = lembrar("hubUsuario");
  $("sair").onclick = irParaEntrada;
}

// "Usuários" só aparece para administradores e só no Hub: no Pages a tela de administração não existe.
if ($("link-admin") && !noPages && lembrar("hubAdmin") === "1") $("link-admin").hidden = false;

// Cria elementos sem interpretar HTML: o texto vindo do motor nunca vira marcação.
function el(tag, props = {}, ...filhos) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...filhos);
  return e;
}

// Número digitado em português ou com ponto decimal: "19.012,73" e "19012.73" viram "19012.73".
function decimal(texto) {
  const v = String(texto ?? "").trim();
  return v.includes(",") ? v.replace(/\./g, "").replace(",", ".") : v;
}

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

const MENSAGEM_SEM_HUB = "Não consegui falar com o servidor do Hub. Confira o endereço e se ele está no ar.";

// Mostra o campo do endereço do Hub quando a tela está no GitHub Pages.
function prepararServidor(aoMudar) {
  if (noPages) {
    $("servidor").hidden = false;
    $("api").value = new URLSearchParams(location.search).get("api") || lembrar("api") || HUB_PADRAO;
    $("api").required = true;
    $("api").onchange = () => { mostrarVersoes(); aoMudar(); };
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
    partes.push(`Hub v${hub.versao}${build}`);
  } else {
    partes.push("Hub fora do ar ou inacessível");
  }
  if (tela && hub && tela.versao !== hub.versao) {
    partes.push("Tela e Hub em versões diferentes: recarregue com Ctrl+F5 ou atualize o Hub (docker compose up -d --build)");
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
  const etiqueta = el("label", { textContent: rotulo });
  etiqueta.dataset.curto = curto;
  return el("div", { className: classe }, etiqueta, controle);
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
