#!/usr/bin/env python3
"""Render full 1920x1080 30fps narrated MP4 presentation + SRT subtitles + CHAPTERS.md.

Uses Pillow + ffmpeg rawvideo pipe. Runs 100% offline with Python 3.13.
Every GPU metric, code line, hash, and replay round comes directly from verified project files.
"""

import argparse
import json
import math
import subprocess
import time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
DATA_DIR = REPO / 'frontend' / 'public' / 'data'
CHARTS_DIR = HERE / 'charts'
AUDIO_DIR = HERE / 'audio'
SEG_DIR = HERE / 'segments'
OUT_MP4 = HERE / 'CacheQoS_Complete_Presentation.mp4'
OUT_SRT = HERE / 'CacheQoS_Complete_Presentation.srt'
OUT_CHAPTERS = HERE / 'CHAPTERS.md'
COLAB_PLOT = Path(r'C:\Users\varun\.gemini\antigravity\brain\288a920b-f244-4c40-b1ae-dbf2b75578cf\.user_uploaded\media_1797661150399_f11162a6.png')

W, H = 1920, 1080
FPS = 30

# Dark telemetry palette
C_BG = (2, 6, 23)         # slate-950
C_GRID = (15, 23, 42)     # subtle grid
C_PANEL = (15, 23, 42)    # slate-900
C_PANEL2 = (11, 18, 32)   # deeper card
C_BORDER = (51, 65, 85)   # slate-700
C_BORDER_SOFT = (30, 41, 59)  # slate-800
C_TEXT = (241, 245, 249)  # slate-100
C_BODY = (203, 213, 225)  # slate-300
C_MUTED = (148, 163, 184) # slate-400
C_DIM = (100, 116, 139)   # slate-500
C_CYAN = (34, 211, 238)
C_EMERALD = (52, 211, 153)
C_AMBER = (245, 158, 11)
C_VIOLET = (167, 139, 250)
C_ROSE = (251, 113, 133)

FONT_DIR = Path(r'C:\Windows\Fonts')


def load_font(name: str, size: int):
    return ImageFont.truetype(str(FONT_DIR / name), size)


F_KICKER = load_font('segoeuib.ttf', 20)
F_TITLE = load_font('segoeuib.ttf', 48)
F_HERO = load_font('segoeuib.ttf', 68)
F_SUB = load_font('segoeui.ttf', 25)
F_H2 = load_font('segoeuib.ttf', 27)
F_H3 = load_font('segoeuib.ttf', 22)
F_BODY = load_font('segoeui.ttf', 22)
F_BODY_SM = load_font('segoeui.ttf', 19)
F_CAPTION = load_font('segoeui.ttf', 22)
F_BADGE = load_font('consolab.ttf', 18)
F_MONO = load_font('consola.ttf', 18)
F_MONO_B = load_font('consolab.ttf', 18)
F_MONO_SM = load_font('consola.ttf', 15)
F_MONO_LG = load_font('consolab.ttf', 24)
F_BIG_NUM = load_font('consolab.ttf', 44)


def make_base_bg() -> Image.Image:
    img = Image.new('RGB', (W, H), C_BG)
    d = ImageDraw.Draw(img)
    # Subtle grid
    for x in range(0, W, 64):
        d.line([(x, 0), (x, H)], fill=(12, 20, 38), width=1)
    for y in range(0, H, 64):
        d.line([(0, y), (W, y)], fill=(12, 20, 38), width=1)
    # Top accent glow line
    for i in range(6):
        c = (6 + i * 2, 182 - i * 24, 212 - i * 26)
        d.rectangle([0, i, W, i + 1], fill=c if i == 0 else (10, 42 - i * 5, 58 - i * 7))
    return img


BASE_BG = make_base_bg()


def rrect(d: ImageDraw.ImageDraw, box, fill=C_PANEL, outline=C_BORDER_SOFT, width=2, radius=16):
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int):
    words = text.split()
    lines = []
    cur = ''
    for w in words:
        cand = w if not cur else f'{cur} {w}'
        bb = draw.textbbox((0, 0), cand, font=font)
        if bb[2] - bb[0] <= max_width:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_wrapped(d, xy, text, font, fill, max_width, line_gap=8):
    x, y = xy
    for para in text.split('\n'):
        if not para.strip():
            y += 10
            continue
        lines = wrap_text(d, para, font, max_width)
        for ln in lines:
            d.text((x, y), ln, font=font, fill=fill)
            bb = d.textbbox((0, 0), 'Ag', font=font)
            y += (bb[3] - bb[1]) + line_gap
    return y


def draw_header_and_chrome(img: Image.Image, scene: dict, scene_idx: int, total_scenes: int, local_frac: float):
    d = ImageDraw.Draw(img)
    # Top-left kicker badge
    kicker = scene['kicker']
    kb = d.textbbox((0, 0), kicker, font=F_KICKER)
    kw = kb[2] - kb[0] + 28
    rrect(d, (72, 34, 72 + kw, 70), fill=(8, 47, 73), outline=C_CYAN, width=1, radius=18)
    d.text((86, 39), kicker, font=F_KICKER, fill=C_CYAN)

    # Top-right slide counter
    cnt = f'{scene_idx + 1:02d} / {total_scenes:02d}  ·  {scene["chapter"]}'
    cb = d.textbbox((0, 0), cnt, font=F_BADGE)
    d.text((W - 72 - (cb[2] - cb[0]), 42), cnt, font=F_BADGE, fill=C_MUTED)

    if scene['id'] != '01_intro':
        d.text((72, 82), scene['title'], font=F_TITLE, fill=C_TEXT)
        d.text((72, 142), scene['subtitle'], font=F_SUB, fill=C_MUTED)
        d.line([(72, 182), (W - 72, 182)], fill=C_BORDER_SOFT, width=2)

    # Bottom progress strip
    global_prog = (scene_idx + local_frac) / total_scenes
    d.rectangle([0, H - 8, W, H], fill=(15, 23, 42))
    d.rectangle([0, H - 8, int(W * global_prog), H], fill=C_CYAN)
    # Subtle footer hint
    d.text((72, H - 36), 'CacheQoS  ·  NVIDIA Tesla T4 (sm_75)  ·  PTX .cs = Evict-First Hint (Not Hard Isolation)',
           font=F_MONO_SM, fill=C_DIM)


def split_caption_chunks(display_text: str, total_dur: float, max_chars: int = 112):
    """Split display narration cleanly into timed caption chunks proportional to character count."""
    import re
    raw_sents = [s.strip() for s in re.split(r'(?<=[.!?])\s+', display_text.strip()) if s.strip()]
    chunks = []
    for sent in raw_sents:
        if len(sent) <= max_chars:
            chunks.append(sent)
        else:
            words = sent.split()
            buf = ''
            for w in words:
                cand = w if not buf else f'{buf} {w}'
                if len(cand) <= max_chars:
                    buf = cand
                else:
                    chunks.append(buf)
                    buf = w
            if buf:
                chunks.append(buf)

    total_len = max(1, sum(len(c) for c in chunks))
    t = 0.0
    out = []
    for c in chunks:
        dt = total_dur * (len(c) / total_len)
        out.append((t, t + dt, c))
        t += dt
    return out


def draw_caption_bar(img: Image.Image, text: str):
    if not text:
        return
    d = ImageDraw.Draw(img)
    lines = wrap_text(d, text, F_CAPTION, W - 260)
    lines = lines[:2]
    box_h = 36 + len(lines) * 30
    y0 = H - 48 - box_h
    rrect(d, (96, y0, W - 96, y0 + box_h), fill=(7, 13, 28), outline=(51, 65, 85), width=1, radius=12)
    cy = y0 + 16
    for ln in lines:
        bb = d.textbbox((0, 0), ln, font=F_CAPTION)
        lw = bb[2] - bb[0]
        d.text(((W - lw) // 2, cy), ln, font=F_CAPTION, fill=(241, 245, 249))
        cy += 30


def paste_fit(img: Image.Image, chart_path: Path, box):
    """Paste image centered and scaled inside box (x0, y0, x1, y1) preserving aspect ratio."""
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    ch = Image.open(chart_path).convert('RGB')
    scale = min(bw / ch.width, bh / ch.height)
    nw, nh = int(ch.width * scale), int(ch.height * scale)
    ch_r = ch.resize((nw, nh), Image.Resampling.LANCZOS)
    px = x0 + (bw - nw) // 2
    py = y0 + (bh - nh) // 2
    d = ImageDraw.Draw(img)
    rrect(d, (px - 10, py - 10, px + nw + 10, py + nh + 10), fill=(11, 18, 32), outline=C_BORDER, width=2, radius=14)
    img.paste(ch_r, (px, py))


def draw_sm_grid(d: ImageDraw.ImageDraw, x0: int, y0: int, cell_w: int, cell_h: int, gap: int, fg_count: int, bg_count: int):
    for sm in range(40):
        col = sm % 8
        row = sm // 8
        cx = x0 + col * (cell_w + gap)
        cy = y0 + row * (cell_h + gap)
        if sm < fg_count:
            fill, out, tc, role = (14, 70, 92), C_CYAN, C_CYAN, 'FG'
        elif sm < fg_count + bg_count:
            fill, out, tc, role = (78, 48, 12), C_AMBER, C_AMBER, 'BG'
        else:
            fill, out, tc, role = (15, 23, 42), (51, 65, 85), C_DIM, '—'
        rrect(d, (cx, cy, cx + cell_w, cy + cell_h), fill=fill, outline=out, width=2, radius=8)
        lbl = f'{sm:02d}'
        d.text((cx + 8, cy + 5), lbl, font=F_MONO_B, fill=tc)
        d.text((cx + 8, cy + cell_h - 22), role, font=F_MONO_SM, fill=tc)


def calc_percentile(values, p):
    if not values:
        return None
    s = sorted(values)
    idx = (p / 100.0) * (len(s) - 1)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    return s[lo] * (1 - (idx - lo)) + s[hi] * (idx - lo)


# ==================== SCENE RENDERERS ====================

def render_01_intro(img: Image.Image, _ctx, _t, _dur):
    d = ImageDraw.Draw(img)
    rrect(d, (72, 120, W - 72, 520), fill=C_PANEL2, outline=C_BORDER, width=2, radius=24)
    d.text((130, 175), 'CacheQoS', font=load_font('segoeuib.ttf', 84), fill=C_CYAN)
    d.text((130, 278), 'Taming Concurrent GPU L2 Cache Interference', font=load_font('segoeuib.ttf', 46), fill=C_TEXT)
    d.text((130, 344), 'Complete beginner-friendly walkthrough: from "what is .cs?" to live Colab & CacheQoS Studio',
           font=F_SUB, fill=C_BODY)
    pills = [
        ('NVIDIA Tesla T4 (sm_75)', C_CYAN),
        ('40 SMs · 4 MiB Unified L2', C_AMBER),
        ('22 Runs · 51,300 Rows', C_EMERALD),
        ('102 / 102 SHA-256 Verified', C_VIOLET),
    ]
    px = 130
    for txt, col in pills:
        bb = d.textbbox((0, 0), txt, font=F_BADGE)
        pw = bb[2] - bb[0] + 34
        rrect(d, (px, 420, px + pw, 466), fill=(15, 23, 42), outline=col, width=2, radius=22)
        d.text((px + 17, 432), txt, font=F_BADGE, fill=col)
        px += pw + 18

    # Roadmap cards
    roadmap = [
        ('01', 'The Problem', 'Why two separate CUDA streams still fight over one 4 MiB L2 cache', C_AMBER),
        ('02', 'What Is .cs?', 'PTX cache hints, inline CUDA templates, and SASS .EF proof', C_CYAN),
        ('03', 'Real Data', '51,300 rows, live 150-round replay, ablations & honest limits', C_EMERALD),
        ('04', 'Try It Yourself', 'Zero-upload Google Colab notebook + offline CacheQoS Studio app', C_VIOLET),
    ]
    cw = (W - 144 - 66) // 4
    for i, (num, title, desc, col) in enumerate(roadmap):
        x0 = 72 + i * (cw + 22)
        rrect(d, (x0, 560, x0 + cw, 825), fill=C_PANEL, outline=col, width=2, radius=18)
        d.text((x0 + 28, 592), num, font=F_BIG_NUM, fill=col)
        d.text((x0 + 28, 660), title, font=F_H2, fill=C_TEXT)
        draw_wrapped(d, (x0 + 28, 706), desc, F_BODY_SM, C_BODY, cw - 56, line_gap=7)


def render_02_problem(img: Image.Image, ctx, t, _dur):
    d = ImageDraw.Draw(img)
    # Left card: Animated 40-SM grid filling up
    rrect(d, (72, 210, 900, 865), fill=C_PANEL, outline=C_BORDER, width=2, radius=18)
    d.text((108, 240), 'Two Nonblocking CUDA Streams = Separate Chefs', font=F_H2, fill=C_TEXT)
    d.text((108, 280), '16 Foreground SMs (urgent)  +  24 Background SMs (bulk)  =  0 Shared SMs', font=F_BODY_SM, fill=C_MUTED)

    fg_lit = min(16, int(t * 9))
    bg_lit = min(24, max(0, int((t - 1.5) * 9)))
    draw_sm_grid(d, 108, 336, 84, 62, 10, fg_lit, bg_lit)

    rrect(d, (108, 718, 864, 828), fill=(11, 22, 34), outline=C_EMERALD, width=2, radius=12)
    d.text((132, 740), 'Compute is 100% separate — ZERO shared SMs!', font=F_H3, fill=C_EMERALD)
    d.text((132, 778), 'Yet both streams run at the same time (100% temporal overlap).', font=F_BODY_SM, fill=C_BODY)

    # Right card: L2 "kitchen countertop" contention
    rrect(d, (936, 210, W - 72, 865), fill=C_PANEL, outline=C_AMBER, width=2, radius=18)
    d.text((972, 240), 'The Bottleneck: One Tiny 4 MiB Shared L2 Cache', font=F_H2, fill=C_AMBER)
    d.text((972, 280), 'Kitchen analogy: a shared 4 MiB countertop between both teams', font=F_BODY_SM, fill=C_MUTED)

    # L2 box
    rrect(d, (972, 340, W - 108, 520), fill=(15, 10, 20), outline=C_ROSE, width=2, radius=14)
    d.text((996, 356), 'UNIFIED L2 CACHE — 4 MiB (4,096 KiB)', font=F_BADGE, fill=C_ROSE)
    # Animated BG flooding L2
    flood = 0.25 + 0.65 * (0.5 + 0.5 * math.sin(t * 2.2))
    bar_x0, bar_x1 = 996, W - 132
    bw = bar_x1 - bar_x0
    bg_w = int(bw * flood)
    d.rectangle([bar_x0, 405, bar_x0 + bw, 465], fill=(14, 70, 92), outline=C_CYAN, width=2)
    d.rectangle([bar_x0 + (bw - bg_w), 405, bar_x0 + bw, 465], fill=(120, 53, 15), outline=C_AMBER, width=2)
    d.text((bar_x0 + 14, 422), 'FG 2 MiB (evicted!)', font=F_MONO_B, fill=C_CYAN)
    d.text((bar_x0 + bw - 260, 422), 'BG 64 MiB stream flooding', font=F_MONO_B, fill=C_AMBER)
    d.text((bar_x0, 480), 'Slow fallback: off-chip GDDR6 DRAM (far higher latency than L2)', font=F_MONO_SM, fill=C_MUTED)

    # Latency impact cards from real stage4_main_seed42
    s42 = ctx['s42']
    solo = s42['fg_solo']['fg_span_p50_ms']
    dflt = s42['policies']['DEFAULT']['fg_span_p50_ms']
    slow = dflt / solo
    rrect(d, (972, 558, 1365, 828), fill=C_PANEL2, outline=C_CYAN, width=2, radius=14)
    d.text((1000, 588), 'FG SOLO (Alone)', font=F_H3, fill=C_CYAN)
    d.text((1000, 646), f'{solo:.2f} ms', font=F_BIG_NUM, fill=C_TEXT)
    d.text((1000, 720), '2 MiB stays warm\nin the 4 MiB L2 cache', font=F_BODY_SM, fill=C_MUTED)

    rrect(d, (1395, 558, W - 108, 828), fill=(48, 16, 26), outline=C_ROSE, width=2, radius=14)
    d.text((1423, 588), 'FG + BG DEFAULT', font=F_H3, fill=C_ROSE)
    d.text((1423, 646), f'{dflt:.2f} ms', font=F_BIG_NUM, fill=C_ROSE)
    d.text((1423, 720), f'{slow:.2f}× slower!\nBG keeps evicting FG', font=F_BODY_SM, fill=(254, 205, 211))


def render_03_t4_hardware(img: Image.Image, _ctx, _t, _dur):
    d = ImageDraw.Draw(img)
    # Left: Hardware spec table
    rrect(d, (72, 220, 960, 845), fill=C_PANEL, outline=C_CYAN, width=2, radius=18)
    d.text((112, 256), 'NVIDIA Tesla T4 Specs (Google Colab GPU)', font=F_H2, fill=C_CYAN)
    specs = [
        ('Architecture', 'Turing  (compute capability sm_75)'),
        ('Streaming Multiprocessors', '40 SMs  (16 FG + 24 BG in our runs)'),
        ('Unified L2 Cache', '4,096 KiB  (4 MiB shared by all SMs)'),
        ('VRAM', '15,360 MiB GDDR6'),
        ('MIG / Hardware Partitioning', 'NOT SUPPORTED on Tesla T4'),
        ('persistingL2CacheMaxSize', '0 bytes  (no L2 cache pinning)'),
        ('Software Stack Tested', 'Driver 580.82.07 · CUDA 13.0 (nvcc 13.0.88)'),
    ]
    sy = 330
    for k, v in specs:
        col = C_ROSE if 'NOT' in v or v.startswith('0 bytes') else C_TEXT
        rrect(d, (108, sy, 924, sy + 58), fill=C_PANEL2, outline=C_BORDER_SOFT, width=1, radius=10)
        d.text((130, sy + 15), k, font=F_BODY_SM, fill=C_MUTED)
        vb = d.textbbox((0, 0), v, font=F_MONO_B)
        d.text((902 - (vb[2] - vb[0]), sy + 18), v, font=F_MONO_B, fill=col)
        sy += 70

    # Right: Ampere/Hopper vs Turing
    rrect(d, (996, 220, W - 72, 515), fill=C_PANEL, outline=C_BORDER, width=2, radius=18)
    d.text((1036, 256), 'Newer GPUs (Ampere A100 / Hopper H100)', font=F_H2, fill=C_MUTED)
    draw_wrapped(d, (1036, 310),
                 '• Hardware Multi-Instance GPU (MIG) physically slices GPU + L2\n'
                 '• cudaAccessPolicyWindow lets apps pin hot data in L2\n'
                 '• Hardware QoS partitioning exists directly in silicon',
                 F_BODY, C_BODY, 760, line_gap=16)

    rrect(d, (996, 548, W - 72, 845), fill=(8, 40, 35), outline=C_EMERALD, width=2, radius=18)
    d.text((1036, 584), 'Our Question on Commodity Tesla T4', font=F_H2, fill=C_EMERALD)
    draw_wrapped(d, (1036, 640),
                 'Can a pure software cache-streaming hint (.cs) inside the Background kernel — '
                 'with zero hardware changes and zero kernel launch modifications — protect '
                 'Foreground L2 residency on real Turing silicon?',
                 F_BODY, C_TEXT, 760, line_gap=12)


def render_04_what_is_cs(img: Image.Image, _ctx, _t, _dur):
    d = ImageDraw.Draw(img)
    # Top flow: CUDA C++ -> PTX -> SASS
    steps = [
        ('1. CUDA C++', 'Your kernel source\n(.cu file)', C_CYAN),
        ('2. PTX Virtual ASM', 'Portable instructions\n+ cache operators (.cs)', C_AMBER),
        ('3. Turing SASS', 'Real sm_75 machine code\n(LDG.E.EF.SYS / STG.E.EF.SYS)', C_EMERALD),
    ]
    bw = 540
    for i, (t1, t2, col) in enumerate(steps):
        x0 = 72 + i * (bw + 78)
        rrect(d, (x0, 220, x0 + bw, 350), fill=C_PANEL, outline=col, width=2, radius=16)
        d.text((x0 + 28, 240), t1, font=F_H2, fill=col)
        draw_wrapped(d, (x0 + 28, 282), t2, F_BODY_SM, C_BODY, bw - 56, line_gap=4)
        if i < 2:
            ax = x0 + bw + 18
            d.text((ax, 260), '→', font=load_font('segoeuib.ttf', 44), fill=C_MUTED)

    # 4 Cache Operator Cards
    ops = [
        ('.ca', 'Cache at All Levels', 'Default global load hint. Keeps data in L1 + L2 with normal eviction priority.', 'BG Default Load', C_AMBER),
        ('.wb', 'Write-Back', 'Default global store hint. Writes dirty line into L2 with normal priority.', 'BG Default Store', C_VIOLET),
        ('.cg', 'Cache at Global (L2)', 'Bypasses SM-private L1 and caches in shared L2 — isolates L2 effects.', 'Foreground Load', C_CYAN),
        ('.cs', 'Cache Streaming', 'Marks data as likely single-use: "Feel free to evict this line FIRST."', 'BG Streaming Hint', C_EMERALD),
    ]
    cw = (W - 144 - 66) // 4
    for i, (op, name, desc, role, col) in enumerate(ops):
        x0 = 72 + i * (cw + 22)
        bg = (8, 42, 34) if op == '.cs' else C_PANEL
        rrect(d, (x0, 396, x0 + cw, 715), fill=bg, outline=col, width=3 if op == '.cs' else 2, radius=18)
        d.text((x0 + 28, 422), op, font=load_font('consolab.ttf', 54), fill=col)
        d.text((x0 + 28, 496), name, font=F_H3, fill=C_TEXT)
        draw_wrapped(d, (x0 + 28, 536), desc, F_BODY_SM, C_BODY, cw - 56, line_gap=7)
        rrect(d, (x0 + 28, 652, x0 + cw - 28, 692), fill=C_PANEL2, outline=col, width=1, radius=10)
        d.text((x0 + 44, 661), role, font=F_MONO_SM, fill=col)

    # Warning strip
    rrect(d, (72, 750, W - 72, 868), fill=(52, 22, 18), outline=C_ROSE, width=2, radius=14)
    d.text((104, 770), 'IMPORTANT: .cs IS A HINT — NOT HARD ISOLATION!', font=F_H3, fill=C_ROSE)
    d.text((104, 808), 'PTX .cs does NOT guarantee L2 bypass, does NOT create fixed cache partitions, and does NOT guarantee bounded latency on every GPU or workload.',
           font=F_BODY, fill=(254, 226, 226))


def render_05_implementation(img: Image.Image, _ctx, _t, _dur):
    d = ImageDraw.Draw(img)
    # Left: Verbatim CUDA inline PTX code from colab/src/stage4_experiments.cu
    rrect(d, (72, 212, 1085, 865), fill=(7, 12, 24), outline=C_CYAN, width=2, radius=16)
    d.text((104, 236), 'colab/src/stage4_experiments.cu  (verbatim inline PTX)', font=F_MONO_B, fill=C_CYAN)
    d.line([(72, 276), (1085, 276)], fill=C_BORDER_SOFT, width=1)
    code_lines = [
        ('// Foreground load: bypass L1, cache in L2 (.cg)', C_DIM),
        ('__device__ uint32_t fg_load_cg_u32(const uint32_t* ptr) {', C_BODY),
        ('  uint32_t val;', C_BODY),
        ('  asm volatile("ld.global.cg.u32 %0, [%1];"', C_CYAN),
        ('               : "=r"(val) : "l"(ptr) : "memory");', C_BODY),
        ('  return val;', C_BODY),
        ('}', C_BODY),
        ('', C_BODY),
        ('// Background load: compile-time toggle .ca vs .cs', C_DIM),
        ('template <bool LoadCs>', C_AMBER),
        ('__device__ uint32_t bg_load_u32(const uint32_t* ptr) {', C_BODY),
        ('  uint32_t val;', C_BODY),
        ('  if constexpr (LoadCs)', C_EMERALD),
        ('    asm volatile("ld.global.cs.u32 %0, [%1];" : ...);', C_EMERALD),
        ('  else', C_MUTED),
        ('    asm volatile("ld.global.ca.u32 %0, [%1];" : ...);', C_AMBER),
        ('  return val;', C_BODY),
        ('}', C_BODY),
        ('', C_BODY),
        ('// Background store: compile-time toggle .wb vs .cs', C_DIM),
        ('template <bool StoreCs>', C_AMBER),
        ('__device__ void bg_store_u32(uint32_t* ptr, uint32_t v) {', C_BODY),
        ('  if constexpr (StoreCs)', C_EMERALD),
        ('    asm volatile("st.global.cs.u32 [%0], %1;" : ...);', C_EMERALD),
        ('  else', C_MUTED),
        ('    asm volatile("st.global.wb.u32 [%0], %1;" : ...);', C_AMBER),
        ('}', C_BODY),
    ]
    cy = 292
    for ln, col in code_lines:
        d.text((100, cy), ln, font=F_MONO_SM, fill=col)
        cy += 20

    # Right: 2x2 Policy Matrix + Copy-Add honesty note
    rrect(d, (1120, 212, W - 72, 650), fill=C_PANEL, outline=C_BORDER, width=2, radius=16)
    d.text((1154, 238), '2×2 Factorial Policy Matrix', font=F_H2, fill=C_TEXT)
    cards = [
        (1154, 300, 'DEFAULT', '.ca / .wb', 'Baseline interference', C_AMBER),
        (1506, 300, 'STORE_CS', '.ca / .cs', 'Store hint only', C_VIOLET),
        (1154, 470, 'LOAD_CS', '.cs / .wb', 'Load hint only', C_CYAN),
        (1506, 470, 'BOTH_CS', '.cs / .cs', 'Joint evict-first', C_EMERALD),
    ]
    for cx, cy2, name, mods, role, col in cards:
        bg = (8, 42, 34) if name == 'BOTH_CS' else C_PANEL2
        rrect(d, (cx, cy2, cx + 324, cy2 + 148), fill=bg, outline=col, width=2, radius=14)
        d.text((cx + 22, cy2 + 20), name, font=F_MONO_LG, fill=col)
        d.text((cx + 22, cy2 + 64), f'PTX: {mods}', font=F_MONO_B, fill=C_TEXT)
        d.text((cx + 22, cy2 + 102), role, font=F_BODY_SM, fill=C_MUTED)

    rrect(d, (1120, 680, W - 72, 865), fill=(46, 34, 12), outline=C_AMBER, width=2, radius=16)
    d.text((1154, 704), 'Code-Audit Accuracy Note', font=F_H3, fill=C_AMBER)
    draw_wrapped(d, (1154, 744),
                 'bg_stream_kernel reads d_bg_in[i] (64 MiB) and writes a SEPARATE d_bg_out[i] (64 MiB) — '
                 'a 128 MiB copy-plus-add stream across distinct cache lines, NOT an in-place RMW loop.',
                 F_BODY_SM, C_BODY, 668, line_gap=7)


def render_06_isa_proof(img: Image.Image, ctx, t, _dur):
    d = ImageDraw.Draw(img)
    isa = ctx['isa']
    # Pulse highlights on BOTH_CS .EF lines
    pulse_hi = (0.5 + 0.5 * math.sin(t * 3.0)) > 0.35

    rows = [
        ('DEFAULT', '.ca / .wb', 'LDG.E.STRONG.CTA / STG.E.STRONG.CTA', C_AMBER),
        ('LOAD_CS', '.cs / .wb', 'LDG.E.EF.SYS     / STG.E.STRONG.CTA', C_CYAN),
        ('STORE_CS', '.ca / .cs', 'LDG.E.STRONG.CTA / STG.E.EF.SYS', C_VIOLET),
        ('BOTH_CS', '.cs / .cs', 'LDG.E.EF.SYS     / STG.E.EF.SYS', C_EMERALD),
        ('FG (.cg)', 'ld.global.cg.u32', 'LDG.E.STRONG.GPU  (L1 bypass, L2 cached)', C_CYAN),
    ]
    ry = 212
    for name, ptx, sass, col in rows:
        rrect(d, (72, ry, W - 72, ry + 56), fill=C_PANEL, outline=col, width=2 if name == 'BOTH_CS' else 1, radius=10)
        d.text((100, ry + 16), f'{name:<10}', font=F_MONO_B, fill=col)
        d.text((285, ry + 16), f'PTX: {ptx:<18}', font=F_MONO, fill=C_TEXT)
        d.text((640, ry + 16), '→', font=F_MONO_B, fill=C_MUTED)
        d.text((700, ry + 16), f'SASS: {sass}', font=F_MONO_B, fill=col)
        ry += 66

    # Real snippets from isa_diff.json for BOTH_CS
    both = isa['policies']['BOTH_CS']
    rrect(d, (72, 558, 920, 868), fill=(7, 12, 24), outline=C_CYAN, width=2, radius=14)
    d.text((98, 578), 'Real stage4_experiments.ptx — BOTH_CS', font=F_MONO_B, fill=C_CYAN)
    py = 616
    for ln in both['ptx']['lines'][1:12]:
        bg = (14, 60, 48) if (ln['highlight'] and pulse_hi) else (10, 44, 36) if ln['highlight'] else None
        if bg:
            d.rectangle([86, py - 2, 906, py + 19], fill=bg)
        d.text((98, py), f"{ln['line_no']:>3} | {ln['text'].replace(chr(9), '  ')[:68]}",
               font=F_MONO_SM, fill=C_EMERALD if ln['highlight'] else C_MUTED)
        py += 21

    rrect(d, (952, 558, W - 72, 868), fill=(7, 12, 24), outline=C_EMERALD, width=2, radius=14)
    d.text((978, 578), 'Real stage4_experiments.sass — BOTH_CS (.EF = Evict-First)', font=F_MONO_B, fill=C_EMERALD)
    sy = 616
    # Show only instruction lines (skip pure control-word lines for readability)
    sass_instrs = [ln for ln in both['sass']['lines'] if not ln['text'].strip().startswith('/* 0x')]
    for ln in sass_instrs[:10]:
        bg = (14, 60, 48) if (ln['highlight'] and pulse_hi) else (10, 44, 36) if ln['highlight'] else None
        if bg:
            d.rectangle([966, sy - 2, W - 86, sy + 20], fill=bg)
        short = ln['text'].strip().split('/* 0x')[0].strip()[:68]
        d.text((978, sy), f"{ln['line_no']:>3} | {short}", font=F_MONO_SM, fill=C_EMERALD if ln['highlight'] else C_MUTED)
        sy += 23


def render_07_methodology(img: Image.Image, _ctx, _t, _dur):
    d = ImageDraw.Draw(img)
    stages = [
        ('1', '4 CUDA Binaries', 'stage4_experiments\nwrite_pressure\nembedding_bag\nembedding_headstart', C_CYAN),
        ('2', 'Exact CPU Check', 'Runs OUTSIDE timing\nAll 9 modes validated\nint32/256 for exact\nFP32 Emb-Bag sums', C_EMERALD),
        ('3', 'Shuffled Rounds', 'All 9 modes shuffled\nper round with PRNG\nseed to kill thermal\nor clock-order bias', C_AMBER),
        ('4', 'GPU Hardware Timer', '%globaltimer (1 ns)\n%smid per block\nNo noisy CPU host\nlaunch-queue timing', C_VIOLET),
        ('5', 'Frozen Archive', '22 confirmation runs\n51,300 valid rows\n0 rejected intervals\n102/102 SHA-256 OK', C_EMERALD),
        ('6', 'Statistical Audit', 'Paired same-round %\nLjung-Box ACF check\nMoving-block CI\n2×2 delta_int test', C_CYAN),
    ]
    cw = (W - 144 - 5 * 18) // 6
    for i, (num, title, desc, col) in enumerate(stages):
        x0 = 72 + i * (cw + 18)
        rrect(d, (x0, 224, x0 + cw, 535), fill=C_PANEL, outline=col, width=2, radius=16)
        rrect(d, (x0 + 22, 248, x0 + 68, 294), fill=(15, 23, 42), outline=col, width=2, radius=23)
        d.text((x0 + 37, 256), num, font=F_H2, fill=col)
        d.text((x0 + 22, 314), title, font=F_H3, fill=C_TEXT)
        draw_wrapped(d, (x0 + 22, 358), desc, F_BODY_SM, C_BODY, cw - 44, line_gap=8)

    # Bottom summary table of the 4 binaries / 22 confirmation runs
    rrect(d, (72, 575, W - 72, 868), fill=C_PANEL2, outline=C_BORDER, width=2, radius=18)
    d.text((108, 602), 'What Are the 22 Frozen Confirmation Runs? (51,300 Total Timed Rows · 0 Rejected)', font=F_H2, fill=C_TEXT)
    rows = [
        ('01  stage4_experiments.cu', 'Main Synth (3 seeds × 1,000r) + FG Sweep (4 sizes × 100r) + Reuse BG (1 MiB×512, 100r)', '8 runs · 31,500 rows', C_CYAN),
        ('02  research_write_pressure.cu', '0% / 25% / 100% warp-uniform bulk writes (BG 64 MiB × 32 passes, 2 seeds × 100r)', '6 runs · 5,400 rows', C_AMBER),
        ('03  research_embedding_bag.cu', 'FP32 DLRM Embedding-Bag (4,096×128 table, 2 data seeds × 2 meas seeds × 200r)', '4 runs · 7,200 rows', C_VIOLET),
        ('04  research_embedding_headstart.cu', '0 µs vs 1,000 µs delay kernel ahead of FG (2 seeds × 200r, actual head-start logged)', '4 runs · 7,200 rows', C_EMERALD),
    ]
    ry = 654
    for b, desc, cnt, col in rows:
        rrect(d, (108, ry, W - 108, ry + 42), fill=C_PANEL, outline=C_BORDER_SOFT, width=1, radius=8)
        d.text((128, ry + 10), b, font=F_MONO_B, fill=col)
        d.text((545, ry + 11), desc, font=F_BODY_SM, fill=C_BODY)
        cb = d.textbbox((0, 0), cnt, font=F_MONO_B)
        d.text((W - 128 - (cb[2] - cb[0]), ry + 10), cnt, font=F_MONO_B, fill=C_TEXT)
        ry += 50


def render_08_live_replay(img: Image.Image, ctx, t, dur):
    """Frame-accurate animated replay of ALL 150 real paired rounds from stage4_main_seed42!"""
    d = ImageDraw.Draw(img)
    ds = ctx['replay']['datasets']['stage4_main_seed42']
    rounds = ds['rounds']
    n_tot = len(rounds)
    frac = min(0.9999, max(0.0, t / max(0.1, dur)))
    cur_idx = int(frac * n_tot)
    cur = rounds[cur_idx]

    # Left: 40-SM grid + live metadata
    rrect(d, (72, 210, 740, 868), fill=C_PANEL, outline=C_BORDER, width=2, radius=18)
    d.text((100, 236), 'Tesla T4 · 40 SMs', font=F_H2, fill=C_TEXT)
    rrect(d, (505, 234, 710, 272), fill=(8, 48, 38), outline=C_EMERALD, width=1, radius=16)
    d.text((528, 243), '0 Shared SMs', font=F_MONO_B, fill=C_EMERALD)
    draw_sm_grid(d, 100, 294, 68, 56, 8, 16, 24)

    rrect(d, (100, 632, 710, 738), fill=C_PANEL2, outline=C_CYAN, width=2, radius=12)
    d.text((124, 650), f'REPLAYING ROUND  {cur["round"] + 1:3d} / {n_tot}', font=F_MONO_LG, fill=C_CYAN)
    d.text((124, 692), 'Block-lifetime overlap: 100.0%  ·  stage4_main_seed42', font=F_MONO_SM, fill=C_MUTED)

    rrect(d, (100, 758, 710, 842), fill=(48, 16, 26), outline=C_ROSE, width=1, radius=12)
    d.text((124, 772), 'Watch cyan LOAD_CS spike to red (> 3.8 ms)!', font=F_H3, fill=C_ROSE)
    d.text((124, 806), 'Emerald BOTH_CS stays locked near 2.66 ms.', font=F_BODY_SM, fill=C_BODY)

    # Right top: Live latency bars
    rrect(d, (772, 210, W - 72, 568), fill=C_PANEL, outline=C_BORDER, width=2, radius=18)
    d.text((804, 234), f'Live Round #{cur["round"]} Foreground Block-Span (ms) & Running P50 / P95', font=F_H3, fill=C_TEXT)

    modes = [
        ('FG_SOLO', (148, 163, 184)),
        ('DEFAULT', C_AMBER),
        ('LOAD_CS', C_CYAN),
        ('STORE_CS', C_VIOLET),
        ('BOTH_CS', C_EMERALD),
    ]
    slice_r = rounds[: cur_idx + 1]
    by = 286
    bar_x0, bar_w_max = 950, 620
    for mode, col in modes:
        vals = [r['modes'][mode]['fg_gpu_span_ms'] for r in slice_r]
        cur_v = vals[-1]
        p50 = calc_percentile(vals, 50)
        p95 = calc_percentile(vals, 95)
        is_spike = (mode == 'LOAD_CS' and cur_v >= 3.8)
        draw_col = C_ROSE if is_spike else col
        d.text((804, by + 6), mode, font=F_MONO_B, fill=draw_col)
        rrect(d, (bar_x0, by + 2, bar_x0 + bar_w_max, by + 34), fill=(7, 12, 24), outline=C_BORDER_SOFT, width=1, radius=6)
        bw = max(6, int((cur_v / 4.45) * bar_w_max))
        d.rounded_rectangle((bar_x0, by + 2, bar_x0 + bw, by + 34), radius=6, fill=draw_col)
        if is_spike:
            d.text((bar_x0 + 12, by + 8), 'TAIL SPIKE!', font=F_MONO_B, fill=(10, 10, 10))
        d.text((bar_x0 + bar_w_max + 18, by + 6), f'{cur_v:.3f} ms', font=F_MONO_B, fill=C_TEXT)
        d.text((bar_x0 + bar_w_max + 126, by + 8), f'P50 {p50:.2f}  P95 {p95:.2f}',
               font=F_MONO_SM, fill=C_ROSE if (mode == 'LOAD_CS' and p95 >= 3.9) else C_MUTED)
        by += 54

    # Right bottom: Rolling line chart drawn directly with PIL
    rrect(d, (772, 594, W - 72, 868), fill=C_PANEL, outline=C_BORDER, width=2, radius=18)
    d.text((804, 614), 'Rolling Paired-Round Trace (ms) — Last 75 Rounds', font=F_H3, fill=C_TEXT)
    px0, py0, px1, py1 = 838, 658, W - 108, 836
    d.rectangle([px0, py0, px1, py1], fill=(7, 12, 24), outline=C_BORDER_SOFT, width=1)
    for yv in (2.0, 3.0, 4.0):
        yy = int(py1 - ((yv - 1.4) / (4.5 - 1.4)) * (py1 - py0))
        d.line([(px0, yy), (px1, yy)], fill=(26, 36, 56), width=1)
        d.text((786, yy - 9), f'{yv:.0f} ms', font=F_MONO_SM, fill=C_DIM)

    tail = slice_r[-75:] if len(slice_r) > 75 else slice_r
    if len(tail) >= 2:
        for mode, col, lw in [('DEFAULT', C_AMBER, 3), ('LOAD_CS', C_CYAN, 2), ('BOTH_CS', C_EMERALD, 3), ('FG_SOLO', C_MUTED, 2)]:
            pts = []
            for j, rr in enumerate(tail):
                xx = int(px0 + (j / max(1, 74)) * (px1 - px0))
                vv = rr['modes'][mode]['fg_gpu_span_ms']
                yy = int(py1 - ((vv - 1.4) / (4.5 - 1.4)) * (py1 - py0))
                pts.append((xx, max(py0 + 2, min(py1 - 2, yy))))
            d.line(pts, fill=col, width=lw)

    # Legend
    lx = 1360
    for lbl, col in [('DEFAULT', C_AMBER), ('LOAD_CS', C_CYAN), ('BOTH_CS', C_EMERALD), ('SOLO', C_MUTED)]:
        d.rectangle([lx, 622, lx + 16, 634], fill=col)
        d.text((lx + 22, 618), lbl, font=F_MONO_SM, fill=col)
        lx += 116


def render_09_main_results(img: Image.Image, _ctx, _t, _dur):
    paste_fit(img, CHARTS_DIR / '09_main_results.png', (72, 206, W - 72, 718))
    d = ImageDraw.Draw(img)
    cards = [
        ('STORE_CS Alone', '−0.03% to +0.01%', 'Virtually identical to DEFAULT', C_VIOLET),
        ('LOAD_CS Alone', '−16.3% to −19.4% P50', 'BUT P95 tail stays at 4.15–4.21 ms!', C_CYAN),
        ('BOTH_CS Together', '−35.0% to −35.7%', 'BOTH P50 & P95 drop to 2.66–2.77 ms!', C_EMERALD),
        ('Interaction Δ_int', '−713 to −795 µs', 'Super-additive! BG hits 103–105 GB/s', C_AMBER),
    ]
    cw = (W - 144 - 54) // 4
    for i, (k, v, sub, col) in enumerate(cards):
        x0 = 72 + i * (cw + 18)
        rrect(d, (x0, 742, x0 + cw, 870), fill=C_PANEL, outline=col, width=2, radius=14)
        d.text((x0 + 22, 756), k, font=F_BADGE, fill=C_MUTED)
        d.text((x0 + 22, 786), v, font=F_H2, fill=col)
        d.text((x0 + 22, 828), sub, font=F_BODY_SM, fill=C_BODY)


def render_10_write_pressure(img: Image.Image, _ctx, _t, _dur):
    paste_fit(img, CHARTS_DIR / '10_write_pressure.png', (72, 206, W - 72, 725))
    d = ImageDraw.Draw(img)
    cards = [
        ('0% Bulk Writes (Control)', 'Δ_int = +7.4 / +10.3 µs', 'LOAD_CS ≈ BOTH_CS — no phantom store effect!', C_SLATE := (148, 163, 184)),
        ('25% Bulk Writes', 'BOTH_CS +53.6% / +53.7%', 'Drops FG back to FG_SOLO (~1.685 ms)', C_EMERALD),
        ('100% Bulk Writes', 'BOTH_CS +34.9% / +35.0%', 'LOAD_CS swings wildly: +4.0% vs +12.1%', C_AMBER),
    ]
    cw = (W - 144 - 36) // 3
    for i, (k, v, sub, col) in enumerate(cards):
        x0 = 72 + i * (cw + 18)
        rrect(d, (x0, 746, x0 + cw, 870), fill=C_PANEL, outline=col, width=2, radius=14)
        d.text((x0 + 24, 760), k, font=F_BADGE, fill=C_MUTED)
        d.text((x0 + 24, 790), v, font=F_H2, fill=col)
        d.text((x0 + 24, 830), sub, font=F_BODY_SM, fill=C_BODY)


def render_11_embedding(img: Image.Image, _ctx, _t, _dur):
    paste_fit(img, CHARTS_DIR / '11_embedding_headstart.png', (72, 206, W - 72, 725))
    d = ImageDraw.Draw(img)
    cards = [
        ('Workload Footprint', '2 MiB Table + 256K idx + 512K out', '4,096×128 FP32 DLRM gather-sum (32 MiB reads/batch)', C_CYAN),
        ('Standard Launch (4 runs)', 'BOTH_CS: +5.4% to +6.4%', 'Δ_int = −2.40 to −2.95 µs across all 4 runs', C_VIOLET),
        ('1,000 µs BG Head-Start', 'BOTH_CS: +8.9% to +9.1%', 'LOAD_CS & STORE_CS collapse to ≈ 0% — pure synergy!', C_EMERALD),
    ]
    cw = (W - 144 - 36) // 3
    for i, (k, v, sub, col) in enumerate(cards):
        x0 = 72 + i * (cw + 18)
        rrect(d, (x0, 746, x0 + cw, 870), fill=C_PANEL, outline=col, width=2, radius=14)
        d.text((x0 + 24, 760), k, font=F_BADGE, fill=C_MUTED)
        d.text((x0 + 24, 790), v, font=F_H2, fill=col)
        d.text((x0 + 24, 830), sub, font=F_BODY_SM, fill=C_BODY)


def render_12_boundaries(img: Image.Image, _ctx, _t, _dur):
    paste_fit(img, CHARTS_DIR / '12_boundaries.png', (72, 206, W - 72, 728))
    d = ImageDraw.Draw(img)
    rrect(d, (72, 748, 942, 870), fill=(48, 16, 26), outline=C_ROSE, width=2, radius=14)
    d.text((100, 764), 'Rule 1 — Respect L2 Capacity', font=F_H3, fill=C_ROSE)
    d.text((100, 800), 'At 4 MiB FG (= T4 L2), FG self-evicts and .cs hurts (−1.2% / −1.3%). At 8 MiB, overlap drops to ~70%.',
           font=F_BODY_SM, fill=C_BODY)

    rrect(d, (978, 748, W - 72, 870), fill=(46, 34, 12), outline=C_AMBER, width=2, radius=14)
    d.text((1006, 764), 'Rule 2 — Don’t Hurt Reuse-Heavy BG', font=F_H3, fill=C_AMBER)
    d.text((1006, 800), '1 MiB × 512 passes: LOAD_CS cuts BG 300.5 → 240.6 GB/s (−19.9%). Always benchmark your kernel.',
           font=F_BODY_SM, fill=C_BODY)


def render_13_audit(img: Image.Image, _ctx, _t, _dur):
    paste_fit(img, CHARTS_DIR / '13_delta_int_all22.png', (72, 206, 1085, 868))
    paste_fit(img, CHARTS_DIR / '13_carryover_load_cs.png', (1112, 206, W - 72, 650))
    d = ImageDraw.Draw(img)
    rrect(d, (1112, 672, W - 72, 868), fill=(8, 42, 34), outline=C_EMERALD, width=2, radius=16)
    d.text((1142, 694), 'Why This Audit Catch Matters', font=F_H3, fill=C_EMERALD)
    draw_wrapped(d, (1142, 732),
                 '• prime_fg() primes only the 2 MiB FG buffer — no full L2 flush.\n'
                 '• After LOAD_CS: 100% spike to 4.13 ms (= DEFAULT).\n'
                 '• After BOTH_CS: only 4.5% spike (~3.24 ms).\n'
                 '• Clean steady-state: LOAD_CS ≈ 0%, BOTH_CS ≈ 38%!',
                 F_BODY_SM, C_BODY, 674, line_gap=7)


def render_14_colab(img: Image.Image, _ctx, _t, _dur):
    d = ImageDraw.Draw(img)
    # Left: 6-cell Colab guide
    rrect(d, (72, 208, 920, 868), fill=C_PANEL, outline=C_CYAN, width=2, radius=18)
    d.text((104, 234), 'colab/CacheQoS_Fresh_Run.ipynb — 6 Cells, Zero Uploads', font=F_H2, fill=C_CYAN)
    cells = [
        ('Cell 1', 'Setup & Drive Mount', 'SAVE_TO_DRIVE = True · checks nvidia-smi & nvcc', C_CYAN),
        ('Cell 2', 'Write Embedded Sources', '4 verbatim .cu files + SHA-256 assert on write', C_EMERALD),
        ('Cell 3', 'Compile & ISA Audit', 'nvcc -O2 -arch=sm_75 + asserts LDG/STG.E.EF.SYS', C_AMBER),
        ('Cell 4', 'Run Mode Toggle', 'FAST_DEMO (~68 s!) or FULL_CONFIRM (22 runs)', C_VIOLET),
        ('Cell 5', 'Analyze & Export JSON', 'analyze_and_export.py -> dashboard_data.json', C_CYAN),
        ('Cell 6', 'Inline Sanity Plots', 'P50 vs P95 + Write-Pressure 0/25/100% charts', C_EMERALD),
    ]
    cy = 288
    for tag, title, desc, col in cells:
        rrect(d, (104, cy, 888, cy + 78), fill=C_PANEL2, outline=col, width=1, radius=10)
        d.text((126, cy + 12), tag, font=F_MONO_B, fill=col)
        d.text((228, cy + 10), title, font=F_H3, fill=C_TEXT)
        d.text((228, cy + 42), desc, font=F_BODY_SM, fill=C_MUTED)
        cy += 92

    # Right: Real live Colab plot screenshot + verified run stats
    rrect(d, (952, 208, W - 72, 336), fill=(8, 42, 34), outline=C_EMERALD, width=2, radius=16)
    d.text((984, 228), 'Verified Live Colab T4 Run (20261219_061319)', font=F_H2, fill=C_EMERALD)
    d.text((984, 272), '6/6 jobs in 68.2s · 54/54 validation PASS · 1,575 valid rows · 0 rejected',
           font=F_MONO_B, fill=C_TEXT)
    d.text((984, 300), 'stage4_main_demo_s42: BOTH_CS 2.655 ms (+35.68% vs DEFAULT 4.133 ms)',
           font=F_MONO_SM, fill=C_EMERALD)

    if COLAB_PLOT.exists():
        paste_fit(img, COLAB_PLOT, (952, 358, W - 72, 868))
    else:
        paste_fit(img, CHARTS_DIR / '09_main_results.png', (952, 358, W - 72, 868))


def render_15_studio(img: Image.Image, _ctx, _t, _dur):
    d = ImageDraw.Draw(img)
    # Mock window frame for CacheQoS Studio
    rrect(d, (72, 210, W - 72, 712), fill=C_PANEL2, outline=C_CYAN, width=2, radius=18)
    # Header bar inside mock
    rrect(d, (96, 232, W - 96, 294), fill=(7, 13, 28), outline=C_BORDER, width=1, radius=12)
    d.text((124, 248), 'CacheQoS Studio — NVIDIA Tesla T4 (sm_75) L2 Interference Lab', font=F_H3, fill=C_TEXT)
    rrect(d, (1120, 244, 1520, 282), fill=(8, 47, 73), outline=C_CYAN, width=1, radius=16)
    d.text((1144, 253), 'Frozen T4 Archive (22 runs · 51,300 rows)', font=F_MONO_SM, fill=C_CYAN)
    rrect(d, (1540, 244, 1796, 282), fill=(8, 42, 34), outline=C_EMERALD, width=1, radius=16)
    d.text((1564, 253), 'Load Colab JSON  ↑', font=F_MONO_SM, fill=C_EMERALD)

    tabs = [
        ('1. GPU Live Replay', '40-SM T4 grid (16 FG / 24 BG / 0 shared)\nPlay/Pause/Scrub 150 real rounds\nRunning P50/P95 cards + trace chart', C_CYAN),
        ('2. 2×2 Factorial Lab', 'Main 3-seed P50/P95 & BG charts\nWrite-Pressure 0/25/100% control\nEmb-Bag, Boundaries & Δ_int bar chart', C_EMERALD),
        ('3. PTX → SASS Proof', 'Interactive 2×2 policy matrix\nReal stage4_experiments.ptx / .sass\nHighlights .EF evict-first ops', C_AMBER),
        ('4. Policy Advisor', '3 workload selectors:\nFG size · Write% · Reuse mode\nLive metrics from dashboard_data.json', C_VIOLET),
        ('5. SHA-256 Auditor', '102 / 102 verified KPI cards\nSearchable table of all 102 hashes\nScope & Limitations documentation', C_ROSE),
    ]
    cw = (W - 192 - 4 * 18) // 5
    for i, (tname, desc, col) in enumerate(tabs):
        x0 = 96 + i * (cw + 18)
        rrect(d, (x0, 326, x0 + cw, 678), fill=C_PANEL, outline=col, width=2, radius=14)
        d.text((x0 + 20, 356), tname, font=F_H3, fill=col)
        d.line([(x0 + 20, 400), (x0 + cw - 20, 400)], fill=C_BORDER_SOFT, width=1)
        draw_wrapped(d, (x0 + 20, 424), desc, F_BODY_SM, C_BODY, cw - 40, line_gap=11)
        rrect(d, (x0 + 20, 618, x0 + cw - 20, 656), fill=(7, 12, 24), outline=col, width=1, radius=8)
        d.text((x0 + 36, 628), '100% OFFLINE · REAL JSON', font=F_MONO_SM, fill=col)

    # Launch command banner
    rrect(d, (72, 742, W - 72, 868), fill=(7, 14, 28), outline=C_EMERALD, width=2, radius=16)
    d.text((108, 762), 'LAUNCH LOCALLY (NO GPU OR BACKEND REQUIRED):', font=F_BADGE, fill=C_EMERALD)
    d.text((108, 800), '>  npm run preview --prefix frontend -- --port 4173', font=load_font('consolab.ttf', 34), fill=C_TEXT)
    d.text((1320, 808), '→  http://localhost:4173', font=F_MONO_LG, fill=C_CYAN)


def render_16_cheatsheet(img: Image.Image, _ctx, _t, _dur):
    d = ImageDraw.Draw(img)
    bullets = [
        ('1', 'What it is', 'Empirical Tesla T4 study of PTX streaming cache hints (.cs) reducing L2 contention between concurrent CUDA streams.', C_CYAN),
        ('2', 'What .cs does', 'Lowers to Turing evict-first SASS (LDG.E.EF.SYS / STG.E.EF.SYS). Hint only — NEVER call it hard cache isolation!', C_AMBER),
        ('3', 'Main finding', 'BOTH_CS cuts P50 & P95 by 35.0%–35.7% (vs LOAD_CS tail stuck at ~4.15 ms) and holds +8.9%–9.1% at 1 ms head-start.', C_EMERALD),
        ('4', 'When to avoid', 'Skip .cs when FG ≥ 4 MiB (T4 L2 capacity, −1.2% to −1.3%) or BG reuses L2 heavily (LOAD_CS drops BG −19.9%).', C_ROSE),
        ('5', 'Scope & next', 'Single-device T4 (sm_75) only. Best follow-up: full L2 flush between trials + in-place RMW vs copy-add control.', C_VIOLET),
    ]
    by = 216
    for num, head, text, col in bullets:
        rrect(d, (72, by, 1340, by + 98), fill=C_PANEL, outline=col, width=2, radius=14)
        rrect(d, (96, by + 24, 146, by + 74), fill=C_PANEL2, outline=col, width=2, radius=25)
        d.text((112, by + 31), num, font=F_H2, fill=col)
        d.text((170, by + 32), f'{head}:', font=F_H3, fill=col)
        draw_wrapped(d, (358, by + 24), text, F_BODY, C_TEXT, 956, line_gap=5)
        by += 116

    # Right: Repo map
    rrect(d, (1374, 216, W - 72, 780), fill=C_PANEL2, outline=C_CYAN, width=2, radius=18)
    d.text((1406, 246), 'Project Folder Map', font=F_H2, fill=C_CYAN)
    tree = [
        ('OLD/', 'Frozen T4 zip (102/102 OK)', C_MUTED),
        ('  CacheQoS_Final_T4.zip', 'Read-only evidence archive', C_DIM),
        ('colab/', 'Zero-upload T4 workflow', C_EMERALD),
        ('  CacheQoS_Fresh_Run.ipynb', '6-cell self-contained NB', C_BODY),
        ('  analyze_and_export.py', 'CSV -> dashboard_data.json', C_BODY),
        ('  src/*.cu', '4 verbatim verified kernels', C_BODY),
        ('frontend/', 'CacheQoS Studio web app', C_CYAN),
        ('  public/data/*.json', '4 static JSONs (real data)', C_BODY),
        ('presentation/', 'This video package', C_AMBER),
        ('  *.mp4  ·  *.srt', 'Full HD video + subtitles', C_BODY),
        ('  CHAPTERS.md', 'Timestamps & summary', C_BODY),
    ]
    ty = 304
    for p, note, col in tree:
        d.text((1404, ty), p, font=F_MONO_B if p.endswith('/') else F_MONO_SM, fill=col)
        d.text((1404, ty + 20), f'   {note}', font=F_MONO_SM, fill=C_DIM)
        ty += 42


RENDERERS = {
    '01_intro': render_01_intro,
    '02_problem': render_02_problem,
    '03_t4_hardware': render_03_t4_hardware,
    '04_what_is_cs': render_04_what_is_cs,
    '05_implementation': render_05_implementation,
    '06_isa_proof': render_06_isa_proof,
    '07_methodology': render_07_methodology,
    '08_live_replay': render_08_live_replay,
    '09_main_results': render_09_main_results,
    '10_write_pressure': render_10_write_pressure,
    '11_embedding_bag': render_11_embedding,
    '12_boundaries': render_12_boundaries,
    '13_interaction_audit': render_13_audit,
    '14_colab_walkthrough': render_14_colab,
    '15_studio_demo': render_15_studio,
    '16_cheatsheet': render_16_cheatsheet,
}

# Only scenes with continuous frame animation re-render every frame; others render once + caption updates!
ANIMATED_SCENES = {'02_problem', '06_isa_proof', '08_live_replay'}


def srt_ts(sec: float) -> str:
    ms = int(round(sec * 1000))
    hh = ms // 3_600_000
    mm = (ms % 3_600_000) // 60_000
    ss = (ms % 60_000) // 1000
    rem = ms % 1000
    return f'{hh:02d}:{mm:02d}:{ss:02d},{rem:03d}'


def chap_ts(sec: float) -> str:
    s = int(sec)
    return f'{s // 60:02d}:{s % 60:02d}'


def render_scene_segment(scene: dict, idx: int, total: int, ctx: dict, global_offset: float, audio_dir: Path, seg_dir: Path):
    sid = scene['id']
    mp3 = audio_dir / f'{sid}.mp3'
    timing = json.loads((audio_dir / f'{sid}.timing.json').read_text(encoding='utf-8'))
    audio_dur = timing['duration_sec']
    seg_dur = audio_dur + 0.55  # gentle trailing pause between chapters
    n_frames = int(round(seg_dur * FPS))
    seg_mp4 = seg_dir / f'{sid}.mp4'

    captions = split_caption_chunks(scene['narration_display'], audio_dur)
    srt_entries = [(global_offset + s0, global_offset + s1, txt) for s0, s1, txt in captions]

    cmd = [
        'ffmpeg', '-y', '-hide_banner', '-loglevel', 'error',
        '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
        '-i', '-',
        '-i', str(mp3),
        '-filter_complex', f'[1:a]apad=pad_dur=0.6[aout]',
        '-map', '0:v', '-map', '[aout]',
        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p',
        '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2',
        '-t', f'{seg_dur:.3f}',
        str(seg_mp4),
    ]

    renderer = RENDERERS[sid]
    is_anim = sid in ANIMATED_SCENES

    t0_wall = time.time()
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    static_base = None
    last_cap_text = None
    last_bytes = None
    if not is_anim:
        static_base = BASE_BG.copy()
        renderer(static_base, ctx, 0.0, seg_dur)

    for f_idx in range(n_frames):
        t = f_idx / FPS
        cap = ''
        for s0, s1, txt in captions:
            if s0 <= t <= s1:
                cap = txt
                break

        if is_anim:
            frame = BASE_BG.copy()
            renderer(frame, ctx, t, seg_dur)
            draw_header_and_chrome(frame, scene, idx, total, t / max(0.001, seg_dur))
            draw_caption_bar(frame, cap)
            proc.stdin.write(frame.tobytes())
        else:
            # Reuse cached frame when caption chunk hasn't changed (progress bar updates every 15 frames)
            if cap != last_cap_text or (f_idx % 15 == 0) or last_bytes is None:
                frame = static_base.copy()
                draw_header_and_chrome(frame, scene, idx, total, t / max(0.001, seg_dur))
                draw_caption_bar(frame, cap)
                last_bytes = frame.tobytes()
                last_cap_text = cap
            proc.stdin.write(last_bytes)

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f'ffmpeg failed for {sid} (rc={rc})')

    print(f'[SCENE OK] {idx + 1:02d}/{total} {sid:<22} dur={seg_dur:5.2f}s  ({n_frames:>4}f, render={time.time() - t0_wall:4.1f}s)')
    return seg_mp4, seg_dur, srt_entries


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--scenes', default=str(HERE / 'scenes_data.json'))
    parser.add_argument('--audio-dir', default=str(AUDIO_DIR))
    parser.add_argument('--seg-dir', default=str(SEG_DIR))
    parser.add_argument('--out-mp4', default=str(OUT_MP4))
    parser.add_argument('--out-srt', default=str(OUT_SRT))
    parser.add_argument('--out-chapters', default=str(OUT_CHAPTERS))
    parser.add_argument('--title-tag', default='CacheQoS Complete Presentation')
    args = parser.parse_args()

    scenes_path = Path(args.scenes)
    audio_dir = Path(args.audio_dir)
    seg_dir = Path(args.seg_dir)
    out_mp4 = Path(args.out_mp4)
    out_srt = Path(args.out_srt)
    out_chapters = Path(args.out_chapters)

    t_start = time.time()
    seg_dir.mkdir(parents=True, exist_ok=True)
    cfg = json.loads(scenes_path.read_text(encoding='utf-8'))
    dash = json.loads((DATA_DIR / 'dashboard_data.json').read_text(encoding='utf-8'))
    replay = json.loads((DATA_DIR / 'rounds_replay.json').read_text(encoding='utf-8'))
    isa = json.loads((DATA_DIR / 'isa_diff.json').read_text(encoding='utf-8'))
    s42 = next(r for r in dash['runs'] if r['run_id'] == 'stage4_main_seed42')
    ctx = {'dash': dash, 'replay': replay, 'isa': isa, 's42': s42}

    scenes = cfg['scenes']
    seg_paths = []
    all_srt = []
    chapters = []
    cursor = 0.0

    for idx, sc in enumerate(scenes):
        chapters.append((cursor, sc['chapter'], sc['title']))
        seg_mp4, dur, srt_entries = render_scene_segment(sc, idx, len(scenes), ctx, cursor, audio_dir, seg_dir)
        seg_paths.append(seg_mp4)
        all_srt.extend(srt_entries)
        cursor += dur

    # Write concat list and mux final MP4 with faststart
    concat_file = seg_dir / 'concat.txt'
    concat_file.write_text('\n'.join(f"file '{p.as_posix()}'" for p in seg_paths) + '\n', encoding='utf-8')
    subprocess.run(
        [
            'ffmpeg', '-y', '-hide_banner', '-loglevel', 'error',
            '-f', 'concat', '-safe', '0', '-i', str(concat_file),
            '-c', 'copy', '-movflags', '+faststart',
            str(out_mp4),
        ],
        check=True,
    )

    # Write SRT subtitles
    srt_lines = []
    for i, (s0, s1, txt) in enumerate(all_srt, start=1):
        srt_lines.append(f'{i}\n{srt_ts(s0)} --> {srt_ts(s1)}\n{txt}\n')
    out_srt.write_text('\n'.join(srt_lines), encoding='utf-8')

    # Write CHAPTERS.md
    mins = int(cursor // 60)
    secs = int(cursor % 60)
    ch_md = [
        f'# {args.title_tag} — Chapters & Share Guide',
        '',
        f'- **Video:** `{out_mp4.name}` (`1920×1080`, `30 fps`, H.264/AAC, `{mins}:{secs:02d}`)',
        f'- **Voice:** `{cfg["voice"]}` (rate `{cfg.get("rate", "+0%")}`)',
        f'- **Subtitles:** `{out_srt.name}` (also burned in at the bottom for mobile/muted viewing)',
        '- **Data Source:** 100% real empirical measurements from `OLD/CacheQoS_Final_T4.zip` (22 runs, 51,300 rows, 102/102 SHA-256 verified) plus verified live Colab T4 run `20261219_061319`',
        '',
        '## Chapter Timestamps',
    ]
    for ts, chap, title in chapters:
        ch_md.append(f'- `{chap_ts(ts)}` — **{chap}**: {title}')
    ch_md.extend([
        '',
        '## Quick Links for the Team',
        '- **Run on Google Colab (zero zip upload):** Upload `colab/CacheQoS_Fresh_Run.ipynb`, pick **Tesla T4 GPU**, click **Run all** (`FAST_DEMO` finishes in ~68 s).',
        '- **Open CacheQoS Studio locally (no GPU required):** `npm run preview --prefix frontend -- --port 4173`',
    ])
    out_chapters.write_text('\n'.join(ch_md) + '\n', encoding='utf-8')

    mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f'\n[DONE] Final MP4: {out_mp4} ({mb:.2f} MiB, {mins}:{secs:02d}, total wall={time.time() - t_start:.1f}s)')
    print(f'[DONE] Subtitles: {out_srt} ({len(all_srt)} cues)')
    print(f'[DONE] Chapters : {out_chapters}')


if __name__ == '__main__':
    main()
