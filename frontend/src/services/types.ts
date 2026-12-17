/** Tipos das respostas da API (espelham backend/src/schemas). */

export interface Me {
  id: string;
  name: string;
  email: string;
  is_superadmin: boolean;
  locale: string;
  plan_code: string;
  plan_name: string;
}

export interface UsageItem {
  kind: "storage_bytes" | "full_stacks" | "ai_reports";
  label: string;
  used: number;
  reserved: number;
  limit: number | null;
}

export interface Usage {
  plan: { code: string; name: string; max_lights_per_stack: number | null; max_export_px: number | null };
  period: string;
  items: UsageItem[];
}

export type EquipmentKind = "camera" | "lens" | "telescope" | "mount" | "filter";

export interface Equipment {
  id: string;
  kind: EquipmentKind;
  name: string;
  specs: Record<string, unknown>;
  notes: string | null;
  created_at: string;
}

export interface Rig {
  id: string;
  name: string;
  camera_id: string;
  optic_id: string;
  mount_id: string | null;
  filter_id: string | null;
}

export interface CatalogCamera {
  id: string;
  brand: string;
  model: string;
  category: string;
  sensor_width_mm: number;
  sensor_height_mm: number;
  resolution_x: number;
  resolution_y: number;
  pixel_size_um: number;
  cfa_pattern: string | null;
}

export interface ExposureReport {
  crop_factor: number;
  equivalent_focal_mm: number;
  rule_500_s: number;
  npf_simple_s: number;
  npf_full_s: number;
  recommended_s: number;
  fov_w_deg: number;
  fov_h_deg: number;
  pixel_scale_arcsec: number;
  tracking: boolean;
  notes: string[];
}

export interface Plan {
  id: string;
  code: string;
  name: string;
  max_storage_bytes: number | null;
  max_lights_per_stack: number | null;
  max_export_px: number | null;
  full_stacks_month: number | null;
  ai_reports_month: number | null;
  retention_days_raw: number | null;
  priority: number;
}

export interface AdminUser {
  id: string;
  name: string;
  email: string;
  plan_code: string;
  is_active: boolean;
  is_superadmin: boolean;
  created_at: string;
  last_login_at: string | null;
}

export type ProviderName = "gemini" | "anthropic";

export interface AIProviderInfo {
  provider: ProviderName;
  label: string;
  has_key: boolean;
  key_last4: string | null;
  enabled: boolean;
  paid_tier_confirmed: boolean;
  monthly_budget_usd: number | null;
  month_cost_usd: number;
  available_models: { id: string; label: string }[];
  last_test_at: string | null;
  last_test_ok: boolean | null;
  last_test_message: string | null;
  blocker: string | null;
}

export interface AIOverview {
  license_mode: "personal" | "commercial";
  crypto_ready: boolean;
  ai_enabled: boolean;
  prices: Record<string, { input?: number; output?: number }>;
  providers: AIProviderInfo[];
  tasks: string[];
}

export interface RoutingRow {
  task: string;
  plan_code: string;
  provider: ProviderName;
  model: string;
  fallback_provider: ProviderName | null;
  fallback_model: string | null;
  max_output_tokens: number;
  temperature: number;
}

export interface Meta {
  name: string;
  license_mode: "personal" | "commercial";
  registration_open: boolean;
  environment: string;
}
