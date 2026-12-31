from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
from pptx.oxml import parse_xml

ROOT = Path(r"V:\PROJECTS\PROJECT-4")
FIG_DIR = ROOT / "report_cacheqos" / "figures"
LOGO_PATH = ROOT / "report_cacheqos" / "rvce.png"
OUT_PPTX = ROOT / "presentation" / "CacheQoS_7Slide_Presentation.pptx"
OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

BG_CANVAS   = RGBColor(0xF6, 0xF8, 0xFB)
WHITE       = RGBColor(0xFF, 0xFF, 0xFF)
SLATE_900   = RGBColor(0x0F, 0x17, 0x2A)
SLATE_800   = RGBColor(0x1E, 0x29, 0x3B)
SLATE_700   = RGBColor(0x33, 0x41, 0x55)
SLATE_500   = RGBColor(0x64, 0x74, 0x8B)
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
VIOLET_100  = RGBColor(0xED, 0xE9, 0xFE)
VIOLET_50   = RGBColor(0xF5, 0xF3, 0xFF)

ROSE_700    = RGBColor(0xBE, 0x12, 0x3C)
ROSE_600    = RGBColor(0xE1, 0x1D, 0x48)
ROSE_100    = RGBColor(0xFF, 0xE4, 0xE6)
ROSE_50     = RGBColor(0xFF, 0xF1, 0xF2)

FONT_SANS = "Segoe UI"
FONT_MONO = "Consolas"
TOTAL_SLIDES = 7


def set_bg(slide, color=BG_CANVAS):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def add_rect(slide, x, y, w, h, fill=WHITE, border=SLATE_200, border_pt=1.0, radius=None):
    st = MSO_SHAPE.ROUNDED_RECTANGLE if radius is not None else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(st, Inches(x), Inches(y), Inches(w), Inches(h))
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


def add_bullets(slide, x, y, w, h, items, size=13, color=SLATE_700, space_after=8, line_spacing=1.20):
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
            r0 = p.add_run(); r0.text = "▪  "; r0.font.name = FONT_SANS; r0.font.size = Pt(size); r0.font.bold = True; r0.font.color.rgb = EMERALD_600
            r1 = p.add_run(); r1.text = lead; r1.font.name = FONT_SANS; r1.font.size = Pt(size); r1.font.bold = True; r1.font.color.rgb = SLATE_900
            r2 = p.add_run(); r2.text = body; r2.font.name = FONT_SANS; r2.font.size = Pt(size); r2.font.color.rgb = color
        else:
            r0 = p.add_run(); r0.text = "▪  " + item; r0.font.name = FONT_SANS; r0.font.size = Pt(size); r0.font.color.rgb = color
    return tb


def add_pill(slide, x, y, w, h, text, bg=EMERALD_50, border=EMERALD_100, fg=EMERALD_700, size=9.5, bold=True, font=FONT_SANS):
    shp = add_rect(slide, x, y, w, h, fill=bg, border=border, border_pt=0.9, radius=0.5)
    tf = shp.text_frame
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.06)
    tf.margin_top = tf.margin_bottom = Inches(0.0)
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = text; r.font.name = font; r.font.size = Pt(size); r.font.bold = bold; r.font.color.rgb = fg
    return shp


def add_image_fit(slide, img_path, box_x, box_y, box_w, box_h):
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = min(box_w / iw, box_h / ih)
    nw, nh = iw * ratio, ih * ratio
    nx = box_x + (box_w - nw) / 2
    ny = box_y + (box_h - nh) / 2
    return slide.shapes.add_picture(str(img_path), Inches(nx), Inches(ny), width=Inches(nw), height=Inches(nh))


def set_cell_border(cell, border_color="CBD5E1", border_width="9525"):
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        ex = tcPr.find(qn(tag))
        if ex is not None:
            tcPr.remove(ex)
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
    add_rect(slide, 0, 0, 13.333, 0.08, fill=EMERALD_600, border=None)
    add_pill(slide, 0.55, 0.28, max(1.60, len(section_tag) * 0.095 + 0.36), 0.30,
             section_tag.upper(), bg=EMERALD_50, border=EMERALD_100, fg=EMERALD_700, size=9.2)
    add_text(slide, 0.55, 0.62, 11.4, 0.50, title, size=25, bold=True, color=SLATE_900, line_spacing=1.05)
    if subtitle:
        add_text(slide, 0.55, 1.12, 11.8, 0.30, subtitle, size=12.5, color=SLATE_500)
    if LOGO_PATH.exists():
        add_image_fit(slide, LOGO_PATH, 12.16, 0.22, 0.62, 0.62)
    add_rect(slide, 0.55, 7.02, 12.23, 0.015, fill=SLATE_200, border=None)
    add_text(slide, 0.55, 7.08, 9.2, 0.28,
             "CacheQoS  ·  RV College of Engineering  ·  CS372IA (2026–2027)  ·  Varun B (1RV24CS422) & Yashvanth K (1RV24CS425)",
             size=9.5, color=SLATE_500)
    add_text(slide, 11.3, 7.08, 1.48, 0.28, f"{slide_num} / {TOTAL_SLIDES}",
             size=9.5, bold=True, color=SLATE_700, align=PP_ALIGN.RIGHT)


prs = Presentation()
prs.slide_width = SLIDE_W
prs.slide_height = SLIDE_H
blank = prs.slide_layouts[6]

# ==============================================================================
# SLIDE 1 — INTRODUCTION (doubles as clean Title + Intro slide!)
# ==============================================================================
s1 = prs.slides.add_slide(blank)
set_bg(s1, WHITE)
add_rect(s1, 0, 0, 0.22, 7.5, fill=EMERALD_600, border=None)
add_rect(s1, 0.22, 0, 0.06, 7.5, fill=SKY_600, border=None)
add_rect(s1, 9.10, 0, 4.233, 7.5, fill=SLATE_100, border=None)

# RVCE header
if LOGO_PATH.exists():
    add_image_fit(s1, LOGO_PATH, 0.68, 0.42, 0.86, 0.86)
add_text(s1, 1.70, 0.46, 7.1, 0.34, "RV COLLEGE OF ENGINEERING®, BENGALURU-560059", size=13.5, bold=True, color=SLATE_900)
add_text(s1, 1.70, 0.78, 7.1, 0.26, "Dept. of Computer Science & Engineering  ·  CS372IA (7th Sem, 2026–2027)", size=10.5, color=EMERALD_700, bold=True)

# Title + Intro tag
add_pill(s1, 0.68, 1.56, 1.78, 0.30, "1 · INTRODUCTION", bg=EMERALD_50, border=EMERALD_100, fg=EMERALD_700, size=9.2)
add_text(s1, 0.68, 1.98, 8.1, 0.74, "CacheQoS", size=44, bold=True, color=SLATE_900, line_spacing=1.0)
add_text(s1, 0.68, 2.74, 8.0, 0.78,
         "Load/Store Streaming Hints for Concurrent GPU\nInterference Mitigation on NVIDIA Tesla T4 (sm_75)",
         size=19, bold=True, color=SLATE_700, line_spacing=1.22)

# Clean Introduction box
add_rect(s1, 0.68, 3.74, 8.02, 2.86, fill=BG_CANVAS, border=SLATE_200, radius=0.04)
add_text(s1, 0.96, 3.92, 7.4, 0.28, "PROJECT OVERVIEW", size=10, bold=True, color=SKY_700)
add_bullets(s1, 0.96, 4.26, 7.45, 2.22, [
    ("Multi-stream GPUs: ", "Modern GPUs run multiple CUDA streams together to boost hardware utilization."),
    ("Shared L2 cache: ", "On NVIDIA Tesla T4 (40 SMs, 4 MiB L2), there is no hardware cache partitioning."),
    ("Our idea (PTX .cs hints): ", "Mark one-time background reads and writes as “evict first” so urgent foreground data stays resident in L2."),
    ("Empirical scope: ", "Strictly measured on real Tesla T4 silicon across 22 confirmation runs (51,300 valid trials). Note: .cs is a hint, not hard isolation."),
], size=12.0, space_after=8, line_spacing=1.20)

# Right panel: Team + Guide + Key Result
add_rect(s1, 9.48, 0.80, 3.45, 2.18, fill=WHITE, border=SLATE_200, radius=0.05)
add_text(s1, 9.74, 0.98, 2.9, 0.26, "SUBMITTED BY", size=9.8, bold=True, color=EMERALD_700)
add_text(s1, 9.74, 1.32, 2.9, 0.32, "Varun B", size=15.5, bold=True, color=SLATE_900)
add_text(s1, 9.74, 1.62, 2.9, 0.26, "1RV24CS422", size=11.5, color=SLATE_500, font=FONT_MONO)
add_text(s1, 9.74, 2.02, 2.9, 0.32, "Yashvanth K", size=15.5, bold=True, color=SLATE_900)
add_text(s1, 9.74, 2.32, 2.9, 0.26, "1RV24CS425", size=11.5, color=SLATE_500, font=FONT_MONO)

add_rect(s1, 9.48, 3.22, 3.45, 1.66, fill=WHITE, border=SLATE_200, radius=0.05)
add_text(s1, 9.74, 3.40, 2.9, 0.26, "UNDER THE GUIDANCE OF", size=9.8, bold=True, color=SKY_700)
add_text(s1, 9.74, 3.74, 2.9, 0.34, "Prof. Rajatha", size=16.5, bold=True, color=SLATE_900)
add_text(s1, 9.74, 4.08, 2.9, 0.26, "Assistant Professor", size=12, color=SLATE_700)
add_text(s1, 9.74, 4.36, 2.9, 0.26, "Dept. of CSE, RVCE", size=11.5, color=SLATE_500)

add_rect(s1, 9.48, 5.12, 3.45, 1.48, fill=EMERALD_50, border=EMERALD_100, radius=0.06)
add_text(s1, 9.74, 5.30, 2.9, 0.26, "AT A GLANCE", size=9.8, bold=True, color=EMERALD_700)
add_text(s1, 9.74, 5.60, 2.9, 0.85,
         "~35% faster P50 & P95\n+8.3% BG throughput\n102/102 SHA-256 verified",
         size=12.5, bold=True, color=SLATE_900, line_spacing=1.28)

add_text(s1, 0.68, 7.02, 8.0, 0.28, "Parallel Architecture and GPU Programming (CS372IA)  ·  RVCE Bengaluru", size=9.5, color=SLATE_500)
add_text(s1, 11.3, 7.02, 1.48, 0.28, f"1 / {TOTAL_SLIDES}", size=9.5, bold=True, color=SLATE_700, align=PP_ALIGN.RIGHT)
add_notes(s1, "Welcome examiners. I am Varun B with Yashvanth K, guided by Prof. Rajatha. CacheQoS studies whether simple PTX streaming cache hints (.cs) can reduce latency interference between two concurrent CUDA streams sharing a Tesla T4's 4 MiB L2 cache.")

# ==============================================================================
# SLIDE 2 — PROBLEM STATEMENT
# ==============================================================================
s2 = prs.slides.add_slide(blank)
add_chrome(s2, 2, "2 · Problem Statement", "Two GPU Streams Fighting Over One Shared L2 Cache",
           "Even on completely disjoint compute cores (0 shared SMs), a streaming background kernel evicts urgent foreground data.")

add_rect(s2, 0.55, 1.66, 5.60, 3.22, fill=WHITE, border=SLATE_200, radius=0.04)
add_text(s2, 0.85, 1.88, 5.0, 0.28, "PROBLEM STATEMENT", size=10.5, bold=True, color=AMBER_800)
add_text(s2, 0.85, 2.22, 5.0, 1.38,
         "Design, implement, ISA-verify, and benchmark a reproducible 2×2 factorial CUDA study on an NVIDIA Tesla T4 (sm_75) to evaluate the separate and combined effects of background PTX streaming hints (ld.global.cs and st.global.cs) on concurrent foreground latency (P50 & P95) and background throughput.",
         size=12.6, color=SLATE_800, line_spacing=1.28)
add_bullets(s2, 0.85, 3.68, 5.0, 1.05, [
    ("Shared desk analogy: ", "A 64 MiB streaming job keeps knocking a 2 MiB urgent job out of the 4 MiB L2 cache."),
    ("No hardware fix on T4: ", "L2 partitioning and MIG are unavailable on Turing."),
], size=11.5, space_after=6, line_spacing=1.18)

add_rect(s2, 0.55, 5.10, 5.60, 1.62, fill=ROSE_50, border=ROSE_100, radius=0.05)
add_text(s2, 0.85, 5.28, 5.0, 0.26, "OBSERVED SLOWDOWN WITHOUT HINTS (DEFAULT)", size=9.8, bold=True, color=ROSE_700)
add_text(s2, 0.85, 5.66, 2.42, 0.66, "2.5× Slower", size=24, bold=True, color=ROSE_600, valign=MSO_ANCHOR.MIDDLE)
add_text(s2, 3.28, 5.64, 2.65, 0.72, "FG alone:  1.68 ms\nWith BG:   4.13 ms\n(stage4_main_seed42)",
         size=11.2, bold=True, color=SLATE_800, font=FONT_MONO, line_spacing=1.22)

# Right: 40-SM T4 layout
add_rect(s2, 6.40, 1.66, 6.38, 5.06, fill=WHITE, border=SLATE_200, radius=0.04)
add_text(s2, 6.70, 1.90, 4.1, 0.34, "NVIDIA Tesla T4 · 40 SMs", size=15, bold=True, color=SLATE_900)
add_pill(s2, 10.60, 1.88, 1.86, 0.34, "0 Shared SMs", bg=EMERALD_50, border=EMERALD_600, fg=EMERALD_700, size=10.5)

gx0, gy0, cw, ch, gap = 6.73, 2.46, 0.64, 0.48, 0.085
for idx in range(40):
    r, c = divmod(idx, 8)
    is_fg = idx < 16
    shp = add_rect(s2, gx0 + c * (cw + gap), gy0 + r * (ch + gap), cw, ch,
                   fill=SKY_50 if is_fg else AMBER_50,
                   border=SKY_600 if is_fg else AMBER_600, border_pt=1.0, radius=0.18)
    tf = shp.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(0)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    run = p.add_run(); run.text = f"{idx}\n{'FG' if is_fg else 'BG'}"
    run.font.name = FONT_SANS; run.font.size = Pt(8.5); run.font.bold = True
    run.font.color.rgb = SKY_700 if is_fg else AMBER_800

add_rect(s2, 6.73, 5.40, 0.22, 0.22, fill=SKY_50, border=SKY_600, radius=0.2)
add_text(s2, 7.03, 5.38, 2.6, 0.28, "Foreground: 16 SMs (ld.cg)", size=11, bold=True, color=SKY_700)
add_rect(s2, 9.60, 5.40, 0.22, 0.22, fill=AMBER_50, border=AMBER_600, radius=0.2)
add_text(s2, 9.90, 5.38, 2.6, 0.28, "Background: 24 SMs (stream)", size=11, bold=True, color=AMBER_800)

l2 = add_rect(s2, 6.73, 5.82, 5.71, 0.66, fill=ROSE_50, border=ROSE_600, border_pt=1.3, radius=0.14)
tf = l2.text_frame; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
r1 = p.add_run(); r1.text = "Shared 4 MiB Unified L2 Cache (No Hardware Partitioning)\n"
r1.font.name = FONT_SANS; r1.font.size = Pt(11.3); r1.font.bold = True; r1.font.color.rgb = ROSE_700
r2 = p.add_run(); r2.text = "persistingL2CacheMaxSize = 0  ·  15,360 MiB GDDR6"
r2.font.name = FONT_MONO; r2.font.size = Pt(9.2); r2.font.color.rgb = SLATE_700

add_notes(s2, "Highlight that FG (16 SMs) and BG (24 SMs) do NOT share a single SM — the entire 2.5x slowdown (1.68 ms to 4.13 ms) comes from fighting over the shared 4 MiB L2 cache and memory system.")

# ==============================================================================
# SLIDE 3 — OBJECTIVES (EXACTLY 4 BULLET POINTS)
# ==============================================================================
s3 = prs.slides.add_slide(blank)
add_chrome(s3, 3, "3 · Objectives", "Project Objectives",
           "Four focused goals covering implementation, hardware verification, real-workload benchmarking, and reproducibility.")

objs = [
    ("01", "Implement 2×2 Inline PTX Cache-Hint Policies",
     "Build four identical-work CUDA policies — DEFAULT (.ca/.wb), LOAD_CS (.cs/.wb), STORE_CS (.ca/.cs), and BOTH_CS (.cs/.cs) — using compile-time C++17 templates across four standalone sm_75 binaries.",
     EMERALD_600, EMERALD_50),
    ("02", "Verify PTX-to-SASS Lowering on Turing Silicon",
     "Disassemble all compiled binaries via cuobjdump --dump-sass to prove that ld.global.cs and st.global.cs lower to evict-first instructions (LDG.E.EF.SYS and STG.E.EF.SYS) instead of being optimized away.",
     SKY_600, SKY_50),
    ("03", "Measure Concurrent Performance with Rigorous Controls",
     "Benchmark paired randomized 9-mode rounds across two nonblocking CUDA streams using on-device %globaltimer (1 ns) and %smid telemetry, exact CPU validation, 0/25/100% write controls, and FP32 Embedding-Bag.",
     VIOLET_700, VIOLET_50),
    ("04", "Identify Failure Limits & Build Reproducible Tooling",
     "Map boundary limits (4 MiB L2 wall, 1 MiB reuse loss), audit cross-trial L2 carryover, and package a 102/102 SHA-256 verified archive, zero-upload Colab notebook, and simple-English live demo dashboard.",
     AMBER_600, AMBER_50),
]

oy = 1.78
for num, head, desc, accent, soft in objs:
    add_rect(s3, 0.55, oy, 12.23, 1.06, fill=WHITE, border=SLATE_200, radius=0.12)
    b = add_rect(s3, 0.80, oy + 0.22, 0.72, 0.62, fill=soft, border=accent, border_pt=1.4, radius=0.22)
    tf = b.text_frame; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = num; r.font.name = FONT_SANS; r.font.size = Pt(16); r.font.bold = True; r.font.color.rgb = accent
    add_text(s3, 1.76, oy + 0.16, 10.7, 0.34, head, size=16, bold=True, color=SLATE_900)
    add_text(s3, 1.76, oy + 0.52, 10.7, 0.44, desc, size=12.2, color=SLATE_700, line_spacing=1.18)
    oy += 1.24

add_notes(s3, "Four crisp objectives: (1) build the 4 inline PTX policies, (2) prove they survive compilation into LDG/STG.E.EF.SYS, (3) measure rigorously with real controls and Embedding-Bag, and (4) find limits and deliver reproducible Colab + demo tooling.")

# ==============================================================================
# SLIDE 4 — LITERATURE SURVEY (5 PAPERS, REVERSE CHRONOLOGICAL + YEAR + PUBLISHER)
# ==============================================================================
s4 = prs.slides.add_slide(blank)
add_chrome(s4, 4, "4 · Literature Survey", "Literature Survey (Reverse Chronological Order)",
           "Five peer-reviewed papers ordered from newest (2025) to oldest (2012), showing publisher/venue and research gap.")

lit_rows = [
    ["Year", "Authors & Title", "Published In (Venue)", "Key Contribution & Gap vs. CacheQoS"],
    ["2025",
     "V. Elvinger et al.\n“Measuring GPU performance interference in multi-tenant environments”",
     "ACM\nSoCC '25\n(Cloud Computing)",
     "Characterizes multi-tenant GPU slowdown in the cloud; focuses on measurement/scheduling, not PTX .cs load/store pairing."],
    ["2017",
     "H. Wang et al.\n“Quality of service support for fine-grained sharing on GPUs”",
     "ACM / IEEE\nISCA '17\n(Computer Arch.)",
     "Proposes fine-grained hardware QoS partitioning for shared GPUs; requires hardware extensions absent on Tesla T4."],
    ["2015",
     "C. Li et al.\n“Locality-driven dynamic GPU cache bypassing”",
     "IEEE / ACM\nSC '15\n(Supercomputing)",
     "Dynamic locality-based bypassing to protect hot cache lines; relies on runtime support not exposed on commodity T4."],
    ["2015",
     "X. Xie et al.\n“Coordinated static and dynamic cache bypassing for GPUs”",
     "IEEE\nHPCA '15\n(High Perf. Arch.)",
     "Combines static and dynamic cache bypassing to reduce thrashing; single-application simulator study, no 2-stream PTX test."],
    ["2012",
     "W. Jia, K. A. Shaw & M. Martonosi\n“Characterizing and improving the use of demand-fetched caches in GPUs”",
     "ACM\nICS '12\n(Supercomputing)",
     "Foundational study of GPU cache thrashing under high warp concurrency; single-kernel focus without multi-stream QoS hints."],
]

tbl_shp = s4.shapes.add_table(6, 4, Inches(0.55), Inches(1.58), Inches(12.23), Inches(4.52))
tbl = tbl_shp.table
widths = [0.82, 4.15, 2.26, 5.00]
for i, w in enumerate(widths):
    tbl.columns[i].width = Inches(w)
heights = [0.50, 0.80, 0.80, 0.80, 0.80, 0.80]
for i, h in enumerate(heights):
    tbl.rows[i].height = Inches(h)

for r_idx, row in enumerate(lit_rows):
    for c_idx, val in enumerate(row):
        cell = tbl.cell(r_idx, c_idx)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.10)
        cell.margin_right = Inches(0.09)
        cell.margin_top = Inches(0.05)
        cell.margin_bottom = Inches(0.05)
        cell.fill.solid()
        if r_idx == 0:
            cell.fill.fore_color.rgb = SLATE_900
            set_cell_border(cell, "0F172A")
        else:
            cell.fill.fore_color.rgb = WHITE if r_idx % 2 == 1 else SLATE_100
            set_cell_border(cell, "CBD5E1")
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER if c_idx in (0, 2) else PP_ALIGN.LEFT
        p.line_spacing = 1.14
        run = p.add_run(); run.text = val; run.font.name = FONT_SANS
        if r_idx == 0:
            run.font.size = Pt(11); run.font.bold = True; run.font.color.rgb = WHITE
        elif c_idx == 0:
            run.font.size = Pt(12.5); run.font.bold = True; run.font.color.rgb = EMERALD_700
        elif c_idx == 1:
            run.font.size = Pt(10.0); run.font.bold = True; run.font.color.rgb = SLATE_900
        elif c_idx == 2:
            run.font.size = Pt(10.0); run.font.bold = True; run.font.color.rgb = SKY_700
        else:
            run.font.size = Pt(10.2); run.font.color.rgb = SLATE_700

add_rect(s4, 0.55, 6.26, 12.23, 0.58, fill=EMERALD_50, border=EMERALD_600, border_pt=1.1, radius=0.14)
add_text(s4, 0.76, 6.26, 11.8, 0.58,
         "Gap Addressed by CacheQoS:   ISA-verified 2×2 factorial test of standard PTX .cs load/store hints directly on commodity Tesla T4 silicon — with 0/25/100% write controls, real Embedding-Bag, boundary limits, and carryover audit.",
         size=10.8, bold=True, color=EMERALD_700, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

add_notes(s4, "Note the reverse chronological order: 2025 (ACM SoCC '25) -> 2017 (ACM/IEEE ISCA '17) -> 2015 Nov (IEEE/ACM SC '15) -> 2015 Feb (IEEE HPCA '15) -> 2012 (ACM ICS '12). Notice both year and publisher/venue are clearly shown.")

# ==============================================================================
# SLIDE 5 — METHODOLOGY
# ==============================================================================
s5 = prs.slides.add_slide(blank)
add_chrome(s5, 5, "5 · Methodology", "Six-Stage Reproducible Methodology & 2×2 Policy Matrix",
           "Identical kernel work across all four cache-hint policies, randomized paired rounds, and verified Turing SASS lowering.")

# Top: Pipeline diagram
add_rect(s5, 0.55, 1.56, 12.23, 3.16, fill=WHITE, border=SLATE_200, radius=0.03)
add_image_fit(s5, FIG_DIR / "fig1_pipeline.png", 0.68, 1.64, 11.97, 3.00)

# Bottom 4 policy cards + ISA strip
policies = [
    ("DEFAULT", "ld.ca / st.wb", "LDG/STG.E.STRONG.CTA", "Baseline interference", AMBER_50, AMBER_600, AMBER_800),
    ("LOAD_CS", "ld.cs / st.wb", "LDG.E.EF.SYS (load)", "Read-only evict-first", SKY_50, SKY_600, SKY_700),
    ("STORE_CS", "ld.ca / st.cs", "STG.E.EF.SYS (store)", "Write-only evict-first", VIOLET_50, VIOLET_700, VIOLET_700),
    ("BOTH_CS", "ld.cs / st.cs", "LDG + STG.E.EF.SYS", "Joint evict-first (Best)", EMERALD_50, EMERALD_600, EMERALD_700),
]
px = 0.55
for name, ptx, sass, role, bg, bd, fg in policies:
    add_rect(s5, px, 4.90, 2.91, 1.24, fill=bg, border=bd, border_pt=1.2, radius=0.09)
    add_text(s5, px + 0.16, 5.02, 2.59, 0.28, name, size=12.5, bold=True, color=fg)
    add_text(s5, px + 0.16, 5.32, 2.59, 0.24, f"PTX:  {ptx}", size=9.6, bold=True, color=SLATE_800, font=FONT_MONO)
    add_text(s5, px + 0.16, 5.56, 2.59, 0.24, sass, size=9.0, color=SLATE_700, font=FONT_MONO)
    add_text(s5, px + 0.16, 5.82, 2.59, 0.24, role, size=9.8, italic=True, color=SLATE_500)
    px += 3.106

add_rect(s5, 0.55, 6.28, 12.23, 0.56, fill=SLATE_900, border=None, radius=0.14)
add_text(s5, 0.72, 6.28, 11.90, 0.56,
         "Metrics & Validation:  On-device %globaltimer (1 ns) & %smid  ·  Randomized 9-mode rounds (2 nonblocking streams)  ·  198/198 CPU checks  ·  Δ_int = BOTH − LOAD − STORE + DEFAULT",
         size=9.4, bold=True, color=EMERALD_100, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

add_notes(s5, "Explain the 6 stages quickly: build & cuobjdump SASS check, exact CPU validation before timing, randomized 9-mode rounds on 2 nonblocking streams, %globaltimer/%smid telemetry, SHA-256 frozen archive, and Colab/UI analysis. Mention all 4 policies share identical loops and addresses.")

# ==============================================================================
# SLIDE 6 — TOOLS & TECHNOLOGIES USED
# ==============================================================================
s6 = prs.slides.add_slide(blank)
add_chrome(s6, 6, "6 · Tools & Technologies", "Tools, Hardware & Technologies Used",
           "Complete stack spanning GPU hardware, CUDA compilation, ISA auditing, statistics, cloud notebooks, and live demo UI.")

tech_cards = [
    ("GPU Hardware", "Execution Target", [
        "NVIDIA Tesla T4 (Turing, sm_75)",
        "40 SMs · 4,096 KiB unified L2 cache",
        "15,360 MiB GDDR6 · Driver 580.82.07",
    ], SKY_50, SKY_600, SKY_700),
    ("CUDA & Compiler", "Kernel Implementation", [
        "CUDA C++17 (if constexpr templates)",
        "Inline PTX (.ca, .wb, .cg, .cs)",
        "CUDA Toolkit 13.0 (nvcc -O2 -arch=sm_75)",
    ], EMERALD_50, EMERALD_600, EMERALD_700),
    ("ISA & Telemetry Tools", "Verification & Timing", [
        "cuobjdump --dump-sass (ELF/SASS audit)",
        "On-device %globaltimer (1 ns) & %smid",
        "nvidia-smi environment logging",
    ], VIOLET_50, VIOLET_700, VIOLET_700),
    ("Python Analysis Stack", "Stats & Visualization", [
        "Python 3.13 (stdlib analyze_and_export.py)",
        "NumPy, Pandas, SciPy, Matplotlib",
        "SHA-256 manifest hashing (hashlib)",
    ], AMBER_50, AMBER_600, AMBER_800),
    ("Cloud & Live Demo UI", "Reproducibility & Frontend", [
        "Google Colab (Tesla T4, auto-download JSON)",
        "React 18, TypeScript, Vite 6.4",
        "Tailwind CSS, Recharts, Lucide Icons",
    ], ROSE_50, ROSE_600, ROSE_700),
    ("Documentation & Assets", "Reporting & Presentation", [
        "LaTeX (MiKTeX / pdflatex — 34-page report)",
        "python-pptx (automated widescreen deck)",
        "Git & JSON metadata provenance tracking",
    ], SLATE_100, SLATE_700, SLATE_900),
]

positions = [(0.55, 1.66), (4.71, 1.66), (8.87, 1.66), (0.55, 4.22), (4.71, 4.22), (8.87, 4.22)]
for (x, y), (cat, sub, items, bg, accent, fg) in zip(positions, tech_cards):
    add_rect(s6, x, y, 3.91, 2.34, fill=WHITE, border=SLATE_200, radius=0.06)
    add_rect(s6, x, y, 3.91, 0.56, fill=bg, border=None, radius=None)
    add_rect(s6, x, y, 0.09, 0.56, fill=accent, border=None)
    add_text(s6, x + 0.22, y + 0.08, 3.55, 0.26, cat, size=13.5, bold=True, color=fg)
    add_text(s6, x + 0.22, y + 0.31, 3.55, 0.22, sub, size=9.2, bold=True, color=SLATE_500)
    add_bullets(s6, x + 0.20, y + 0.72, 3.52, 1.50, items, size=11.0, space_after=9, line_spacing=1.20)

add_rect(s6, 0.55, 6.72, 12.23, 0.01, fill=BG_CANVAS, border=None)  # spacer
add_notes(s6, "Walk briefly across the 6 boxes: Tesla T4 hardware -> CUDA C++17 + inline PTX -> cuobjdump & %globaltimer -> Python analysis -> Colab + React live demo UI -> LaTeX report.")

# ==============================================================================
# SLIDE 7 — CONCLUSION
# ==============================================================================
s7 = prs.slides.add_slide(blank)
add_chrome(s7, 7, "7 · Conclusion", "Key Findings, Limits & Conclusion",
           "Across 22 frozen runs (51,300 valid trials, 0 rejects) and a live 68.2 s Colab T4 run (1,575 rows).")

# Left: concise result bullets
add_rect(s7, 0.55, 1.62, 6.00, 4.02, fill=WHITE, border=SLATE_200, radius=0.04)
add_text(s7, 0.84, 1.84, 5.4, 0.28, "EXPERIMENTAL CONCLUSIONS", size=10.5, bold=True, color=EMERALD_700)
add_bullets(s7, 0.84, 2.20, 5.42, 3.28, [
    ("Joint hints win (BOTH_CS): ", "Cuts BOTH median (P50) and tail (P95) latency by +35.0–35.7% (4.13–4.19 ms → 2.66–2.72 ms) and lifts BG logical speed (+8.3–8.4%)."),
    ("Single hints fall short: ", "STORE_CS alone is neutral (~0%). LOAD_CS cuts P50 but leaves P95 spiked near baseline (~4.15–4.21 ms) due to L2 carryover."),
    ("Controls & real app hold: ", "0% writes give a clean null control (Δ_int ≈ 0). On Embedding-Bag + 1 ms head-start, single hints collapse (~0%) while BOTH_CS keeps +8.9–9.1%."),
    ("Know the limits: ", "Avoid .cs when FG hits L2 capacity (≥ 4 MiB, −1.3%) or BG reuses 1 MiB data (−19.9% BG drop with LOAD_CS). Hints ≠ hard isolation."),
], size=11.6, space_after=10, line_spacing=1.18)

# Right: Compact Main Synthetic chart (visual proof!)
add_rect(s7, 6.78, 1.62, 6.00, 4.02, fill=WHITE, border=SLATE_200, radius=0.04)
add_text(s7, 7.02, 1.80, 5.5, 0.26, "MAIN RESULT: 3 SEEDS × 1,000 ROUNDS", size=10, bold=True, color=SKY_700)
add_image_fit(s7, FIG_DIR / "fig3_main_synthetic.png", 6.88, 2.12, 5.80, 3.12)
add_text(s7, 7.02, 5.28, 5.52, 0.28,
         "Verified live on Colab T4 FAST_DEMO: BOTH_CS P50 = 2.655 ms (+35.68%)",
         size=9.4, italic=True, color=SLATE_500, align=PP_ALIGN.CENTER)

# Bottom Thank You / Future Work strip
add_rect(s7, 0.55, 5.84, 12.23, 1.00, fill=SLATE_900, border=None, radius=0.08)
add_text(s7, 0.90, 5.98, 10.65, 0.36, "Thank You!  —  Future Work: Full L2 Flush, In-Place RMW, Nsight Counters & Ampere/Hopper", size=13.8, bold=True, color=WHITE, valign=MSO_ANCHOR.MIDDLE)
add_text(s7, 0.90, 6.38, 10.2, 0.30,
         "Varun B (1RV24CS422)  ·  Yashvanth K (1RV24CS425)  ·  Guided by Prof. Rajatha (Assistant Professor, Dept. of CSE, RVCE)",
         size=10.8, color=EMERALD_100)
if LOGO_PATH.exists():
    add_rect(s7, 11.76, 5.96, 0.76, 0.76, fill=WHITE, border=None, radius=0.14)
    add_image_fit(s7, LOGO_PATH, 11.82, 6.02, 0.64, 0.64)

add_notes(s7, "Close with the 4 takeaways: BOTH_CS cuts P50 & P95 ~35%, single hints fail or spike, controls/Embedding-Bag confirm it, and we clearly document when NOT to use .cs (4 MiB FG / 1 MiB reuse). Mention future work briefly and invite questions!")

prs.save(str(OUT_PPTX))
print(f"[OK] Saved {OUT_PPTX} ({OUT_PPTX.stat().st_size:,} bytes, {len(prs.slides)} slides)")
