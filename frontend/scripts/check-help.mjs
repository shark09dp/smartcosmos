/**
 * Confere os guias de ajuda contra o resto do app (padrão do mestre_erp). Roda no CI: `npm run check:help`.
 * Falha se: um guia citar rota/aba inexistente; slug repetido ou inválido; corpo ausente ou sem `export default blocks;`;
 * `module` diferente da pasta; item do menu lateral sem nenhum guia ligado (cobertura obrigatória).
 * Leitura por texto (sem compilar): os arquivos de ajuda seguem um formato regular de propósito.
 */
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";

const SRC = resolve(import.meta.dirname, "..", "src");
const APP = join(SRC, "app");
const MODULES = join(SRC, "modules");
const errors = [];
const fail = (msg) => errors.push(msg);
const read = (p) => readFileSync(p, "utf8");

// Rotas: pastas com page.tsx; grupos "(x)" não entram na URL; "[x]" casa com qualquer segmento.
const routes = []; // { pattern: RegExp, path, file }
(function walk(dir, segs) {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) walk(p, /^\(.*\)$/.test(name) ? segs : [...segs, name]);
    else if (name === "page.tsx") {
      const path = "/" + segs.join("/");
      const pattern = new RegExp("^" + (segs.length ? segs.map((s) => "/" + (/^\[.*\]$/.test(s) ? "[^/]+" : s)).join("") : "/") + "$");
      routes.push({ pattern, path, file: p });
    }
  }
})(APP, []);
const routeOf = (path) => routes.find((r) => r.pattern.test(path));

// Abas conhecidas: `const TABS = ["a", "b"] as const` na página da rota.
const tabsIn = (file) => {
  const m = read(file).match(/const TABS = \[([^\]]*)\] as const/);
  return m ? [...m[1].matchAll(/"([a-z0-9-]+)"/g)].map((x) => x[1]) : [];
};
const tabsOf = (path) => {
  const r = routeOf(path);
  return r ? tabsIn(r.file) : [];
};
// Contexto da ajuda casa por prefixo (help/registry.ts): "/processar" + aba vale também em "/processar/[id]?tab=".
const contextTabsOf = (route) =>
  routes.filter((r) => r.path === route || r.path.startsWith(route === "/" ? "/" : `${route}/`)).flatMap((r) => tabsIn(r.file));

function checkHref(where, href) {
  const [path, query] = href.split("#")[0].split("?");
  if (!routeOf(path)) return fail(`${where}: rota inexistente "${path}"`);
  const tab = query?.match(/(?:^|&)tab=([a-z0-9-]+)/)?.[1];
  if (tab && !tabsOf(path).includes(tab)) fail(`${where}: aba inexistente "${path}?tab=${tab}"`);
}

const navHrefs = new Set();
const allContexts = [];

for (const moduleKey of readdirSync(MODULES).filter((d) => existsSync(join(MODULES, d, "manifest.ts")))) {
  const manifest = read(join(MODULES, moduleKey, "manifest.ts"));
  for (const m of manifest.matchAll(/\bhref: "([^"]+)"/g)) {
    navHrefs.add(m[1]);
    checkHref(`${moduleKey}/manifest`, m[1]);
  }
  const helpDir = join(MODULES, moduleKey, "help");
  if (!existsSync(join(helpDir, "index.ts"))) {
    fail(`${moduleKey}: módulo sem help/index.ts`);
    continue;
  }
  if (!/\bhelp,?\s*\n/.test(manifest) && !/\bhelp:\s*\w+/.test(manifest)) fail(`${moduleKey}: o manifesto não declara "help"`);
  const index = read(join(helpDir, "index.ts"));
  const parts = index.split(/\n\s*\{\s*\n\s*slug:/).slice(1);
  if (!parts.length) fail(`${moduleKey}: nenhum guia em help/index.ts`);
  const slugs = new Set();
  for (const part of parts) {
    const slug = part.match(/^\s*"([^"]+)"/)?.[1];
    const where = `${moduleKey}/${slug}`;
    if (!slug || !/^[a-z0-9]+(-[a-z0-9]+)*$/.test(slug)) {
      fail(`${moduleKey}: slug inválido ${JSON.stringify(slug)}`);
      continue;
    }
    if (slugs.has(slug)) fail(`${where}: slug repetido`);
    slugs.add(slug);
    if (part.match(/module:\s*"([^"]+)"/)?.[1] !== moduleKey) fail(`${where}: "module" não bate com a pasta "${moduleKey}"`);
    for (const field of ["title", "summary", "estimatedMinutes", "keywords", "contexts", "body"]) {
      if (!new RegExp(`\\b${field}:`).test(part)) fail(`${where}: falta o campo "${field}"`);
    }
    if (!part.includes(`import("./guides/${slug}")`)) fail(`${where}: o corpo precisa ser import("./guides/${slug}")`);
    if (!existsSync(join(helpDir, "guides", `${slug}.ts`))) fail(`${where}: arquivo de corpo ausente (guides/${slug}.ts)`);
    for (const m of part.matchAll(/\{\s*route:\s*"([^"]+)"(?:,\s*tab:\s*"([^"]+)")?(?:,\s*exact:\s*true)?\s*\}/g)) {
      const [, route, tab] = m;
      allContexts.push({ route, tab, exact: /exact:\s*true/.test(m[0]) });
      if (!routes.some((r) => r.path === route || r.path.startsWith(route === "/" ? "/" : `${route}/`))) fail(`${where}: contexto com rota inexistente "${route}"`);
      if (tab && !contextTabsOf(route).includes(tab)) fail(`${where}: contexto com aba inexistente "${route}?tab=${tab}"`);
    }
    for (const m of part.matchAll(/href:\s*"([^"]+)"/g)) checkHref(where, m[1]);
  }
  const guidesDir = join(helpDir, "guides");
  for (const f of existsSync(guidesDir) ? readdirSync(guidesDir).filter((x) => x.endsWith(".ts")) : []) {
    if (!slugs.has(f.replace(/\.ts$/, ""))) fail(`${moduleKey}/guides/${f}: guia sem entrada em help/index.ts`);
    const body = read(join(guidesDir, f));
    for (const m of body.matchAll(/href:\s*"([^"]+)"/g)) checkHref(`${moduleKey}/${f}`, m[1]);
    if (!/export default blocks;/.test(body)) fail(`${moduleKey}/guides/${f}: falta "export default blocks;"`);
  }
}

// Cobertura: todo item do menu lateral precisa de ao menos um guia ligado à tela (rota e aba).
for (const href of navHrefs) {
  const [path, query] = href.split("?");
  const tab = query?.match(/(?:^|&)tab=([a-z0-9-]+)/)?.[1] ?? null;
  const covered = allContexts.some(
    (c) => (path === c.route || (!c.exact && c.route !== "/" && path.startsWith(`${c.route}/`))) && (!c.tab || c.tab === tab),
  );
  if (!covered) fail(`cobertura: o item de menu "${href}" não tem nenhum guia ligado (declare um contexto { route, tab })`);
}

if (errors.length) {
  console.error(`check:help falhou (${errors.length}):\n- ${errors.join("\n- ")}`);
  process.exit(1);
}
console.log(`check:help ok: ${routes.length} rotas, ${navHrefs.size} itens de menu, ${allContexts.length} contextos de guia conferidos.`);
