import type { EquipmentKind } from "@/src/services/types";

/** Rótulos e campos de cada tipo de equipamento (espelham backend/src/schemas/equipment.py). */
export const KIND_LABEL: Record<EquipmentKind, string> = {
  camera: "Câmera",
  lens: "Lente",
  telescope: "Telescópio",
  mount: "Montagem",
  filter: "Filtro",
  eyepiece: "Ocular",
  accessory: "Acessório",
};

export type FieldDef =
  | { key: string; label: string; type: "number"; unit?: string; required?: boolean; step?: string; hint?: string; help?: string }
  | { key: string; label: string; type: "text"; required?: boolean; hint?: string }
  | { key: string; label: string; type: "select"; options: { value: string; label: string }[]; required?: boolean }
  | { key: string; label: string; type: "checkbox"; hint?: string };

export const MOUNT_TYPES = [
  { value: "fixed_tripod", label: "Tripé fixo (não acompanha o céu)" },
  { value: "star_tracker", label: "Rastreador (star tracker)" },
  { value: "equatorial", label: "Equatorial" },
  { value: "altaz_goto", label: "Altazimutal GoTo" },
];

export const FILTER_TYPES = [
  { value: "uv_ir_cut", label: "UV/IR cut" },
  { value: "light_pollution", label: "Anti-poluição luminosa" },
  { value: "dual_band", label: "Dual band (Hα + OIII)" },
  { value: "narrowband", label: "Banda estreita" },
  { value: "lunar", label: "Lunar" },
  { value: "solar", label: "Solar (certificado, na frente do equipamento)" },
  { value: "other", label: "Outro" },
];

export const TELESCOPE_DESIGNS = [
  { value: "refractor", label: "Refrator" },
  { value: "newtonian", label: "Newtoniano" },
  { value: "sct", label: "Schmidt-Cassegrain" },
  { value: "maksutov", label: "Maksutov" },
  { value: "rc", label: "Ritchey-Chrétien" },
  { value: "other", label: "Outro" },
];

export const ACCESSORY_TYPES = [
  { value: "barlow", label: "Barlow (aumenta a focal)" },
  { value: "reducer", label: "Redutor / aplanador" },
  { value: "diagonal", label: "Diagonal" },
  { value: "adapter", label: "Adaptador (anel T, nariz...)" },
  { value: "focus_aid", label: "Ajuda de foco (Bahtinov...)" },
  { value: "remote_shutter", label: "Disparador / intervalômetro" },
  { value: "phone_adapter", label: "Suporte de smartphone" },
  { value: "mounting", label: "Fixação (trilho, sela, cabeça)" },
  { value: "other", label: "Outro" },
];

export const BARRELS = [
  { value: "1.25", label: "1,25\"" },
  { value: "2", label: "2\"" },
  { value: "0.965", label: "0,965\" (kits antigos)" },
];

export const FIELDS: Record<EquipmentKind, FieldDef[]> = {
  camera: [
    { key: "sensor_width_mm", label: "Largura do sensor", type: "number", unit: "mm", required: true, step: "0.01" },
    { key: "sensor_height_mm", label: "Altura do sensor", type: "number", unit: "mm", required: true, step: "0.01" },
    { key: "resolution_x", label: "Pixels na largura", type: "number", required: true, step: "1" },
    { key: "resolution_y", label: "Pixels na altura", type: "number", required: true, step: "1" },
    { key: "pixel_size_um", label: "Tamanho do pixel", type: "number", unit: "µm", step: "0.01", hint: "Vazio = calculado pela largura do sensor.", help: "core/calculadora-de-exposicao" },
    { key: "best_iso", label: "ISO preferido", type: "number", step: "1", hint: "Opcional. Usado nas sugestões do planejador." },
    { key: "astro_modified", label: "Câmera modificada para astrofotografia (sem filtro IR original)", type: "checkbox" },
  ],
  lens: [
    { key: "focal_mm", label: "Distância focal", type: "number", unit: "mm", required: true, step: "0.1", hint: "Zoom: a menor focal." },
    { key: "focal_max_mm", label: "Focal máxima (zoom)", type: "number", unit: "mm", step: "0.1" },
    { key: "f_number", label: "Abertura máxima (f/)", type: "number", required: true, step: "0.1", help: "core/calculadora-de-exposicao" },
  ],
  telescope: [
    { key: "aperture_mm", label: "Abertura (diâmetro)", type: "number", unit: "mm", required: true, step: "1" },
    { key: "focal_mm", label: "Distância focal", type: "number", unit: "mm", required: true, step: "1" },
    { key: "reducer_factor", label: "Redutor / barlow", type: "number", unit: "x", step: "0.01", hint: "1 = sem; 0,8 = redutor; 2 = barlow 2x." },
    { key: "design", label: "Tipo", type: "select", options: TELESCOPE_DESIGNS },
  ],
  mount: [
    { key: "type", label: "Tipo de montagem", type: "select", options: MOUNT_TYPES, required: true },
    { key: "guided", label: "Usa autoguiagem", type: "checkbox" },
    { key: "payload_kg", label: "Carga máxima", type: "number", unit: "kg", step: "0.1" },
  ],
  filter: [
    { key: "type", label: "Tipo de filtro", type: "select", options: FILTER_TYPES, required: true },
    { key: "size", label: "Tamanho / rosca", type: "text", hint: "Ex.: 77 mm, 2\", clip-in." },
    { key: "bandpass_nm", label: "Banda", type: "text", hint: "Ex.: Hα 7 nm + OIII 7 nm." },
  ],
  eyepiece: [
    { key: "focal_mm", label: "Distância focal", type: "number", unit: "mm", required: true, step: "0.1", hint: "Zoom: a menor focal." },
    { key: "focal_max_mm", label: "Focal máxima (zoom)", type: "number", unit: "mm", step: "0.1" },
    { key: "apparent_fov_deg", label: "Campo aparente", type: "number", unit: "°", step: "1", hint: "Plössl ≈ 50°; grande angular 66–82°." },
    { key: "barrel", label: "Encaixe", type: "select", options: BARRELS, required: true },
  ],
  accessory: [
    { key: "type", label: "Tipo de acessório", type: "select", options: ACCESSORY_TYPES, required: true },
    { key: "factor", label: "Fator ótico", type: "number", unit: "x", step: "0.01", hint: "Só Barlow e redutor: 2 = Barlow 2x; 0,8 = redutor." },
    { key: "barrel", label: "Encaixe / tamanho", type: "text", hint: "Ex.: 1,25\", 2\", M48." },
  ],
};

/** Resumo de uma linha para listas e seletores. */
export function specSummary(kind: EquipmentKind, s: Record<string, unknown>): string {
  const n = (v: unknown) => (typeof v === "number" ? v.toLocaleString("pt-BR", { maximumFractionDigits: 2 }) : "");
  switch (kind) {
    case "camera":
      return `${n(s.sensor_width_mm)}×${n(s.sensor_height_mm)} mm · ${n(s.resolution_x)}×${n(s.resolution_y)} px · pixel ${n(s.pixel_size_um)} µm`;
    case "lens":
      return `${n(s.focal_mm)}${s.focal_max_mm ? `–${n(s.focal_max_mm)}` : ""} mm · f/${n(s.f_number)}`;
    case "telescope": {
      const f = (s.focal_mm as number) * ((s.reducer_factor as number) || 1);
      return `${n(s.aperture_mm)} mm · ${n(f)} mm efetivos · f/${n(f / (s.aperture_mm as number))}`;
    }
    case "mount":
      return MOUNT_TYPES.find((t) => t.value === s.type)?.label ?? "";
    case "filter":
      return [FILTER_TYPES.find((t) => t.value === s.type)?.label, s.size].filter(Boolean).join(" · ");
    case "eyepiece":
      return [
        `${n(s.focal_mm)}${s.focal_max_mm ? `–${n(s.focal_max_mm)}` : ""} mm`,
        s.apparent_fov_deg ? `${n(s.apparent_fov_deg)}°` : "",
        BARRELS.find((b) => b.value === s.barrel)?.label ?? "",
      ]
        .filter(Boolean)
        .join(" · ");
    case "accessory":
      return [ACCESSORY_TYPES.find((t) => t.value === s.type)?.label, s.factor ? `${n(s.factor)}x` : "", s.barrel].filter(Boolean).join(" · ");
  }
}
