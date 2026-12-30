"""Entrada e saída das Fases 3 e 4 (frames, diagnóstico e jobs)."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

FrameType = Literal["light", "dark", "flat", "bias", "flat_dark"]
Decision = Literal["accept", "reject"]
Preset = Literal["natural", "nebula", "galaxy", "milky_way", "lunar", "planet"]
StackMode = Literal["auto", "lunar", "mosaic", "planetary", "deep_sky", "single"]
ExportFormat = Literal["jpg", "png", "tiff", "fits"]


class FrameOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    frame_type: str
    filename: str
    ext: str
    size_bytes: int
    status: str
    error: str | None
    captured_at: datetime | None
    exif: dict
    metrics: dict
    user_decision: str | None
    has_preview: bool
    created_at: datetime
    # Calculados na resposta
    thumb_url: str | None = None
    preview_url: str | None = None
    score: int | None = None
    flags: list[dict] = []
    suggested: str | None = None
    decision: str | None = None
    duplicate: bool = False
    original_url: str | None = None
    expires_at: datetime | None = None   # quando a retenção do plano apaga o original (None = guarda sempre)


class UploadIn(BaseModel):
    """Início de um envio retomável (em partes)."""
    model_config = ConfigDict(extra="forbid")

    filename: str = Field(min_length=1, max_length=255)
    size: int = Field(gt=0)
    frame_type: FrameType = "light"


class FrameUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    frame_type: FrameType | None = None
    # null = voltar a seguir a sugestão do diagnóstico
    user_decision: Decision | None = None


class FrameBulk(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[uuid.UUID] = Field(min_length=1, max_length=2000)
    action: Literal["accept", "reject", "auto", "delete", "set_type", "reanalyze"]
    frame_type: FrameType | None = None


class StackIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: StackMode = "auto"   # auto = o método sugerido pela conferência prévia (services/frames/preflight.py)
    # Lua e planetas: % das fotos (ou quadros) mais nítidas que entram. Vazio = 60 na Lua, 30 em vídeo.
    keep_pct: int | None = Field(default=None, ge=5, le=100)
    rejection: bool = True
    sigma_low: float = Field(default=3.0, ge=1.0, le=6.0)
    sigma_high: float = Field(default=3.0, ge=1.0, le=6.0)
    use_darks: bool = True
    use_flats: bool = True
    use_bias: bool = True
    use_flat_darks: bool = True
    debayer: Literal["bilinear", "mhc"] = "mhc"
    cosmetic: bool = True
    drizzle: Literal[1, 2] = 1
    pixfrac: float = Field(default=0.7, ge=0.4, le=1.0)
    extra_session_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)


class ProcessOverrides(BaseModel):
    model_config = ConfigDict(extra="forbid")

    gradient: Literal["none", "auto", "ai"] | None = None
    gradient_strength: float | None = Field(default=None, ge=0, le=1)
    color_calibration: Literal["none", "stars", "photometric"] | None = None
    scnr: float | None = Field(default=None, ge=0, le=1)
    deconvolution: float | None = Field(default=None, ge=0, le=1)
    star_reduction: float | None = Field(default=None, ge=0, le=1)
    local_contrast: float | None = Field(default=None, ge=0, le=1)
    hdr: float | None = Field(default=None, ge=0, le=1)
    stretch: float | None = Field(default=None, ge=0, le=1)
    background_level: float | None = Field(default=None, ge=0.03, le=0.3)
    denoise: Literal["none", "wavelet", "bm3d", "ai"] | None = None
    denoise_strength: float | None = Field(default=None, ge=0, le=1)
    contrast: float | None = Field(default=None, ge=0, le=0.6)
    saturation: float | None = Field(default=None, ge=0, le=2.5)
    crop_pct: float | None = Field(default=None, ge=0, le=15)


class ProcessIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preset: Preset = "natural"
    overrides: ProcessOverrides = ProcessOverrides()
    source: Literal["auto", "stack", "frame"] = "auto"   # auto = o que a comparação de qualidade recomendou
    preview: bool = True
    formats: list[ExportFormat] = Field(default_factory=lambda: ["jpg", "tiff"], min_length=1, max_length=4)


class AnalyzeIn(BaseModel):
    """Dicas para o plate solving; vazio = alvo da sessão, cabeçalho FITS e kit."""
    model_config = ConfigDict(extra="forbid")

    target_key: str | None = Field(default=None, max_length=60)
    ra_deg: float | None = Field(default=None, ge=0, lt=360)
    dec_deg: float | None = Field(default=None, ge=-90, le=90)
    scale_arcsec: float | None = Field(default=None, gt=0.05, le=600)


class CopilotIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stack_job_id: uuid.UUID | None = None


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    kind: str
    status: str
    source_job_id: uuid.UUID | None
    params: dict
    result: dict
    error: str | None
    progress: int
    duration_s: float | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    stage: str | None = None
    urls: dict[str, str] = {}


class Region(BaseModel):
    """Área marcada na foto, em fração da largura e da altura (0 a 1)."""
    model_config = ConfigDict(extra="forbid")

    x: float = Field(ge=0, lt=1)
    y: float = Field(ge=0, lt=1)
    w: float = Field(gt=0.002, le=1)
    h: float = Field(gt=0.002, le=1)

    @model_validator(mode="after")
    def _inside(self):
        self.w, self.h = min(self.w, 1 - self.x), min(self.h, 1 - self.y)
        return self


class CreativeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["card", "cleanup"]
    # card
    format: Literal["square", "portrait", "story", "wide", "poster"] = "portrait"
    style: Literal["deep_blue", "aurora", "sunset", "ink", "retro"] = "deep_blue"
    background: Literal["template", "ai"] = "template"
    title: str = Field(default="", max_length=60)
    subtitle: str = Field(default="", max_length=140)
    mood: str = Field(default="", max_length=200)
    # cleanup
    regions: list[Region] = Field(default_factory=list, max_length=12)
    targets: list[Literal["wires", "poles", "lights", "trash", "people"]] = Field(default_factory=list, max_length=5)
    image_size: Literal["1K", "2K"] = "1K"

    @model_validator(mode="after")
    def _complete(self):
        if self.kind == "cleanup":
            if not self.regions or not self.targets:
                raise ValueError("Marque pelo menos uma área e diga o que remover.")
            if sum(r.w * r.h for r in self.regions) > 0.35:
                raise ValueError("As áreas marcadas passam de 35% da foto. Marque só o que precisa sair.")
        return self
