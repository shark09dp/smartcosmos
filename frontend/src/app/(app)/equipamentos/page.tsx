"use client";

/** Equipamentos: compõe as abas (a lógica fica em src/features/equipment). */
import { useEffect, useState } from "react";
import { Camera, Eye, Filter, Focus, Plus, Telescope } from "lucide-react";
import { Button, ErrorState, PageHeader, SkeletonCard, Tabs } from "@/src/components/ui";
import { CalculatorTab } from "@/src/features/equipment/CalculatorTab";
import { EquipmentForm } from "@/src/features/equipment/EquipmentForm";
import { EquipmentList } from "@/src/features/equipment/EquipmentList";
import { RigsTab } from "@/src/features/equipment/RigsTab";
import { useLoad } from "@/src/hooks/useLoad";
import { useUrlTab } from "@/src/hooks/useUrlTab";
import { api } from "@/src/services/http";
import type { Equipment, EquipmentKind, Rig } from "@/src/services/types";

const TABS = ["cameras", "oticas", "montagens", "filtros", "acessorios", "kits", "calculadora"] as const;
type Tab = (typeof TABS)[number];

const LIST_TABS: Record<string, { kinds: EquipmentKind[]; icon: typeof Camera; empty: string; text: string }> = {
  cameras: { kinds: ["camera"], icon: Camera, empty: "Nenhuma câmera ainda", text: "Escolha o modelo no catálogo: sensor e pixel são preenchidos sozinhos." },
  oticas: { kinds: ["lens", "telescope"], icon: Focus, empty: "Nenhuma lente ou telescópio", text: "Informe a distância focal e a abertura (f/)." },
  montagens: { kinds: ["mount"], icon: Telescope, empty: "Nenhuma montagem", text: "Tripé fixo, rastreador ou equatorial: define quanto tempo você pode expor." },
  filtros: { kinds: ["filter"], icon: Filter, empty: "Nenhum filtro", text: "Opcional. Anti-poluição, dual band, lunar ou solar." },
  acessorios: {
    kinds: ["eyepiece", "accessory"],
    icon: Eye,
    empty: "Nenhuma ocular ou acessório",
    text: "Oculares, Barlow, diagonal, adaptadores, máscara de Bahtinov, intervalômetro: tudo o que vai na maleta.",
  },
};

export default function EquipamentosPage() {
  const [tab, setTab] = useUrlTab(TABS, "cameras");
  const [form, setForm] = useState<{ kinds: EquipmentKind[]; editing: Equipment | null } | null>(null);
  const [calcRig, setCalcRig] = useState<string | null>(null);
  const { data, error, loading, reload } = useLoad(async () => {
    const [equipment, rigs] = await Promise.all([api<Equipment[]>("/equipment"), api<Rig[]>("/rigs")]);
    return { equipment, rigs };
  });

  useEffect(() => {
    // Ctrl+K > "Novo equipamento" chega com ?novo=1
    const url = new URL(window.location.href);
    if (url.searchParams.get("novo") === "1") {
      url.searchParams.delete("novo");
      window.history.replaceState(window.history.state, "", url);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- ação vinda da paleta de comandos
      setForm({ kinds: ["camera"], editing: null });
    }
  }, []);

  const listTab = LIST_TABS[tab];
  const items = data?.equipment.filter((e) => listTab?.kinds.includes(e.kind)) ?? [];

  return (
    <>
      <PageHeader
        title="Equipamentos"
        subtitle="Cadastre câmeras, óticas, montagens, filtros, oculares e acessórios, e combine tudo em kits."
        actions={
          listTab && (
            <Button icon={Plus} onClick={() => setForm({ kinds: listTab.kinds, editing: null })} data-tour="novo-equipamento">
              Novo equipamento
            </Button>
          )
        }
      />
      <Tabs
        ariaLabel="Tipos de equipamento"
        value={tab}
        onChange={(t) => setTab(t as Tab)}
        tabs={[
          { id: "cameras", label: "Câmeras" },
          { id: "oticas", label: "Óticas" },
          { id: "montagens", label: "Montagens" },
          { id: "filtros", label: "Filtros" },
          { id: "acessorios", label: "Oculares e acessórios" },
          { id: "kits", label: "Kits", tour: "aba-kits" },
          { id: "calculadora", label: "Calculadora", tour: "aba-calculadora" },
        ]}
      />
      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : loading || !data ? (
        <SkeletonCard lines={4} />
      ) : listTab ? (
        <EquipmentList
          items={items}
          icon={listTab.icon}
          emptyTitle={listTab.empty}
          emptyText={listTab.text}
          onNew={() => setForm({ kinds: listTab.kinds, editing: null })}
          onEdit={(e) => setForm({ kinds: [e.kind], editing: e })}
          onChanged={reload}
        />
      ) : tab === "kits" ? (
        <RigsTab
          rigs={data.rigs}
          equipment={data.equipment}
          onChanged={reload}
          onCalculate={(id) => {
            setCalcRig(id);
            setTab("calculadora");
          }}
        />
      ) : (
        <CalculatorTab rigs={data.rigs} initialRigId={calcRig} />
      )}
      {form && (
        <EquipmentForm
          key={form.editing?.id ?? form.kinds.join("-")}
          open
          onClose={() => setForm(null)}
          kinds={form.kinds}
          editing={form.editing}
          onSaved={reload}
        />
      )}
    </>
  );
}
