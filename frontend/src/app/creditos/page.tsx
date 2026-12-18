"use client";

/** Créditos, fontes de dados e licenças (docs/DECISOES.md D-001 e D-004). As licenças Python vêm da API, ao vivo. */
import { useEffect, useState } from "react";
import { PublicShell } from "@/src/components/shell/PublicShell";
import { Banner, Card, DataTable, Skeleton, StatusBadge } from "@/src/components/ui";
import { api } from "@/src/services/http";

interface Licenses {
  license_mode: "personal" | "commercial";
  noncommercial_components: Record<string, string>;
  python: { name: string; version: string; license: string }[];
}

const SOURCES = [
  { name: "International Meteor Organization (IMO)", use: "Parâmetros das chuvas de meteoros (radiante, ZHR, longitude solar do pico) no calendário", credit: "Source: International Meteor Organization (IMO) – www.imo.net", url: "https://www.imo.net" },
  { name: "JPL / NASA: efemérides DE421, via Skyfield", use: "Posições do Sol, da Lua e dos planetas: crepúsculos, fases, eclipses, oposições e conjunções são calculados pelo SmartCosmos a partir delas", credit: "JPL Planetary and Lunar Ephemerides DE421; Skyfield (Brandon Rhodes, MIT)", url: "https://ssd.jpl.nasa.gov" },
  { name: "MET Norway (Instituto Meteorológico da Noruega)", use: "Previsão de nuvens, vento, temperatura e orvalho no planejador", credit: "Dados meteorológicos: MET Norway, licença CC BY 4.0", url: "https://api.met.no" },
  { name: "GeoNames", use: "Lista de cidades para a busca de locais e para sugerir o fuso horário", credit: "GeoNames (geonames.org), licença CC BY 4.0", url: "https://www.geonames.org" },
  { name: "ESA Gaia, via catálogo RGB de Cardiel et al. (2021)", use: "Posições e cores das estrelas para o plate solving e a calibração de cor fotométrica do tratamento (só as coordenadas do centro da foto são consultadas)", credit: "This work has made use of data from the European Space Agency (ESA) mission Gaia (https://www.cosmos.esa.int/gaia), processed by the Gaia Data Processing and Analysis Consortium (DPAC). Catálogo VizieR II/374 (Cardiel et al. 2021).", url: "https://www.cosmos.esa.int/gaia" },
  { name: "VizieR (CDS, Strasbourg)", use: "Serviço de consulta do catálogo de estrelas acima", credit: "This research has made use of the VizieR catalogue access tool, CDS, Strasbourg, France.", url: "https://vizier.cds.unistra.fr" },
  { name: "Natural Earth", use: "Contorno dos continentes no mapa da faixa dos eclipses", credit: "Made with Natural Earth (domínio público)", url: "https://www.naturalearthdata.com" },
];

const JS = [
  { name: "Next.js", license: "MIT" },
  { name: "React", license: "MIT" },
  { name: "Tailwind CSS", license: "MIT" },
  { name: "Lucide (ícones)", license: "ISC" },
];

export default function CreditosPage() {
  const [data, setData] = useState<Licenses | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    api<Licenses>("/meta/licenses").then(setData).catch(() => setFailed(true));
  }, []);

  return (
    <PublicShell narrow={false}>
      <div className="mt-6 space-y-6">
        <h1 className="text-2xl font-semibold text-ink">Créditos e licenças</h1>
        <p className="text-sm text-ink-muted">O SmartCosmos usa dados e programas de terceiros. Nenhuma das fontes abaixo endossa ou patrocina o SmartCosmos.</p>

        <Card className="space-y-3">
          <h2 className="font-semibold text-ink">Fontes de dados astronômicos</h2>
          <ul className="space-y-3 text-sm">
            {SOURCES.map((s) => (
              <li key={s.name}>
                <p className="font-medium text-ink">{s.name}</p>
                <p className="text-ink-muted">{s.use}</p>
                <p className="text-ink-faint">
                  Crédito: “{s.credit}” · <a href={s.url} target="_blank" rel="noreferrer" className="text-accent hover:underline">{s.url}</a>
                </p>
              </li>
            ))}
          </ul>
        </Card>

        <Card className="space-y-3">
          <h2 className="font-semibold text-ink">Componentes de uso não comercial</h2>
          {data ? (
            <>
              <p className="text-sm text-ink-muted">
                Modo de licenciamento:{" "}
                <StatusBadge tone={data.license_mode === "personal" ? "warning" : "success"}>{data.license_mode === "personal" ? "pessoal" : "comercial"}</StatusBadge>
              </p>
              <ul className="list-disc space-y-1 pl-5 text-sm text-ink-muted">
                {Object.entries(data.noncommercial_components).map(([k, v]) => (
                  <li key={k}>
                    <span className="text-ink">{k}</span>: {v}. {data.license_mode === "personal" ? "Permitido apenas para uso pessoal." : "Desativado."}
                  </li>
                ))}
              </ul>
            </>
          ) : failed ? (
            <Banner tone="warning">Não foi possível consultar a API agora.</Banner>
          ) : (
            <Skeleton className="h-16" />
          )}
        </Card>

        <Card className="space-y-3">
          <h2 className="font-semibold text-ink">Interface (JavaScript)</h2>
          <ul className="text-sm text-ink-muted">
            {JS.map((j) => (
              <li key={j.name}>
                {j.name}: {j.license}
              </li>
            ))}
          </ul>
        </Card>

        <section className="space-y-3">
          <h2 className="font-semibold text-ink">Servidor (Python)</h2>
          {data ? (
            <DataTable
              rows={data.python}
              rowKey={(r) => r.name}
              columns={[
                { key: "n", header: "Pacote", render: (r) => r.name },
                { key: "v", header: "Versão", render: (r) => r.version },
                { key: "l", header: "Licença", render: (r) => <span className="text-ink-muted">{r.license}</span> },
              ]}
            />
          ) : (
            !failed && <Skeleton className="h-40" />
          )}
        </section>
      </div>
    </PublicShell>
  );
}
