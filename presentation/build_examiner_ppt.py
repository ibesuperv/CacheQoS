from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
from pptx.oxml import parse_xml

# Paths
ROOT = Path(r"V:\PROJECTS\PROJECT-4")
FIG_DIR = ROOT / "report_cacheqos" / "figures"
LOGO_PATH = ROOT / "report_cacheqos" / "rvce.png"
OUT_PPTX = ROOT / "presentation" / "CacheQoS_Examiner_Presentation.pptx"
OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)

# Slide size (16:9 widescreen)
SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

# Clean projector-friendly light palette
BG_CANVAS   = RGBColor(0xF6, 0xF8, 0xFB)
WHITE       = RGBColor(0xFF, 0xFF, 0xFF)
SLATE_900   = RGBColor(0x0F, 0x17, 0x2A)
SLATE_800   = RGBColor(0x1E, 0x29, 0x3B)
SLATE_700   = RGBColor(0x33, 0x41, 0x55)
SLATE_500   = RGBColor(0x64, 0x74, 0x8B)
SLATE_300   = RGBColor(0xCB, 0xD5, 0xE1)
SLATE_200   = RGBColor(0xE2, 0xE8, 0xF0)
SLATE_100   = RGBColor(0xF1, 0xF5, 0xF9)

EMERALD_700 = RGBColor(0x04, 0x78, 0x57)
EMERALD_600 = RGBColor(0x05, 0x96, 0x69)
EMERALD_100 = RGBColor(0xD1, 0xFA, 0xE5)
EMERALD_50  = RGBColor(0xEC, 0xFD, 0xF5)

SKY_700     = RGBColor(0x03, 0x69, 0xA1)
SKY_600     = RGBColor(0x02, 0x84, 0xC7)
SKY_100     = RGBColor(0xE0, 0xF2, 0xFE)
SKY_50      = RGBColor(0xF0, 0xF9, 0xFF)

AMBER_800   = RGBColor(0x92, 0x40, 0x0E)
AMBER_600   = RGBColor(0xD9, 0x77, 0x06)
AMBER_100   = RGBColor(0xFE, 0xF3, 0xC7)
AMBER_50    = RGBColor(0xFF, 0xFB, 0xEB)

VIOLET_700  = RGBColor(0x6D, 0x28, 0xD9)
VIOLET_50   = RGBColor(0xF5, 0xF3, 0xFF)

ROSE_700    = RGBColor(0xBE, 0x12, 0x3C)
ROSE_600    = RGBColor(0xE1, 0x1D, 0x48)
ROSE_100    = RGBColor(0xFF, 0xE4, 0xE6)
ROSE_50     = RGBColor(0xFF, 0xF1, 0xF2)

FONT_SANS = "Segoe UI"
FONT_MONO = "Consolas"

TOTAL_SLIDES = 14


def set_bg(slide, color=BG_CANVAS):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_notes(slide, text):
    notes_slide = slide.notes_slide
    tf = notes_slide.notes_text_frame
    tf.text = text


def add_rect(slide, x, y, w, h, fill=WHITE, border=SLATE_200, border_pt=1.0, radius=None, shadow=False):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius is not None else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius is not None:
        shp.adjustments[0] = radius
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if border is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = border
        shp.line.width = Pt(border_pt)
    if not shadow:
        shp.shadow.inherit = False
    return shp


def add_text(slide, x, y, w, h, text, size=14, bold=False, italic=False, color=SLATE_800,
             font=FONT_SANS, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, line_spacing=1.18):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.01)
    tf.margin_bottom = Inches(0.01)
    tf.vertical_anchor = valign
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    r = p.add_run()
    r.text = text
    r.font.name = font
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    return tb


def add_bullets(slide, x, y, w, h, items, size=13.5, color=SLATE_700, space_after=8, line_spacing=1.18):
    """items: list of (bold_prefix, body_text) or plain str"""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.01)
    tf.margin_bottom = Inches(0.01)
    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = line_spacing
        if isinstance(item, tuple):
            lead, body = item
            r0 = p.add_run()
            r0.text = "▪  "
            r0.font.name = FONT_SANS
            r0.font.size = Pt(size)
            r0.font.bold = True
            r0.font.color.rgb = EMERALD_600

            r1 = p.add_run()
            r1.text = lead
            r1.font.name = FONT_SANS
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = SLATE_900

            r2 = p.add_run()
            r2.text = body
            r2.font.name = FONT_SANS
            r2.font.size = Pt(size)
            r2.font.color.rgb = color
        else:
            r0 = p.add_run()
            r0.text = "▪  " + item
            r0.font.name = FONT_SANS
            r0.font.size = Pt(size)
            r0.font.color.rgb = color
    return tb


def add_pill(slide, x, y, w, h, text, bg=EMERALD_50, border=EMERALD_600, fg=EMERALD_700, size=10.5, bold=True, font=FONT_SANS):
    shp = add_rect(slide, x, y, w, h, fill=bg, border=border, border_pt=0.9, radius=0.5)
    tf = shp.text_frame
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.0)
    tf.margin_bottom = Inches(0.0)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    r.font.name = font
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = fg
    return shp


def add_image_fit(slide, img_path, box_x, box_y, box_w, box_h, pad=0.0):
    """Places image centered inside (box_x, box_y, box_w, box_h) preserving aspect ratio."""
    with Image.open(img_path) as im:
        iw, ih = im.size
    avail_w = box_w - 2 * pad
    avail_h = box_h - 2 * pad
    ratio = min(avail_w / iw, avail_h / ih)
    nw = iw * ratio
    nh = ih * ratio
    nx = box_x + (box_w - nw) / 2
    ny = box_y + (box_h - nh) / 2
    return slide.shapes.add_picture(str(img_path), Inches(nx), Inches(ny), width=Inches(nw), height=Inches(nh))


def set_cell_border(cell, border_color="CBD5E1", border_width="12700"):
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        existing = tcPr.find(qn(tag))
        if existing is not None:
            tcPr.remove(existing)
    for edge in ("lnL", "lnR", "lnT", "lnB"):
        ln = parse_xml(
            f'<a:{edge} xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            f'w="{border_width}" cap="flat" cmpd="sng" algn="ctr">'
            f'<a:solidFill><a:srgbClr val="{border_color}"/></a:solidFill>'
            f'</a:{edge}>'
        )
        tcPr.append(ln)


def add_chrome(slide, slide_num, section_tag, title, subtitle=None):
    set_bg(slide, BG_CANVAS)
    # Top accent line
    add_rect(slide, 0, 0, 13.333, 0.08, fill=EMERALD_600, border=None)
    # Section pill
    add_pill(slide, 0.55, 0.28, max(1.65, len(section_tag) * 0.092 + 0.35), 0.30,
             section_tag.upper(), bg=EMERALD_50, border=EMERALD_100, fg=EMERALD_700, size=9.2, bold=True)
    # Slide title
    add_text(slide, 0.55, 0.62, 11.4, 0.52, title, size=24, bold=True, color=SLATE_900, line_spacing=1.05)
    if subtitle:
        add_text(slide, 0.55, 1.12, 12.2, 0.32, subtitle, size=12.5, color=SLATE_500, line_spacing=1.05)

    # Small RVCE logo top right
    if LOGO_PATH.exists():
        add_image_fit(slide, LOGO_PATH, 12.18, 0.22, 0.62, 0.62)

    # Footer bar
    add_rect(slide, 0.55, 7.02, 12.23, 0.015, fill=SLATE_200, border=None)
    add_text(slide, 0.55, 7.08, 8.5, 0.30,
             "CacheQoS  ·  RV College of Engineering  ·  CS372IA (2026–2027)  ·  Varun B & Yashvanth K",
             size=9.5, color=SLATE_500)
    add_text(slide, 11.3, 7.08, 1.48, 0.30, f"{slide_num} / {TOTAL_SLIDES}",
             size=9.5, bold=True, color=SLATE_700, align=PP_ALIGN.RIGHT)


prs = Presentation()
prs.slide_width = SLIDE_W
prs.slide_height = SLIDE_H
blank_layout = prs.slide_layouts[6]

# ==============================================================================
# SLIDE 1 — TITLE SLIDE
# ==============================================================================
s1 = prs.slides.add_slide(blank_layout)
set_bg(s1, WHITE)
# Left emerald/slate vertical accent stripe
add_rect(s1, 0, 0, 0.30, 7.5, fill=EMERALD_600, border=None)
add_rect(s1, 0.30, 0, 0.08, 7.5, fill=SKY_600, border=None)
# Subtle right decorative card
add_rect(s1, 9.15, 0.0, 4.183, 7.5, fill=SLATE_100, border=None)

# Top institution header
if LOGO_PATH.exists():
    add_image_fit(s1, LOGO_PATH, 0.85, 0.55, 1.05, 1.05)
add_text(s1, 2.08, 0.62, 6.8, 0.40,
         "RV COLLEGE OF ENGINEERING®, BENGALURU-560059",
         size=14.5, bold=True, color=SLATE_900)
add_text(s1, 2.08, 0.98, 6.8, 0.30,
         "Autonomous Institution Affiliated to VTU, Belagavi",
         size=11.0, color=SLATE_500)
add_text(s1, 2.08, 1.26, 6.8, 0.30,
         "DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING",
         size=11.0, bold=True, color=EMERALD_700)

# Main title
add_pill(s1, 0.85, 2.08, 3.85, 0.34,
         "PARALLEL ARCHITECTURE & GPU PROGRAMMING (CS372IA)",
         bg=SKY_50, border=SKY_100, fg=SKY_700, size=9.0, bold=True)
add_text(s1, 0.85, 2.55, 8.0, 0.85, "CacheQoS", size=54, bold=True, color=SLATE_900, line_spacing=1.0)
add_text(s1, 0.85, 3.45, 7.9, 1.05,
         "An Empirical Study of Load/Store Streaming Hints\nfor Concurrent GPU Interference Mitigation",
         size=23, bold=True, color=SLATE_700, line_spacing=1.22)
add_text(s1, 0.85, 4.58, 7.7, 0.62,
         "Simple software hints (.cs) keep latency-sensitive GPU tasks ~35% faster when sharing\nan NVIDIA Tesla T4 (sm_75) with heavy streaming background jobs.",
         size=13.5, color=SLATE_500, line_spacing=1.3)

# Team & Guide block on right panel
add_rect(s1, 9.55, 0.85, 3.38, 2.25, fill=WHITE, border=SLATE_200, radius=0.05)
add_text(s1, 9.80, 1.05, 2.9, 0.30, "SUBMITTED BY", size=10, bold=True, color=EMERALD_700)
add_text(s1, 9.80, 1.42, 2.9, 0.34, "Varun B", size=16, bold=True, color=SLATE_900)
add_text(s1, 9.80, 1.72, 2.9, 0.28, "1RV24CS422", size=12, color=SLATE_500, font=FONT_MONO)
add_text(s1, 9.80, 2.15, 2.9, 0.34, "Yashvanth K", size=16, bold=True, color=SLATE_900)
add_text(s1, 9.80, 2.45, 2.9, 0.28, "1RV24CS425", size=12, color=SLATE_500, font=FONT_MONO)

add_rect(s1, 9.55, 3.32, 3.38, 1.85, fill=WHITE, border=SLATE_200, radius=0.05)
add_text(s1, 9.80, 3.52, 2.9, 0.30, "UNDER THE GUIDANCE OF", size=10, bold=True, color=SKY_700)
add_text(s1, 9.80, 3.90, 2.9, 0.36, "Prof. Rajatha", size=17, bold=True, color=SLATE_900)
add_text(s1, 9.80, 4.26, 2.9, 0.28, "Assistant Professor", size=12.5, color=SLATE_700)
add_text(s1, 9.80, 4.56, 2.9, 0.30, "Dept. of CSE, RVCE", size=12, color=SLATE_500)

add_rect(s1, 9.55, 5.40, 3.38, 1.25, fill=EMERALD_50, border=EMERALD_100, radius=0.06)
add_text(s1, 9.80, 5.58, 2.9, 0.28, "HARDWARE & SCALE", size=9.5, bold=True, color=EMERALD_700)
add_text(s1, 9.80, 5.88, 2.9, 0.62,
         "NVIDIA Tesla T4 (sm_75)\n40 SMs · 4 MiB L2 · 22 Runs\n51,300 Valid Trials",
         size=11.5, bold=True, color=SLATE_800, line_spacing=1.22)

# Bottom chips
add_pill(s1, 0.85, 6.20, 2.45, 0.38, "7th Semester · B.E. CSE", bg=SLATE_100, border=SLATE_200, fg=SLATE_700, size=10.5)
add_pill(s1, 3.48, 6.20, 2.60, 0.38, "Academic Year 2026–2027", bg=SLATE_100, border=SLATE_200, fg=SLATE_700, size=10.5)
add_pill(s1, 6.26, 6.20, 2.50, 0.38, "102/102 SHA-256 Verified", bg=EMERALD_50, border=EMERALD_100, fg=EMERALD_700, size=10.5)

add_notes(s1, "Good morning/afternoon respected examiners. I am Varun B, and with my teammate Yashvanth K, under the guidance of Prof. Rajatha, we present CacheQoS — a practical GPU systems study showing how simple PTX streaming hints cut latency interference by ~35% on an NVIDIA Tesla T4.")

# ==============================================================================
# SLIDE 2 — THE PROBLEM (SIMPLE ANALOGY + 40-SM VECTOR DIAGRAM)
# ==============================================================================
s2 = prs.slides.add_slide(blank_layout)
add_chrome(s2, 2, "Problem Statement", "Two GPU Tasks Fighting Over One Small Cache Desk",
           "Even on completely separate compute cores (SMs), concurrent streams still slow each other down in the shared L2 cache.")

# Left panel: Story + Big metric
add_rect(s2, 0.55, 1.68, 5.55, 3.30, fill=WHITE, border=SLATE_200, radius=0.04)
add_text(s2, 0.85, 1.92, 5.0, 0.32, "THE PROBLEM IN PLAIN ENGLISH", size=10.5, bold=True, color=AMBER_800)
add_bullets(s2, 0.85, 2.34, 4.95, 2.55, [
    ("Shared L2 cache = one small desk: ", "Tesla T4 has 40 SMs sharing a single 4 MiB L2 cache with NO hardware partitioning."),
    ("Urgent task (FG, 2 MiB): ", "Needs fast, repeated access to small data to finish quickly."),
    ("Bulk task (BG, 64 MiB): ", "Streams massive one-time data across the same 4 MiB cache, constantly kicking FG data out."),
    ("No SM overlap: ", "16 FG + 24 BG blocks sit on separate SMs (0 shared SMs) — slowdown happens in L2/DRAM."),
], size=11.3, space_after=7, line_spacing=1.16)

add_rect(s2, 0.55, 5.18, 5.55, 1.55, fill=ROSE_50, border=ROSE_100, radius=0.05)
add_text(s2, 0.85, 5.36, 5.0, 0.28, "MEASURED INTERFERENCE PENALTY (NO HINTS)", size=10, bold=True, color=ROSE_700)
add_text(s2, 0.85, 5.74, 2.38, 0.65, "2.5× Slower", size=24, bold=True, color=ROSE_600, valign=MSO_ANCHOR.MIDDLE)
add_text(s2, 3.22, 5.72, 2.7, 0.72, "FG alone:  1.68 ms\nWith BG:   4.13 ms\n(stage4_main_seed42)",
         size=11.2, bold=True, color=SLATE_800, font=FONT_MONO, line_spacing=1.22)

# Right panel: Native 40-SM Tesla T4 diagram
add_rect(s2, 6.38, 1.68, 6.40, 5.05, fill=WHITE, border=SLATE_200, radius=0.04)
add_text(s2, 6.68, 1.92, 4.1, 0.34, "NVIDIA Tesla T4 · 40 SMs", size=15, bold=True, color=SLATE_900)
add_pill(s2, 10.62, 1.90, 1.85, 0.34, "0 Shared SMs", bg=EMERALD_50, border=EMERALD_600, fg=EMERALD_700, size=10.5)

# 8 cols x 5 rows = 40 SMs (0-15 FG sky, 16-39 BG amber)
gx0, gy0 = 6.72, 2.48
cw, ch, gap = 0.64, 0.48, 0.085
for idx in range(40):
    r, c = divmod(idx, 8)
    is_fg = idx < 16
    bx = gx0 + c * (cw + gap)
    by = gy0 + r * (ch + gap)
    shp = add_rect(s2, bx, by, cw, ch,
                   fill=SKY_50 if is_fg else AMBER_50,
                   border=SKY_600 if is_fg else AMBER_600,
                   border_pt=1.0, radius=0.18)
    tf = shp.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(0)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = f"{idx}\n{'FG' if is_fg else 'BG'}"
    run.font.name = FONT_SANS
    run.font.size = Pt(8.5)
    run.font.bold = True
    run.font.color.rgb = SKY_700 if is_fg else AMBER_800

# Legend row
add_rect(s2, 6.72, 5.42, 0.22, 0.22, fill=SKY_50, border=SKY_600, radius=0.2)
add_text(s2, 7.02, 5.40, 2.6, 0.28, "Foreground: 16 SMs (ld.cg)", size=11, bold=True, color=SKY_700)
add_rect(s2, 9.62, 5.42, 0.22, 0.22, fill=AMBER_50, border=AMBER_600, radius=0.2)
add_text(s2, 9.92, 5.40, 2.6, 0.28, "Background: 24 SMs (stream)", size=11, bold=True, color=AMBER_800)

# Shared L2 cache bar
l2 = add_rect(s2, 6.72, 5.82, 5.72, 0.66, fill=ROSE_50, border=ROSE_600, border_pt=1.3, radius=0.14)
tf = l2.text_frame
tf.vertical_anchor = MSO_ANCHOR.MIDDLE
p = tf.paragraphs[0]
p.alignment = PP_ALIGN.CENTER
r1 = p.add_run()
r1.text = "Shared 4 MiB Unified L2 Cache (No Hardware Partitioning)\n"
r1.font.name = FONT_SANS; r1.font.size = Pt(11.5); r1.font.bold = True; r1.font.color.rgb = ROSE_700
r2 = p.add_run()
r2.text = "persistingL2CacheMaxSize = 0  ·  GDDR6 DRAM (15,360 MiB)"
r2.font.name = FONT_MONO; r2.font.size = Pt(9.2); r2.font.color.rgb = SLATE_700

add_notes(s2, "Explain with the shared desk analogy: FG and BG do NOT share compute cores — 16 SMs run FG and 24 SMs run BG with 0 shared SMs. The ~2.5x slowdown (1.68 ms to 4.13 ms) happens because both streams fight over the same 4 MiB L2 cache.")

# ==============================================================================
# SLIDE 3 — OBJECTIVES & SCOPE
# ==============================================================================
s3 = prs.slides.add_slide(blank_layout)
add_chrome(s3, 3, "Objectives & Scope", "What We Built, Verified, and Strictly Scoped",
           "Five concrete engineering goals executed on commodity Tesla T4 silicon with zero simulated or fabricated data.")

objectives = [
    ("01", "2×2 Inline PTX Design",
     "Implement 4 identical-work policies (DEFAULT, LOAD_CS, STORE_CS, BOTH_CS) using C++17 if constexpr templates across 4 standalone CUDA binaries.",
     EMERALD_600, EMERALD_50),
    ("02", "ISA Lowering Proof",
     "Run cuobjdump --dump-sass on every compiled sm_75 binary to verify .cs hints truly lower to LDG.E.EF.SYS and STG.E.EF.SYS.",
     SKY_600, SKY_50),
    ("03", "Rigorous GPU Telemetry",
     "Use two nonblocking CUDA streams, randomized 9-mode paired rounds, on-device %globaltimer (1 ns), %smid, and 198/198 CPU checks.",
     VIOLET_700, VIOLET_50),
    ("04", "Controls & Boundaries",
     "Test 0/25/100% write-pressure, FP32 Embedding-Bag + 0/1 ms head-starts, 512 KiB–8 MiB FG size sweep, and 1 MiB reuse-heavy BG.",
     AMBER_600, AMBER_50),
    ("05", "Audit & Live Demo",
     "Deliver a 102/102 SHA-256 verified archive, zero-upload Colab notebook (~68 s demo), clean live React UI, and 34-page RVCE LaTeX report.",
     EMERALD_700, EMERALD_50),
]

y0 = 1.72
for num, heading, desc, accent, soft in objectives:
    add_rect(s3, 0.55, y0, 12.23, 0.80, fill=WHITE, border=SLATE_200, radius=0.14)
    badge = add_rect(s3, 0.72, y0 + 0.14, 0.62, 0.52, fill=soft, border=accent, border_pt=1.2, radius=0.22)
    tf = badge.text_frame; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = num; r.font.name = FONT_SANS; r.font.size = Pt(14); r.font.bold = True; r.font.color.rgb = accent

    add_text(s3, 1.56, y0 + 0.11, 10.9, 0.30, heading, size=14.5, bold=True, color=SLATE_900)
    add_text(s3, 1.56, y0 + 0.42, 10.95, 0.32, desc, size=11.5, color=SLATE_700)
    y0 += 0.92

# Honest scope callout
add_rect(s3, 0.55, 6.30, 12.23, 0.56, fill=AMBER_50, border=AMBER_600, border_pt=1.0, radius=0.16)
add_text(s3, 0.72, 6.30, 11.9, 0.56,
         "Important Scientific Scope:   PTX .cs / .ca / .wb are strictly cache hints on Turing (sm_75) — NOT L2 bypass or guaranteed hardware isolation.",
         size=10.8, bold=True, color=AMBER_800, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

add_notes(s3, "Highlight objective 2 and the bottom warning: we never assume the compiler kept our hint, and we never overclaim that .cs gives hard cache isolation — it is a polite evict-first hint tested directly on Tesla T4 silicon.")

# ==============================================================================
# SLIDE 4 — LITERATURE REVIEW (EXACTLY 5 PAPERS!)
# ==============================================================================
s4 = prs.slides.add_slide(blank_layout)
add_chrome(s4, 4, "Literature Review (5 Papers)", "Foundational GPU Cache & Interference Research",
           "How prior cache-bypassing and multi-tenant QoS papers motivate our commodity Turing (sm_75) empirical study.")

rows_data = [
    ["#", "Paper & Venue", "Core Idea / Approach", "Limitation vs. CacheQoS"],
    ["1", "Jia et al.\nICS '12",
     "Characterizes demand-fetched L1/L2 cache thrashing under high GPU warp concurrency and proposes cache tuning.",
     "Single-kernel focus in simulation; does not evaluate concurrent two-stream interference or PTX .cs pairing."],
    ["2", "Xie et al.\nHPCA '15",
     "Coordinated static (compile-time) and dynamic (runtime) cache bypassing to prevent thrashing and improve IPC.",
     "Evaluates single-application bypassing with custom simulator logic; no real-silicon Turing multi-stream study."],
    ["3", "Li et al.\nSC '15",
     "Locality-driven dynamic GPU cache bypassing that identifies low-reuse accesses to protect hot working sets.",
     "Relies on dynamic bypassing support not exposed on commodity Tesla T4 GPUs without hardware changes."],
    ["4", "Jog et al.\nMEMSYS '15",
     "Anatomy of GPU memory system under multi-application execution; quantifies shared cache & DRAM contention.",
     "Diagnoses multi-app memory interference but does not test software PTX load/store streaming hints as a fix."],
    ["5", "Wang et al.\nISCA '17",
     "Fine-grained hardware QoS partitioning and memory scheduling to protect latency-sensitive co-located kernels.",
     "Requires microarchitectural extensions absent on Turing Tesla T4 (no MIG or persistingL2CacheMaxSize)."],
]

tbl_shape = s4.shapes.add_table(6, 4, Inches(0.55), Inches(1.62), Inches(12.23), Inches(4.42))
tbl = tbl_shape.table
col_widths = [0.50, 2.05, 4.95, 4.73]
for i, w in enumerate(col_widths):
    tbl.columns[i].width = Inches(w)

row_heights = [0.52, 0.78, 0.78, 0.78, 0.78, 0.78]
for r_idx, h in enumerate(row_heights):
    tbl.rows[r_idx].height = Inches(h)

for r_idx, r_vals in enumerate(rows_data):
    for c_idx, val in enumerate(r_vals):
        cell = tbl.cell(r_idx, c_idx)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.11)
        cell.margin_right = Inches(0.10)
        cell.margin_top = Inches(0.06)
        cell.margin_bottom = Inches(0.06)
        cell.fill.solid()
        if r_idx == 0:
            cell.fill.fore_color.rgb = SLATE_900
            set_cell_border(cell, "0F172A", "9525")
        else:
            cell.fill.fore_color.rgb = WHITE if r_idx % 2 == 1 else SLATE_100
            set_cell_border(cell, "CBD5E1", "9525")

        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER if c_idx == 0 else PP_ALIGN.LEFT
        p.line_spacing = 1.15
        run = p.add_run()
        run.text = val
        run.font.name = FONT_SANS
        if r_idx == 0:
            run.font.size = Pt(11.5)
            run.font.bold = True
            run.font.color.rgb = WHITE
        elif c_idx == 0:
            run.font.size = Pt(12)
            run.font.bold = True
            run.font.color.rgb = EMERALD_700
        elif c_idx == 1:
            run.font.size = Pt(11.2)
            run.font.bold = True
            run.font.color.rgb = SLATE_900
        else:
            run.font.size = Pt(10.8)
            run.font.color.rgb = SLATE_700

# Research Gap Strip
add_rect(s4, 0.55, 6.20, 12.23, 0.66, fill=EMERALD_50, border=EMERALD_600, border_pt=1.1, radius=0.14)
add_text(s4, 0.78, 6.28, 11.8, 0.50,
         "Research Gap Filled by CacheQoS:   Instead of simulators or unavailable hardware QoS, we perform an ISA-verified 2×2 factorial test of standard PTX .cs load/store hints directly on commodity Tesla T4 silicon — including negative controls, real Embedding-Bag, boundary limits, and a carryover audit.",
         size=11.0, bold=True, color=EMERALD_700, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.18)

add_notes(s4, "Walk quickly through the 5 papers: the first three (Jia '12, Xie '15, Li '15) study cache bypassing mostly for single kernels or simulators; Jog '15 diagnoses multi-app memory interference; Wang '17 requires new hardware QoS absent on T4. CacheQoS tests standard software PTX hints directly on real Tesla T4 silicon.")

# ==============================================================================
# SLIDE 5 — SYSTEM PIPELINE & METHODOLOGY
# ==============================================================================
s5 = prs.slides.add_slide(blank_layout)
add_chrome(s5, 5, "Methodology", "End-to-End 6-Stage Reproducible Pipeline",
           "Designed to prevent silent compiler optimization, correctness bugs, launch-order bias, and data drift.")

add_rect(s5, 0.55, 1.65, 12.23, 3.65, fill=WHITE, border=SLATE_200, radius=0.03)
add_image_fit(s5, FIG_DIR / "fig1_pipeline.png", 0.70, 1.75, 11.93, 3.45)

cards_s5 = [
    ("Zero-Divergence Templates", "C++17 if constexpr keeps loop bounds, register math, addresses, and launch geometry (16 FG / 24 BG blocks × 256 threads) identical across all 4 policies.", SKY_50, SKY_700, SKY_100),
    ("Randomized Paired Rounds", "Each round shuffles all 9 modes (FG_SOLO, 4× BG_SOLO, 4× concurrent) across two cudaStreamNonBlocking streams. Invalid timestamps rejected (0 rejects).", EMERALD_50, EMERALD_700, EMERALD_100),
    ("Verified Archive Integrity", "22 frozen confirmation runs = 51,300 valid rows, 198/198 exact CPU reference checks, and 102/102 MANIFEST.json SHA-256 digests verified.", VIOLET_50, VIOLET_700, SLATE_200),
]
cx = 0.55
for title, body, bg, fg, bd in cards_s5:
    add_rect(s5, cx, 5.48, 3.91, 1.35, fill=bg, border=bd, border_pt=1.0, radius=0.08)
    add_text(s5, cx + 0.18, 5.60, 3.55, 0.28, title, size=12, bold=True, color=fg)
    add_text(s5, cx + 0.18, 5.90, 3.55, 0.85, body, size=10.3, color=SLATE_700, line_spacing=1.22)
    cx += 4.16

add_notes(s5, "Every run validates all 9 modes against an exact CPU reference BEFORE timing starts. Both CUDA streams are nonblocking, and every thread block writes its own 64-bit %globaltimer start/end timestamp and %smid directly on the GPU.")

# ==============================================================================
# SLIDE 6 — 2x2 FACTORIAL DESIGN & PTX -> SASS ISA PROOF
# ==============================================================================
s6 = prs.slides.add_slide(blank_layout)
add_chrome(s6, 6, "Design & ISA Proof", "2×2 Cache-Hint Matrix & Turing SASS Verification",
           "We disassembled every compiled sm_75 binary via cuobjdump to confirm .cs hints survive nvcc -O2 optimization.")

# Left: fig2_factorial_matrix.png
add_rect(s6, 0.55, 1.65, 7.15, 5.10, fill=WHITE, border=SLATE_200, radius=0.03)
add_image_fit(s6, FIG_DIR / "fig2_factorial_matrix.png", 0.65, 1.85, 6.95, 4.70)

# Right: Dark crisp PTX -> SASS code proof card
add_rect(s6, 7.95, 1.65, 4.83, 5.10, fill=SLATE_900, border=SLATE_800, radius=0.04)
add_text(s6, 8.20, 1.88, 4.35, 0.30, "VERIFIED COMPILED OUTPUT  (nvcc -O2 -arch=sm_75)", size=9.2, bold=True, color=EMERALD_100)
add_text(s6, 8.20, 2.22, 4.35, 0.30, "1. Virtual GPU Code (stage4_experiments.ptx)", size=11, bold=True, color=WHITE)
add_rect(s6, 8.20, 2.58, 4.33, 1.05, fill=SLATE_800, border=SLATE_700, radius=0.08)
add_text(s6, 8.34, 2.70, 4.05, 0.84,
         "// Line 570 (BOTH_CS load)\nld.global.cs.u32 %r11, [%rd18];\n// Line 575 (BOTH_CS store)\nst.global.cs.u32 [%rd19], %r12;",
         size=9.8, color=EMERALD_100, font=FONT_MONO, line_spacing=1.22)

add_text(s6, 8.20, 3.80, 4.35, 0.30, "2. Turing Machine Code (stage4_experiments.sass)", size=11, bold=True, color=WHITE)
add_rect(s6, 8.20, 4.16, 4.33, 1.05, fill=SLATE_800, border=EMERALD_600, border_pt=1.3, radius=0.08)
add_text(s6, 8.34, 4.28, 4.05, 0.84,
         "// Line 93  (.EF = Evict First)\n/*0220*/ LDG.E.EF.SYS R9, [R6.64+UR8];\n// Line 107 (.EF = Evict First)\n/*0290*/ STG.E.EF.SYS [R6.64+UR8], R9;",
         size=9.3, color=RGBColor(0x6E, 0xE7, 0xB7), font=FONT_MONO, line_spacing=1.22)

add_rect(s6, 8.20, 5.42, 4.33, 1.10, fill=RGBColor(0x0B, 0x2F, 0x26), border=EMERALD_600, border_pt=0.9, radius=0.08)
add_text(s6, 8.34, 5.54, 4.05, 0.88,
         "Baselines for comparison:\nDEFAULT (.ca/.wb):  LDG.E.STRONG.CTA\n                    STG.E.STRONG.CTA\nFG reads (.cg):     LDG.E.STRONG.GPU",
         size=9.3, color=EMERALD_100, font=FONT_MONO, line_spacing=1.24)

add_notes(s6, "Point to the right box: sometimes compilers drop optimization hints. Checking cuobjdump proves .cs loads lower to LDG.E.EF.SYS and .cs stores lower to STG.E.EF.SYS across all 4 compiled binaries. .EF stands for Evict First on Turing.")

# ==============================================================================
# SLIDE 7 — MAIN SYNTHETIC RESULTS
# ==============================================================================
s7 = prs.slides.add_slide(blank_layout)
add_chrome(s7, 7, "Main Results", "Main Synthetic Confirmation: 3 Seeds × 1,000 Rounds",
           "FG = 2 MiB × 64 passes  vs.  BG = 64 MiB × 8 passes (100% writes, 27,000 total rows).")

# 3 KPI cards top
kpis = [
    ("BOTH_CS P50 & P95 Saved", "+35.0% to +35.7%", "4.13–4.19 ms  →  2.66–2.72 ms", EMERALD_700, EMERALD_50, EMERALD_100),
    ("LOAD_CS P95 Tail Spike", "Stuck at ~4.15–4.21 ms", "Looks good at P50, fails at P95", ROSE_700, ROSE_50, ROSE_100),
    ("BG Logical Throughput", "+8.3% to +8.4% Gain", "95.2–96.5  →  103.2–104.5 GB/s", SKY_700, SKY_50, SKY_100),
]
kx = 0.55
for label, big, sub, fg, bg, bd in kpis:
    add_rect(s7, kx, 1.56, 3.91, 1.00, fill=bg, border=bd, border_pt=1.0, radius=0.09)
    add_text(s7, kx + 0.18, 1.65, 3.55, 0.24, label, size=10, bold=True, color=SLATE_500)
    add_text(s7, kx + 0.18, 1.89, 3.55, 0.38, big, size=20, bold=True, color=fg)
    add_text(s7, kx + 0.18, 2.27, 3.55, 0.24, sub, size=10, color=SLATE_700, font=FONT_MONO)
    kx += 4.16

add_rect(s7, 0.55, 2.70, 12.23, 3.52, fill=WHITE, border=SLATE_200, radius=0.03)
add_image_fit(s7, FIG_DIR / "fig3_main_synthetic.png", 0.65, 2.78, 12.03, 3.36)

add_rect(s7, 0.55, 6.28, 12.23, 0.60, fill=SLATE_100, border=SLATE_200, radius=0.14)
add_text(s7, 0.78, 6.28, 11.8, 0.60,
         "Key Finding:  STORE_CS alone is neutral (~0%). LOAD_CS cuts P50 (+16.3–19.4%) yet leaves P95 near DEFAULT. BG throughput rises primarily from solo streaming efficiency (BG_SOLO_LOAD_CS: 103.1–104.6 GB/s).",
         size=10.6, bold=True, color=SLATE_800, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

add_notes(s7, "P50 is the typical (median) speed; P95 catches the slowest 5% worst-case spikes. LOAD_CS looks okay at P50, but its P95 tail stays stuck right beside DEFAULT (~4.2 ms). ONLY BOTH_CS drops both P50 and P95 by ~35% across all 3 seeds — and background speed goes UP too.")

# ==============================================================================
# SLIDE 8 — WRITE-PRESSURE NEGATIVE CONTROL
# ==============================================================================
s8 = prs.slides.add_slide(blank_layout)
add_chrome(s8, 8, "Controls", "Write-Pressure Sweep: 0% / 25% / 100% Bulk Writes",
           "BG = 64 MiB × 32 passes (n = 100/seed, warp-uniform branches) — verifying our hypothesis with a clean negative control.")

add_rect(s8, 0.55, 1.62, 12.23, 3.82, fill=WHITE, border=SLATE_200, radius=0.03)
add_image_fit(s8, FIG_DIR / "fig4_write_pressure.png", 0.70, 1.70, 11.93, 3.66)

wp_cards = [
    ("0% Writes — Null Control", "LOAD_CS (+31.3–32.0%) matches BOTH_CS (+31.5–31.9%). Interaction Δ_int ≈ +7.3 to +10.2 µs (~0). Proves store hints do nothing when there are no writes!", SLATE_100, SLATE_800, SLATE_300),
    ("25% Writes — Sweet Spot", "BOTH_CS cuts latency by +53.6–53.7%, pulling FG (1.685 ms) almost all the way back to FG_SOLO (1.697–1.699 ms). Δ_int = −292.6 to −292.8 µs.", EMERALD_50, EMERALD_700, EMERALD_100),
    ("100% Writes — Heavy Contention", "BOTH_CS stays rock-solid at +34.9–35.0% across both seeds, whereas LOAD_CS swings wildly (+4.0% on s42 vs +12.1% on s123).", AMBER_50, AMBER_800, AMBER_100),
]
wx = 0.55
for heading, text, bg, fg, bd in wp_cards:
    add_rect(s8, wx, 5.58, 3.91, 1.28, fill=bg, border=bd, border_pt=1.0, radius=0.08)
    add_text(s8, wx + 0.16, 5.70, 3.59, 0.28, heading, size=12, bold=True, color=fg)
    add_text(s8, wx + 0.16, 6.00, 3.59, 0.80, text, size=10.2, color=SLATE_700, line_spacing=1.2)
    wx += 4.16

add_notes(s8, "This is our clean scientific negative control: at 0% writes, Read Hint and Both Hints overlap perfectly — proving our test harness has no hidden bias. As soon as writes appear (25% and 100%), you need BOTH hints together.")

# ==============================================================================
# SLIDE 9 — EMBEDDING-BAG & HEAD-START CONTROL
# ==============================================================================
s9 = prs.slides.add_slide(blank_layout)
add_chrome(s9, 9, "Real Workload", "FP32 Embedding-Bag & 1 ms Head-Start Control",
           "DLRM-style gather-accumulate lookup (2 MiB table, 1,024 bags, exact IEEE-754 integer-scaled CPU validation, BG 64 MiB × 32).")

add_rect(s9, 0.55, 1.62, 12.23, 3.95, fill=WHITE, border=SLATE_200, radius=0.03)
add_image_fit(s9, FIG_DIR / "fig5_embedding_headstart.png", 0.68, 1.72, 11.97, 3.75)

add_rect(s9, 0.55, 5.72, 5.95, 1.12, fill=SKY_50, border=SKY_100, border_pt=1.0, radius=0.08)
add_text(s9, 0.78, 5.84, 5.5, 0.28, "Real AI Kernel (4 Runs, n = 200 each)", size=12.5, bold=True, color=SKY_700)
add_text(s9, 0.78, 6.14, 5.5, 0.62,
         "Even on short ~71–94 µs irregular gather batches, BOTH_CS consistently cuts latency by +5.37% to +6.40% (Δ_int = −2.4 to −3.0 µs).",
         size=10.8, color=SLATE_700, line_spacing=1.2)

add_rect(s9, 6.83, 5.72, 5.95, 1.12, fill=EMERALD_50, border=EMERALD_600, border_pt=1.2, radius=0.08)
add_text(s9, 7.06, 5.84, 5.5, 0.28, "1 ms Head-Start: Single Hints Collapse!", size=12.5, bold=True, color=EMERALD_700)
add_text(s9, 7.06, 6.14, 5.5, 0.62,
         "When BG starts ~1,010 µs before FG, LOAD_CS (+0.10–0.29%) and STORE_CS (0.00–0.10%) drop to ≈ 0%, while BOTH_CS keeps +8.90% to +9.08%!",
         size=10.8, color=SLATE_800, bold=False, line_spacing=1.2)

add_notes(s9, "Examiners love real application validation. Embedding-Bag is the core bottleneck in DLRM recommendation models. Notice the right chart: if BG gets a 1 ms head-start, single-factor hints completely collapse to ~0%, while BOTH_CS holds ~9% pure synergy.")

# ==============================================================================
# SLIDE 10 — BOUNDARY LIMITS
# ==============================================================================
s10 = prs.slides.add_slide(blank_layout)
add_chrome(s10, 10, "Failure Boundaries", "When NOT to Use Streaming Hints (.cs)",
           "Single-seed exploratory probes (seed 42, n = 100) mapping exact capacity and reuse failure regimes on Tesla T4.")

add_rect(s10, 0.55, 1.62, 12.23, 3.85, fill=WHITE, border=SLATE_200, radius=0.03)
add_image_fit(s10, FIG_DIR / "fig6_boundaries.png", 0.68, 1.72, 11.97, 3.65)

add_rect(s10, 0.55, 5.62, 5.95, 1.22, fill=ROSE_50, border=ROSE_100, border_pt=1.0, radius=0.08)
add_text(s10, 0.78, 5.74, 5.5, 0.28, "Limit 1: FG Working-Set Hits 4 MiB L2 Wall", size=12, bold=True, color=ROSE_700)
add_text(s10, 0.78, 6.04, 5.5, 0.72,
         "• 512 KiB: negligible contention (+0.07%).  • 2 MiB (half L2): peak +35.06%.\n• 4 MiB (full L2): slightly HURTS (−1.20% / −1.29%).  • 8 MiB: ~69–74% overlap, gains vanish.",
         size=10.3, color=SLATE_700, line_spacing=1.24)

add_rect(s10, 6.83, 5.62, 5.95, 1.22, fill=AMBER_50, border=AMBER_100, border_pt=1.0, radius=0.08)
add_text(s10, 7.06, 5.74, 5.5, 0.28, "Limit 2: Reuse-Heavy BG (1 MiB × 512 Passes)", size=12, bold=True, color=AMBER_800)
add_text(s10, 7.06, 6.04, 5.5, 0.72,
         "Combined 1+1+2 = 4 MiB fits L2. LOAD_CS slashes logical BG throughput by −19.9% (300.46 → 240.65 GB/s)! Note: logical rate exceeds DRAM peak due to L2 hits.",
         size=10.3, color=SLATE_700, line_spacing=1.24)

add_notes(s10, "Good engineers always show where their solution fails. Hints work best when FG fits nicely inside L2 (2 MiB) and BG streams once (64 MiB). Avoid .cs when FG hits 4 MiB or when BG reuses a small 1 MiB buffer.")

# ==============================================================================
# SLIDE 11 — 2x2 INTERACTION & FORENSIC L2 CARRYOVER
# ==============================================================================
s11 = prs.slides.add_slide(blank_layout)
add_chrome(s11, 11, "Forensic Audit", "2×2 Interaction Overview & Cross-Trial L2 Carryover",
           "Super-additive synergy across all write-active runs — and the subtle unflushed-L2 artifact explaining LOAD_CS variance.")

# Left: fig7_delta_int.png
add_rect(s11, 0.55, 1.62, 6.02, 4.10, fill=WHITE, border=SLATE_200, radius=0.03)
add_image_fit(s11, FIG_DIR / "fig7_delta_int.png", 0.63, 1.72, 5.86, 3.90)
add_rect(s11, 0.55, 5.84, 6.02, 1.00, fill=EMERALD_50, border=EMERALD_100, radius=0.08)
add_text(s11, 0.74, 5.95, 5.64, 0.25, "All 22 Runs: Δ_int = BOTH − LOAD − STORE + DEFAULT", size=10.5, bold=True, color=EMERALD_700)
add_text(s11, 0.74, 6.22, 5.64, 0.54,
         "Negative (green) = super-additive bonus speedup across main, WP 25/100%, Emb-Bag, & HS. 0% write sits at zero; 1 MiB reuse flips positive (+8.9%).",
         size=9.8, color=SLATE_700, line_spacing=1.2)

# Right: fig8_carryover.png
add_rect(s11, 6.76, 1.62, 6.02, 4.10, fill=WHITE, border=SLATE_200, radius=0.03)
add_image_fit(s11, FIG_DIR / "fig8_carryover.png", 6.84, 1.72, 5.86, 3.90)
add_rect(s11, 6.76, 5.84, 6.02, 1.00, fill=ROSE_50, border=ROSE_100, radius=0.08)
add_text(s11, 6.95, 5.95, 5.64, 0.25, "Forensic Discovery: Unflushed L2 Carryover", size=10.5, bold=True, color=ROSE_700)
add_text(s11, 6.95, 6.22, 5.64, 0.54,
         "prime_fg() primes only 2 MiB of 4 MiB L2. After LOAD_CS, next LOAD_CS hits ≥ 3.8 ms 100.0% of the time (vs 4.5% after BOTH_CS) — explaining the P95 tail!",
         size=9.8, color=SLATE_700, line_spacing=1.2)

add_notes(s11, "Left shows all 22 runs in one chart: write-active tests all show green super-additive synergy. Right is our strongest forensic discovery: because L2 wasn't fully flushed between randomized trials, LOAD_CS exhibited a bimodal carryover split (4.13–4.14 ms after LOAD_CS vs 3.24 ms after BOTH_CS).")

# ==============================================================================
# SLIDE 12 — LIVE DEMO WORKFLOW (COLAB -> CLEAN UI)
# ==============================================================================
s12 = prs.slides.add_slide(blank_layout)
add_chrome(s12, 12, "Live Demo", "Zero-Upload Google Colab Run → Clean Examiner UI",
           "Live T4 reproduction (run 20261219_061319: 68.2 s, 6 jobs, 1,575 valid rows, 0 rejects, 54/54 CPU checks).")

steps = [
    ("1", "Run Colab Notebook", "6 self-contained cells embed all 4 verbatim .cu files, compile for sm_75, assert LDG/STG.E.EF.SYS, and run FAST_DEMO (~68 s).", SKY_50, SKY_600, SKY_700),
    ("2", "Auto-Download JSON", "Cell 5 runs analyze_and_export.py, writes dashboard_data.json to Drive, and auto-downloads it to your browser.", EMERALD_50, EMERALD_600, EMERALD_700),
    ("3", "Upload to Clean UI", "Drag & drop dashboard_data.json into CacheQoS Live Demo (100% offline React/Recharts) for instant simple-English charts.", VIOLET_50, VIOLET_700, VIOLET_700),
]
sx = 0.55
for num, head, body, bg, accent, fg in steps:
    add_rect(s12, sx, 1.58, 3.85, 1.24, fill=bg, border=accent, border_pt=1.1, radius=0.08)
    b = add_rect(s12, sx + 0.16, 1.74, 0.42, 0.42, fill=accent, border=None, radius=0.5)
    tf = b.text_frame; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = num; r.font.name = FONT_SANS; r.font.size = Pt(13); r.font.bold = True; r.font.color.rgb = WHITE
    add_text(s12, sx + 0.68, 1.76, 3.0, 0.30, head, size=13, bold=True, color=fg)
    add_text(s12, sx + 0.18, 2.20, 3.50, 0.56, body, size=9.4, color=SLATE_700, line_spacing=1.15)
    if num != "3":
        add_text(s12, sx + 3.86, 1.98, 0.30, 0.40, "→", size=18, bold=True, color=SLATE_500, align=PP_ALIGN.CENTER)
    sx += 4.19

add_rect(s12, 0.55, 2.98, 12.23, 3.86, fill=WHITE, border=SLATE_200, radius=0.03)
add_image_fit(s12, FIG_DIR / "fig9_colab_live.png", 0.72, 3.08, 11.89, 3.45)
add_text(s12, 0.72, 6.53, 11.89, 0.26,
         "Actual inline output from live Colab T4 FAST_DEMO run (20261219_061319): BOTH_CS P50 = 2.655 ms (+35.68%), wp25 = +54.23%, hs_d1000 = +8.63%.",
         size=9.8, italic=True, color=SLATE_500, align=PP_ALIGN.CENTER)

add_notes(s12, "This proves we can reproduce the entire benchmark live in front of the examiner in ~68 seconds on Google Colab, auto-download dashboard_data.json, and drop it straight into our clean local UI.")

# ==============================================================================
# SLIDE 13 — LIMITATIONS & FUTURE WORK
# ==============================================================================
s13 = prs.slides.add_slide(blank_layout)
add_chrome(s13, 13, "Validity & Next Steps", "Honest Limitations & Future Work",
           "Transparent scoping strengthens empirical credibility and defines clear follow-up experiments.")

# Left: Limitations
add_rect(s13, 0.55, 1.65, 5.95, 5.10, fill=WHITE, border=ROSE_100, border_pt=1.3, radius=0.04)
add_rect(s13, 0.55, 1.65, 5.95, 0.54, fill=ROSE_50, border=None, radius=None)
add_text(s13, 0.82, 1.78, 5.4, 0.30, "Current Limitations (Honest Scope)", size=14, bold=True, color=ROSE_700)
add_bullets(s13, 0.82, 2.38, 5.42, 4.18, [
    ("Single GPU architecture: ", "Measured on one virtualized Tesla T4 (sm_75); newer GPUs with larger L2 caches may differ."),
    ("Hints, not hard isolation: ", "PTX .cs guides eviction priority only — no guaranteed cache partitioning or QoS SLA."),
    ("No hardware L2 counters: ", "Shared-cloud Colab permissions block CUPTI / Nsight Compute L2 hit/eviction counters during concurrent runs."),
    ("Copy-add vs in-place RMW: ", "BG reads d_bg_in and writes separate d_bg_out (distinct lines), not in-place read-modify-write."),
    ("Unflushed L2 carryover: ", "Randomized unflushed rounds caused bimodal LOAD_CS latency; write-pressure logged 72°C / 100% pre-run."),
], size=12.0, space_after=13, line_spacing=1.22)

# Right: Future Work
add_rect(s13, 6.83, 1.65, 5.95, 5.10, fill=WHITE, border=EMERALD_100, border_pt=1.3, radius=0.04)
add_rect(s13, 6.83, 1.65, 5.95, 0.54, fill=EMERALD_50, border=None, radius=None)
add_text(s13, 7.10, 1.78, 5.4, 0.30, "Future Work Roadmap", size=14, bold=True, color=EMERALD_700)
add_bullets(s13, 7.10, 2.38, 5.42, 4.18, [
    ("Full L2 flush & steady-state mode: ", "Add explicit L2 flush between trials and blocked ordering to eliminate cross-trial carryover."),
    ("In-place RMW comparison: ", "Benchmark copy-add directly against in-place read-modify-write background kernels."),
    ("Bare-metal hardware counters: ", "Run Nsight Compute / CUPTI on dedicated GPUs with locked clocks to measure L2 miss & write-back traffic."),
    ("Newer GPU generations: ", "Compare software .cs hints against hardware cudaAccessPolicyWindow partitioning on Ampere (sm_80) and Hopper (sm_90)."),
    ("Adaptive runtime tuner: ", "Auto-enable BOTH_CS only when estimated FG footprint fits below L2 capacity and BG exhibits low reuse."),
], size=12.0, space_after=13, line_spacing=1.22)

add_notes(s13, "Never hide limitations in a viva! Stating them clearly (single T4, no CUPTI counters, copy-add kernel, L2 carryover, 72C pre-run WP log) shows strong scientific maturity.")

# ==============================================================================
# SLIDE 14 — CONCLUSION & TEAM CONTRIBUTIONS
# ==============================================================================
s14 = prs.slides.add_slide(blank_layout)
add_chrome(s14, 14, "Conclusion", "Key Takeaways & Team Contributions",
           "Summary of empirical findings and clear 2-member project ownership.")

# Top 3 takeaway cards
tk = [
    ("1. Joint Hints Win", "BOTH_CS cuts BOTH median (P50) and tail (P95) latency by +35.0–35.7% and raises BG logical speed (+8.3–8.4%). Single hints fail or spike.", EMERALD_50, EMERALD_600, EMERALD_700),
    ("2. Controls & Apps Hold", "0% write control is cleanly null. On FP32 Embedding-Bag with 1 ms head-start, single hints vanish (~0%) while BOTH_CS keeps +8.9–9.1%.", SKY_50, SKY_600, SKY_700),
    ("3. Clear Usage Rule", "Use BOTH_CS for cache-resident FG (< L2) + streaming BG. Avoid .cs when FG hits L2 capacity (≥ 4 MiB) or BG reuses small buffers.", VIOLET_50, VIOLET_700, VIOLET_700),
]
tx = 0.55
for head, body, bg, bd, fg in tk:
    add_rect(s14, tx, 1.62, 3.91, 1.60, fill=bg, border=bd, border_pt=1.2, radius=0.07)
    add_text(s14, tx + 0.20, 1.78, 3.51, 0.34, head, size=14.5, bold=True, color=fg)
    add_text(s14, tx + 0.20, 2.16, 3.51, 0.94, body, size=11.0, color=SLATE_700, line_spacing=1.24)
    tx += 4.16

# 2-Member Contributions
add_text(s14, 0.55, 3.45, 12.2, 0.32, "TEAM CONTRIBUTIONS", size=11, bold=True, color=SLATE_500)
add_rect(s14, 0.55, 3.80, 5.95, 1.72, fill=WHITE, border=SLATE_200, radius=0.06)
add_text(s14, 0.80, 3.96, 5.45, 0.34, "Varun B  (1RV24CS422)", size=15.5, bold=True, color=SLATE_900)
add_bullets(s14, 0.80, 4.34, 5.45, 1.12, [
    "2×2 inline PTX CUDA kernels & warp-uniform write-pressure sweep.",
    "cuobjdump SASS lowering proof (LDG/STG.E.EF.SYS) & zero-upload Colab pipeline.",
    "Clean live demo UI (React/Vite/Recharts) & live Colab JSON integration.",
], size=10.6, space_after=5, line_spacing=1.18)

add_rect(s14, 6.83, 3.80, 5.95, 1.72, fill=WHITE, border=SLATE_200, radius=0.06)
add_text(s14, 7.08, 3.96, 5.45, 0.34, "Yashvanth K  (1RV24CS425)", size=15.5, bold=True, color=SLATE_900)
add_bullets(s14, 7.08, 4.34, 5.45, 1.12, [
    "On-device %globaltimer / %smid telemetry & interval-union overlap engine.",
    "FP32 Embedding-Bag kernel, 1 ms head-start delay & exact CPU validation.",
    "Statistical analysis, carryover audit, boundary probes & report figures.",
], size=10.6, space_after=5, line_spacing=1.18)

# Thank You Banner
add_rect(s14, 0.55, 5.76, 12.23, 1.05, fill=SLATE_900, border=None, radius=0.08)
add_text(s14, 0.90, 5.94, 8.2, 0.42, "Thank You!  Questions & Live Demo Welcome", size=22, bold=True, color=WHITE)
add_text(s14, 0.90, 6.38, 9.2, 0.30,
         "Guided by Prof. Rajatha (Assistant Professor, Dept. of CSE, RVCE)  ·  CS372IA  ·  102/102 SHA-256 Verified",
         size=11.0, color=EMERALD_100)
if LOGO_PATH.exists():
    add_rect(s14, 11.72, 5.90, 0.78, 0.78, fill=WHITE, border=None, radius=0.14)
    add_image_fit(s14, LOGO_PATH, 11.78, 5.96, 0.66, 0.66)

add_notes(s14, "Summarize the 3 takeaways, introduce our clean 2-member ownership, and invite the examiners to ask questions or watch the live Colab -> Web UI demo!")

prs.save(str(OUT_PPTX))
print(f"[OK] Saved {OUT_PPTX} ({OUT_PPTX.stat().st_size:,} bytes, {len(prs.slides)} slides)")
