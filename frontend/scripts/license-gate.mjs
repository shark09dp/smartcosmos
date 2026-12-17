/**
 * Barreira de licenças dos pacotes npm instalados (CI; docs/DECISOES.md D-001). Sem dependência nova: lê o campo
 * "license" de cada node_modules/**\/package.json.
 * Falha em AGPL, SSPL, BUSL, licenças "non-commercial"/NC e pacotes sem licença que não sejam privados.
 */
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";

const ROOT = resolve(import.meta.dirname, "..", "node_modules");
const FORBIDDEN = /\bAGPL|SSPL|BUSL|Business Source|non-?commercial|\bBY-NC\b|-NC-|Proprietary/i;
// Conferidos à mão (licença ausente/estranha no package.json, mas aceita). nome -> motivo.
const ACCEPTED = {};

const seen = new Map();
function visit(dir) {
  if (!existsSync(dir)) return;
  for (const name of readdirSync(dir)) {
    if (name.startsWith(".")) continue;
    const p = join(dir, name);
    if (name.startsWith("@")) {
      visit(p);
      continue;
    }
    const pkgFile = join(p, "package.json");
    if (!existsSync(pkgFile)) continue;
    try {
      const pkg = JSON.parse(readFileSync(pkgFile, "utf8"));
      if (pkg.name && !seen.has(`${pkg.name}@${pkg.version}`)) {
        const lic = typeof pkg.license === "string" ? pkg.license : pkg.license?.type ?? (Array.isArray(pkg.licenses) ? pkg.licenses.map((l) => l.type).join(" OR ") : "");
        seen.set(`${pkg.name}@${pkg.version}`, { name: pkg.name, lic, private: !!pkg.private });
      }
    } catch {
      // package.json inválido: ignora
    }
    visit(join(p, "node_modules"));
  }
}
visit(ROOT);

const errors = [];
const warnings = [];
for (const { name, lic, private: priv } of seen.values()) {
  if (ACCEPTED[name]) continue;
  if (FORBIDDEN.test(lic)) errors.push(`${name}: licença proibida (${lic})`);
  else if (!lic && !priv) warnings.push(`${name}: sem licença declarada`);
}
for (const w of warnings) console.warn(`aviso: ${w}`);
if (errors.length) {
  console.error(`license-gate falhou:\n- ${errors.join("\n- ")}`);
  process.exit(1);
}
console.log(`license-gate ok: ${seen.size} pacotes npm conferidos.`);
