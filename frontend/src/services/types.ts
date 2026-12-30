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

export type EquipmentKind = "camera" | "lens" | "telescope" | "mount" | "filter" | "eyepiece" | "accessory";
export type CatalogKind = EquipmentKind | "smart_telescope";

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

/** Item do catálogo global. `specs` segue o tipo; em `smart_telescope` traz `camera`, `telescope` e `mount`. */
export interface CatalogItem {
  id: string;
  kind: CatalogKind;
  brand: string;
  model: string;
  category: string | null;
  year: number | null;
  specs: Record<string, unknown>;
  notes: string | null;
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
  available_models: { id: string; label: string; kind?: "text" | "image"; status?: "ok" | "busy" | "no_quota" | "blocked" | "error" | "untested"; checked_at?: string }[];
  last_test_at: string | null;
  last_test_ok: boolean | null;
  last_test_message: string | null;
  blocker: string | null;
  tier: "free" | null;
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

// ---------------------------------------------------------------- Fase 2: céu, calendário e planejador

export interface SkyLocation {
  id: string;
  name: string;
  latitude: number;
  longitude: number;
  elevation_m: number;
  timezone: string;
  bortle: number | null;
  notes: string | null;
  is_default: boolean;
  geoname_id: number | null;
}

export interface GeoPlace {
  geoname_id: number;
  name: string;
  admin1: string | null;
  country_code: string;
  latitude: number;
  longitude: number;
  elevation_m: number | null;
  population: number;
  timezone: string;
}

export interface Target {
  key: string;
  name: string;
  designation: string;
  kind: string;
  difficulty: "iniciante" | "intermediario" | "avancado" | "personalizado";
  focal_min_mm?: number;
  focal_max_mm?: number;
  tip: string;
  magnitude?: number | null;
  size_arcmin?: number | null;
  custom?: boolean;
  ra_hours?: number;
  dec_deg?: number;
}

export interface TargetRank {
  key: string;
  name: string;
  kind: string;
  difficulty: string;
  max_alt_dark: number | null;
  best_time: string | null;
  hours_moonless: number;
  hours_dark: number;
}

export interface TimeWindow {
  start: string;
  end: string;
  hours: number;
}

export interface Track {
  max_alt_dark: number | null;
  best_time: string | null;
  hours_dark: number;
  hours_moonless: number;
  windows: TimeWindow[];
  rise: string | null;
  set: string | null;
}

export interface SeriesPoint {
  t: string;
  sun: number;
  moon: number;
  core: number;
  target?: number;
}

export interface NightProfile {
  date: string;
  timezone: string;
  sun: Record<"sunset" | "civil_dusk" | "nautical_dusk" | "astronomical_dusk" | "astronomical_dawn" | "nautical_dawn" | "civil_dawn" | "sunrise", string | null>;
  moon: { rise: string | null; set: string | null; illumination: number; phase_deg: number; phase_name: string };
  dark_hours: number;
  moonless_dark_hours: number;
  dark_windows: TimeWindow[];
  moonless_windows: TimeWindow[];
  milky_way_core: Track;
  target: (Track & { key: string; name: string; kind: string; ra_hours: number | null; dec_deg: number | null; moon_separation_deg: number }) | null;
  rating: "excelente" | "boa" | "regular" | "ruim";
  summary: string[];
  series?: SeriesPoint[];
}

export interface RigInfo {
  id: string;
  name: string;
  camera: string;
  optic: string;
  mount: string | null;
  mount_type: string;
  focal_mm: number;
  f_number: number;
  tracking: boolean;
  best_iso: number | null;
}

export interface Recommendation {
  mode: "landscape" | "deep_sky" | "moon" | "planet";
  notes: string[];
  exposure_s?: number;
  exposure?: string;
  iso?: string;
  aperture?: string;
  lights?: number | null;
  integration_min?: number | null;
  interval_s?: number;
  white_balance?: string;
  calibration?: Record<string, { count: number; how: string }>;
  framing?: { fov_w_deg: number; fov_h_deg: number; target_size_deg: number; ratio: number; verdict: string; text: string } | null;
  exposure_math?: ExposureReport;
}

export interface PlaceInfo {
  id: string | null;
  name: string;
  latitude: number;
  longitude: number;
  elevation_m: number;
  timezone: string;
  bortle: number | null;
}

export interface NightPlan {
  location: PlaceInfo;
  rig: RigInfo | null;
  profile: NightProfile;
  recommendation: Recommendation;
}

export interface ChecklistItem {
  id: string;
  text: string;
  done: boolean;
}

export interface ImagingSession {
  id: string;
  title: string;
  night_date: string;
  status: "planned" | "done" | "cancelled";
  location_id: string | null;
  rig_id: string | null;
  event_id: string | null;
  target_key: string | null;
  checklist: ChecklistItem[];
  notes: string | null;
  /** Sessão criada só para processar fotos (sem local) não tem perfil da noite nem recomendação. */
  plan: { location?: PlaceInfo; rig: RigInfo | null; night?: NightProfile; recommendation?: Recommendation; computed_at: string };
  created_at: string;
  updated_at: string;
}

export type EventKind = "moon_phase" | "season" | "opposition" | "elongation" | "conjunction" | "eclipse_solar" | "eclipse_lunar" | "meteor_shower";

export interface AstroEvent {
  id: string;
  code: string;
  kind: EventKind;
  title: string;
  summary: string;
  starts_at: string | null;
  peak_at: string;
  ends_at: string | null;
  importance: 1 | 2 | 3;
  source: "calculated" | "imo";
  data: Record<string, unknown>;
}

export interface WeatherHour {
  t: string;
  cloud: number | null;
  humidity: number | null;
  temperature: number | null;
  dew_point: number | null;
  wind: number | null;
}

export interface NightWeather {
  hours: WeatherHour[];
  assessment: { available: boolean; message?: string; verdict?: "limpo" | "parcial" | "encoberto"; average_cloud?: number | null; clear_hours?: number; max_wind_ms?: number; dew_risk?: boolean; notes?: string[] };
  source: string;
}

// ---------------------------------------------------------------- Fases 3 e 4: frames e processamento

export type FrameType = "light" | "dark" | "flat" | "bias" | "flat_dark";
export type Severity = "danger" | "warning" | "info";

export interface FrameFlag {
  code: string;
  severity: Severity;
  label: string;
}

export interface FrameMetrics {
  stars?: number;
  hfr_px?: number | null;
  fwhm_px?: number | null;
  eccentricity?: number | null;
  elongation_deg?: number | null;
  background?: number | null;
  noise?: number | null;
  star_snr?: number | null;
  saturated_pct?: number | null;
  median?: number | null;
  mean?: number | null;
  std?: number | null;
  /** Disco da Lua (null = não há; ausente = medida antiga). */
  disk?: { radius_px: number; cut_pct: number; lit_pct: number; sharpness: number; clipped_pct: number } | null;
  video?: { frames: number; fps: number | null; duration_s: number | null; found_pct: number; diameter_px: number | null; clipped_pct: number; surface: boolean };
}

export interface Frame {
  id: string;
  session_id: string;
  frame_type: FrameType;
  filename: string;
  ext: string;
  size_bytes: number;
  status: "uploaded" | "analyzing" | "ready" | "failed" | "archived";
  error: string | null;
  captured_at: string | null;
  exif: { exposure_s?: number; iso?: number; gain?: number; temp_c?: number; camera?: string; width?: number; height?: number; color?: string; bayer?: string | null; filter?: string; focal_mm?: number };
  metrics: FrameMetrics;
  user_decision: "accept" | "reject" | null;
  has_preview: boolean;
  created_at: string;
  thumb_url: string | null;
  preview_url: string | null;
  score: number | null;
  flags: FrameFlag[];
  suggested: "accept" | "reject" | null;
  decision: "accept" | "reject" | null;
  duplicate: boolean;
  original_url: string | null;
  expires_at: string | null;
}

export interface Finding {
  code: string;
  severity: Severity;
  title: string;
  detail: string;
}

export interface Diagnosis {
  summary: {
    counts: Record<FrameType, number>;
    lights_measured: number;
    lights_accepted: number;
    integration_s: number;
    integration_label: string;
    exposures_s: number[];
    isos: number[];
    medians: { hfr_px: number | null; stars: number | null; background: number | null; eccentricity: number | null; fwhm_px: number | null };
    pending: number;
    failed: number;
    mode: StackMode;
    mode_label: string;
    mode_reason: string;
  };
  findings: Finding[];
  ready_to_stack: boolean;
}

export type JobKind = "stack" | "process_preview" | "process" | "copilot" | "analysis" | "treatment_ai" | "night_copilot" | "photo_review" | "creative";
export type JobStatus = "queued" | "running" | "done" | "failed" | "cancelled";

export type StackMode = "lunar" | "mosaic" | "planetary" | "deep_sky" | "single";

/** Conferência antes de empilhar: método sugerido, fotos previstas e avisos. */
export interface Preflight {
  mode: StackMode;
  mode_label: string;
  suggested: StackMode;
  suggested_label: string;
  reason: string;
  modes: { key: StackMode; label: string }[];
  use_ids: string[];
  left_ids: string[];
  ignored_flat_ids: string[];
  warnings: Finding[];
  can_start: boolean;
  needs_confirmation: boolean;
  pending: number;
}

/** Avaliação visual feita pela IA. `params` já vem limitado às faixas do preset. */
export interface PhotoReview {
  summary: string;
  score: number | null;
  better: "tratada" | "sem_tratamento" | "iguais" | null;
  strengths: string[];
  issues: { title: string; where: string; severity: "leve" | "media" | "grave"; detail: string }[];
  adjustments: { param: string; label: string; current: number; value: number; reason: string }[];
  params: Partial<ProcessParams>;
  next_capture: string;
  model?: string;
}

export interface CreativeOptions {
  formats: { key: string; label: string; size: [number, number] }[];
  styles: { key: string; label: string; colors: string[] }[];
  targets: { key: string; label: string }[];
  ai_images: boolean;
  ai_images_reason: string | null;
}

/** Empilhamento x melhor foto. */
export interface StackQuality {
  winner: "stack" | "frame";
  noise_gain: number | null;
  detail_ratio: number | null;
  snr_gain: number | null;
  reasons: string[];
}

export interface Job {
  id: string;
  session_id: string;
  kind: JobKind;
  status: JobStatus;
  source_job_id: string | null;
  params: Record<string, unknown> & { preset?: string; params?: ProcessParams; formats?: string[]; light_ids?: string[]; dark_ids?: string[]; flat_ids?: string[]; bias_ids?: string[]; limited_from?: number | null };
  result: Record<string, unknown> & {
    used?: string[];
    dropped?: { id: string; reason: string }[];
    integration_s?: number;
    width?: number;
    height?: number;
    noise_gain?: number;
    rejected_pct?: number;
    masters?: Record<string, boolean>;
    nights?: number;
    drizzle?: { scale: number; pixfrac: number; holes_pct: number } | null;
    cosmetic_fixed?: number | null;
    mode?: StackMode;
    fallback?: boolean;
    quality?: StackQuality;
    not_sharp?: string[];
    lunar?: { correlation?: number; seeing_px?: number; radius_px?: number };
    planetary?: { frames_total: number; frames_used: number; frames_bad: number; surface: boolean; upscale?: number };
    mosaic?: { panels: number; area_gain: number; residual_px: number };
    review?: PhotoReview;
    report?: {
      gradient?: string; denoise?: string; color_factors?: number[] | null; export_size?: [number, number]; source?: "stack" | "frame";
      quality?: { issues: string[]; softened?: boolean; first_issues?: string[] };
    };
    text?: string;
    model?: string;
    ai_generated?: boolean;
  };
  error: string | null;
  progress: number;
  stage: string | null;
  duration_s: number | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  urls: Record<string, string>;
}

export interface ProcessParams {
  gradient: "none" | "auto" | "ai";
  gradient_strength: number;
  color_calibration: "none" | "stars" | "photometric";
  scnr: number;
  deconvolution: number;
  stretch: number;
  background_level: number;
  denoise: "none" | "wavelet" | "bm3d" | "ai";
  denoise_strength: number;
  star_reduction: number;
  local_contrast: number;
  hdr: number;
  contrast: number;
  saturation: number;
  crop_pct: number;
}

export interface TreatmentProblem {
  key: string;
  severity: "danger" | "warning" | "info" | "success";
  title: string;
  fact: string;
  fix: string;
}

export interface PlateSolve {
  ra_deg: number;
  dec_deg: number;
  scale_arcsec: number;
  rotation_deg: number;
  fov_deg: [number, number];
  matches: number;
  rms_px: number;
  mirrored: boolean;
}

export interface SolveHints {
  ra_deg?: number;
  dec_deg?: number;
  center_source?: string;
  scale_arcsec?: number;
  scale_source?: string;
  target_key?: string;
  target_name?: string;
  target_kind?: string;
}

export interface StackAnalysis {
  width: number;
  height: number;
  channels: number;
  scale_arcsec: number | null;
  fov_deg: [number, number] | null;
  stars: { fwhm_px: number | null; fwhm_arcsec: number | null; elongation: number | null; count_per_mp: number | null };
  signal: { object_snr: number | null; extended_area_pct: number | null; dynamic_range: number | null };
  gradient: { amplitude_pct: number | null; brightest_side: string };
  kind?: "lunar" | "planet";
  hints?: SolveHints;
  astrometry?: { summary?: PlateSolve; error?: string; file?: string };
}

export interface TreatmentAdvice {
  analysis: StackAnalysis | null;
  /** Tratamento recomendado. */
  advice: { preset: string; params: ProcessParams; reasons: Record<string, string>; problems: TreatmentProblem[]; next_session: string[] } | null;
  analysis_job: Job | null;
  ai: Job | null;
  error: string | null;
  default_hints?: SolveHints;
}

export interface ProcessingOptions {
  presets: { key: string; label: string; params: ProcessParams }[];
  gradient_methods: { key: string; label: string }[];
  denoise_methods: { key: string; label: string }[];
  formats: string[];
  supported_exts: string[];
  max_upload_mb: number;
  max_video_mb: number;
  max_lights_per_stack: number | null;
  max_export_px: number | null;
  noncommercial_allowed: boolean;
}

export interface ProcessingSession {
  id: string;
  title: string;
  night_date: string;
  status: "planned" | "done" | "cancelled";
  has_plan: boolean;
  rig_name: string | null;
  counts: Record<FrameType, number>;
  size_bytes: number;
  stack_thumb_url: string | null;
}

// ---------------------------------------------------------------- BL-011: alvos, lembretes, avisos e eclipse

export interface CustomTarget {
  id: string;
  key: string;
  name: string;
  kind: string;
  ra_hours: number;
  dec_deg: number;
  size_arcmin: number | null;
  magnitude: number | null;
  notes: string | null;
  created_at: string;
}

export interface EventAlert {
  event_id: string;
  remind_hours_before: number;
  notified_at: string | null;
}

export interface AppNotification {
  id: string;
  kind: string;
  title: string;
  body: string;
  link: string | null;
  read_at: string | null;
  created_at: string;
}

export interface EclipsePath {
  eclipse_type: string;
  central: [number, number, string][];
  north: [number, number][];
  south: [number, number][];
  width_km: number | null;
  starts_at: string | null;
  ends_at: string | null;
}
