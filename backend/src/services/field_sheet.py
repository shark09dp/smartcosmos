"""Ficha de campo em PDF (A4), gerada no servidor com ReportLab (BSD). Mesmo conteúdo da ficha imprimível do navegador,
para baixar e levar no celular ou imprimir sem depender do "Salvar como PDF".

Funções puras: recebem o retrato do plano (`session.plan`) e o perfil da noite com a série do gráfico. Fontes padrão
do PDF (Helvetica, WinAnsi): acentos do português funcionam; nada de símbolos fora do Latin-1/cp1252.
"""
from datetime import date
from io import BytesIO

from reportlab.graphics.shapes import Drawing, Line, PolyLine, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

RATING = {"excelente": "Noite excelente", "boa": "Noite boa", "regular": "Noite regular", "ruim": "Noite ruim para céu profundo"}
MODE = {"landscape": "Paisagem com Via Láctea", "deep_sky": "Céu profundo", "moon": "Lua", "planet": "Planeta"}
CAL_LABEL = {"darks": "Darks", "flats": "Flats", "bias": "Bias"}
MONTHS = ("jan.", "fev.", "mar.", "abr.", "mai.", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez.")
WEEKDAYS = ("seg.", "ter.", "qua.", "qui.", "sex.", "sáb.", "dom.")
STEPS = (
    "Monte o tripé firme e nivelado; ligue o modo vermelho do app.",
    "Câmera em M, RAW, foco manual; estabilização e redução de ruído desligadas.",
    "Foco: Live View com zoom máximo numa estrela brilhante até ficar o menor ponto possível.",
    "Foto de teste com as configurações acima; amplie e confira estrelas redondas nos cantos.",
    "Dispare a sequência com o intervalômetro; confira o histograma de vez em quando.",
    "No fim: darks com a tampa na lente; flats antes de mexer no foco.",
)

INK = colors.HexColor("#111111")
MUTED = colors.HexColor("#555555")
LINE = colors.HexColor("#BBBBBB")


def _t(iso: str | None) -> str:
    return iso[11:16] if iso else "—"


def _h(x: float | None) -> str:
    if not x:
        return "0 h"
    h, m = int(x), round((x - int(x)) * 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"


def _n(x: float, digits: int = 1) -> str:
    return f"{x:.{digits}f}".replace(".", ",")


def _night_label(d: date) -> str:
    return f"{WEEKDAYS[d.weekday()]}, {d.day} de {MONTHS[d.month - 1]} de {d.year}"


def _esc(s: str) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def chart(series: list[dict], target_name: str | None, width: float = 180 * mm, height: float = 36 * mm) -> Drawing:
    """Altura (graus) ao longo da noite: alvo, núcleo da Via Láctea e Lua; fundo cinza onde o Sol está acima de -18°."""
    d = Drawing(width, height)
    left, bottom, w, h = 22, 14, width - 30, height - 22
    n = len(series)
    if n < 2:
        return d
    x = lambda i: left + w * i / (n - 1)  # noqa: E731
    y = lambda alt: bottom + h * max(0.0, min(90.0, alt)) / 90  # noqa: E731
    for i in range(n - 1):  # crepúsculo/dia
        if series[i]["sun"] > -18:
            d.add(Rect(x(i), bottom, x(i + 1) - x(i), h, fillColor=colors.HexColor("#EEEEEE"), strokeColor=None))
    for alt in (0, 30, 60, 90):
        d.add(Line(left, y(alt), left + w, y(alt), strokeColor=LINE, strokeWidth=0.4, strokeDashArray=[2, 2] if alt == 30 else None))
        d.add(String(left - 4, y(alt) - 3, f"{alt}°", fontSize=6, fillColor=MUTED, textAnchor="end"))
    for i in range(0, n, max(1, n // 8)):
        d.add(String(x(i), bottom - 9, _t(series[i]["t"]), fontSize=6, fillColor=MUTED, textAnchor="middle"))
    lines = [("moon", "Lua", colors.HexColor("#888888"), [3, 2]), ("core", "Via Láctea", colors.HexColor("#555555"), None)]
    if target_name and "target" in series[0]:
        lines.append(("target", target_name, INK, None))
    lx = left
    for key, label, color, dash in lines:
        pts = []
        for i, p in enumerate(series):
            pts += [x(i), y(p.get(key, -90))]
        d.add(PolyLine(pts, strokeColor=color, strokeWidth=1.4 if key == "target" else 0.9, strokeDashArray=dash))
        d.add(Line(lx, height - 4, lx + 12, height - 4, strokeColor=color, strokeWidth=1.2, strokeDashArray=dash))
        d.add(String(lx + 15, height - 6, label[:28], fontSize=6.5, fillColor=INK))
        lx += 20 + 4.2 * min(len(label), 28)
    return d


def build(title: str, night_date: date, plan: dict, night: dict | None, checklist: list[dict], notes: str | None) -> bytes:
    p = plan.get("night") or {}
    rec = plan.get("recommendation") or {}
    loc = plan.get("location") or {}
    rig = plan.get("rig")
    if not p or not rec:
        raise ValueError("Esta sessão não tem plano da noite: a ficha de campo não se aplica.")
    styles = getSampleStyleSheet()
    base = ParagraphStyle("b", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, leading=11, textColor=INK)
    small = ParagraphStyle("s", parent=base, fontSize=7.5, leading=9.5, textColor=MUTED)
    h1 = ParagraphStyle("h1", parent=base, fontName="Helvetica-Bold", fontSize=15, leading=18)
    box_title = ParagraphStyle("bt", parent=base, fontName="Helvetica-Bold", fontSize=7.5, leading=10, textColor=INK, spaceAfter=2)

    def box(head: str, flow: list, width: float) -> Table:
        t = Table([[Paragraph(head.upper(), box_title)], *[[f] for f in flow]], colWidths=[width])
        t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, LINE), ("LEFTPADDING", (0, 0), (-1, -1), 6),
                               ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return t

    def kv(rows: list[tuple[str, str]], width: float) -> Table:
        t = Table([[Paragraph(_esc(k), small), Paragraph(f"<b>{_esc(v)}</b>", base)] for k, v in rows], colWidths=[width * 0.45, width * 0.55])
        t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0.5),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 0.5), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return t

    full = 180 * mm
    half = 88 * mm
    story: list = []
    target = p.get("target")
    sub = MODE.get(rec.get("mode"), "") + (f" · alvo: {target['name']}" if target else "")
    if rig:
        sub += f" · kit: {rig.get('name')} ({rig.get('camera')} + {rig.get('optic')})"
    where = f"{loc.get('name', 'local')} ({_n(loc.get('latitude', 0), 4)}, {_n(loc.get('longitude', 0), 4)}, {loc.get('elevation_m', 0)} m)"
    head = Table([[
        [Paragraph(_esc(title), h1), Paragraph(_esc(f"Noite de {_night_label(night_date)} · {where}"), small), Paragraph(_esc(sub), small)],
        Paragraph(f"<b>{_esc(RATING.get(p.get('rating'), ''))}</b><br/>SmartCosmos", ParagraphStyle("r", parent=small, alignment=2)),
    ]], colWidths=[full * 0.75, full * 0.25])
    head.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.8, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    story += [head, Spacer(1, 4 * mm)]

    sun, moon = p.get("sun") or {}, p.get("moon") or {}
    times = kv([
        ("Pôr do Sol", _t(sun.get("sunset"))), ("Noite escura começa", _t(sun.get("astronomical_dusk"))),
        ("Noite escura termina", _t(sun.get("astronomical_dawn"))), ("Nascer do Sol", _t(sun.get("sunrise"))),
        ("Lua nasce / se põe", f"{_t(moon.get('rise'))} / {_t(moon.get('set'))}"),
    ], half - 12)
    moon_line = Paragraph(_esc(f"{moon.get('phase_name', '')}, {round((moon.get('illumination') or 0) * 100)}% iluminada · "
                               f"escuro sem Lua: {_h(p.get('moonless_dark_hours'))}"), small)
    settings: list[tuple[str, str]] = []
    if rec.get("exposure_s"):
        settings.append(("Exposição", f"{rec['exposure_s']} s"))
    if rec.get("exposure"):
        settings.append(("Exposição", rec["exposure"]))
    for key, label in (("iso", "ISO"), ("aperture", "Abertura")):
        if rec.get(key):
            settings.append((label, str(rec[key])))
    if rec.get("lights"):
        settings.append(("Lights", f"{rec['lights']} fotos" + (f" ({rec['integration_min']} min)" if rec.get("integration_min") else "")))
    if rec.get("interval_s"):
        settings.append(("Intervalo", f"{rec['interval_s']} s"))
    if rec.get("white_balance"):
        settings.append(("Balanço de branco", rec["white_balance"]))
    cam = kv(settings, half - 12) if settings else Paragraph("Sem kit escolhido: use a calculadora de exposição.", small)
    tz = (p.get("timezone") or "").replace("_", " ")
    row = Table([[box(f"Horários ({tz})", [times, moon_line], half), box("Configuração da câmera", [cam], half)]],
                colWidths=[half + 2 * mm, half + 2 * mm])
    row.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [row, Spacer(1, 3 * mm)]

    when = []
    core = p.get("milky_way_core") or {}
    if target:
        wins = ", ".join(f"{_t(w['start'])}–{_t(w['end'])}" for w in target.get("windows") or [])
        alt = "—" if target.get("max_alt_dark") is None else f"{round(target['max_alt_dark'])}°"
        when.append(Paragraph(_esc(f"{target['name']}: ponto mais alto às {_t(target.get('best_time'))} ({alt}); ")
                              + _esc(f"{wins} acima de 30° sem Lua." if wins else "sem janela acima de 30° sem Lua."), base))
    if core.get("hours_dark"):
        wins = ", ".join(f"{_t(w['start'])}–{_t(w['end'])}" for w in core.get("windows") or [])
        when.append(Paragraph(_esc(f"Núcleo da Via Láctea: nasce {_t(core.get('rise'))}, melhor às {_t(core.get('best_time'))}"
                                   + (f"; sem Lua {wins}." if wins else ".")), base))
    if when:
        story += [box("Quando fotografar", when, full), Spacer(1, 3 * mm)]
    if night and night.get("series"):
        story += [KeepTogether([chart(night["series"], (night.get("target") or {}).get("name"))]), Spacer(1, 3 * mm)]

    checks = [Paragraph(("[x] " if i.get("done") else "[  ] ") + _esc(i.get("text", "")), base) for i in checklist] or [Paragraph("—", small)]
    right: list = []
    cal = rec.get("calibration") or {}
    if cal:
        right += [box("Calibração (no fim da sessão)",
                      [Paragraph(f"<b>{_esc(CAL_LABEL.get(k, k))} ({c.get('count')})</b>: {_esc(c.get('how', ''))}", base) for k, c in cal.items()], half),
                  Spacer(1, 2 * mm)]
    right += [box("Passo a passo no local", [Paragraph(f"{n}. {_esc(s)}", base) for n, s in enumerate(STEPS, 1)], half)]
    if rec.get("notes"):
        right += [Spacer(1, 2 * mm), box("Dicas", [Paragraph("• " + _esc(n), base) for n in rec["notes"]], half)]
    row = Table([[box("Checklist", checks, half), right]], colWidths=[half + 2 * mm, half + 2 * mm])
    row.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [row, Spacer(1, 3 * mm)]
    story.append(box("Anotações", [Paragraph(_esc(notes).replace("\n", "<br/>"), base)] if notes else [Spacer(1, 22 * mm)], full))
    story += [Spacer(1, 2 * mm), Paragraph("Efemérides: JPL DE421 (skyfield). Horários calculados para o local; confira o céu no dia. "
                                           "Gerado pelo SmartCosmos.", ParagraphStyle("f", parent=small, alignment=1, fontSize=6.5))]

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                            title=f"Ficha de campo - {title}", author="SmartCosmos")
    doc.build(story)
    return buf.getvalue()
