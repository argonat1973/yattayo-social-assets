#!/usr/bin/env python3
"""Generatore di card tipografiche Yattayo AI (1080x1350, JPEG, 4:5 per Instagram/Facebook).

Uso base (compatibile con le versioni precedenti):
  python3 yattayo_card.py --fonts DIR --out card.jpg --title "..." [--kicker "..."] \
      [--subtitle "..."] [--cta "..."] [--theme violet|light|orange|dark]

Opzioni per variare la grafica:
  --layout classic|split|steps|quote|bigword
      classic  titolo grande in alto, sottotitolo, CTA in basso (layout storico)
      split    blocco colorato in alto con il titolo, pannello chiaro in basso con testo e CTA
      steps    titolo + 2-4 passaggi numerati (usa --steps)
      quote    frase/manifesto tra virgolette grandi (usa --attribution)
      bigword  una parola gigante (--bigword) come gancio visivo, titolo sotto
  --deco circles|dots|mark|lines|none   decorazione di sfondo (default: dipende dal layout)
  --steps "Titolo passo: descrizione|Titolo passo: descrizione|..."
  --attribution "testo"   firma sotto la citazione (layout quote)
  --bigword "PAROLA"      parola gigante (layout bigword)
  --art phone|chart|browser|calendar|chat|sparkles|none
      illustrazione inclinata con ombra (in basso a destra; nel layout split sul pannello).
      phone = post pronto sul telefono, chart = analisi dei risultati, browser = strategia dal sito,
      calendar = pianificazione, chat = l'AI propone e tu approvi, sparkles = scintille AI.
      Nel layout steps viene ignorata.

Nel titolo puoi evidenziare parole chiave racchiudendole tra asterischi:
  --title "L'AI fa i *conti*, tu metti il *tocco umano*"
Le parole evidenziate prendono il colore d'accento (o un evidenziatore nel layout split).

Font richiesti in DIR: Sora.ttf e DMSans.ttf (variabili, da github.com/google/fonts:
  ofl/sora/Sora[wght].ttf  e  ofl/dmsans/DMSans[opsz,wght].ttf)
Logo: brand/yattayo-mark.png (cercato accanto a questo script).
"""
import argparse
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

VIOLET = (108, 60, 224)      # #6C3CE0
VIOLET_DK = (74, 36, 168)
ORANGE = (255, 107, 53)      # #FF6B35
WHITE = (255, 255, 255)
INK = (26, 18, 51)
LIGHT_BG = (246, 243, 255)

W, H = 1080, 1350
M = 90  # margine

THEMES = {
    "violet": dict(bg=VIOLET, bg_end=(88, 44, 196), bg2=VIOLET_DK, title=WHITE, text=(232, 225, 255), accent=ORANGE, hi=ORANGE,
                   cta_bg=ORANGE, cta_fg=WHITE, logo=WHITE, dot=ORANGE, panel=WHITE, panel_text=INK),
    "light":  dict(bg=LIGHT_BG, bg_end=(232, 224, 255), bg2=(233, 226, 255), title=INK, text=(70, 60, 110), accent=VIOLET, hi=ORANGE,
                   cta_bg=VIOLET, cta_fg=WHITE, logo=VIOLET, dot=ORANGE, panel=WHITE, panel_text=INK),
    "orange": dict(bg=ORANGE, bg_end=(246, 88, 46), bg2=(232, 84, 30), title=WHITE, text=(255, 236, 228), accent=VIOLET, hi=INK,
                   cta_bg=VIOLET, cta_fg=WHITE, logo=WHITE, dot=VIOLET, panel=WHITE, panel_text=INK),
    "dark":   dict(bg=(34, 24, 70), bg_end=INK, bg2=(44, 32, 88), title=WHITE, text=(205, 196, 240), accent=ORANGE, hi=ORANGE,
                   cta_bg=ORANGE, cta_fg=WHITE, logo=WHITE, dot=VIOLET, panel=LIGHT_BG, panel_text=INK),
}

DEFAULT_DECO = {"classic": "circles", "split": "dots", "steps": "lines", "quote": "mark", "bigword": "dots"}

HERE = os.path.dirname(os.path.abspath(__file__))
MARK_PATH = os.path.join(HERE, "brand", "yattayo-mark.png")
sys.path.insert(0, HERE)
import card_art  # noqa: E402

ART_TOP = H - 600  # con un'illustrazione in basso a destra il testo deve finire sopra questa quota


# ---------------------------------------------------------------- font e testo

def font(path, size, weight):
    f = ImageFont.truetype(path, size)
    try:
        vals = []
        for a in f.get_variation_axes():
            name = a.get("name", b"")
            name = name.decode() if isinstance(name, bytes) else str(name)
            if name.lower().startswith("weight"):
                vals.append(weight)
            elif "optical" in name.lower():
                vals.append(min(max(size / 2, a["minimum"]), a["maximum"]))
            else:
                vals.append(a.get("default", a["minimum"]))
        f.set_variation_by_axes(vals)
    except Exception:
        pass
    return f


def tokens(text):
    """Divide il testo in parole con flag di evidenziazione (*parola*). '\n' forza a capo."""
    out, hi, prev = [], False, ""
    for part in re.split(r"(\*|\n)", text):
        if part == "*":
            hi = not hi
        elif part == "\n":
            out.append(("\n", False))
        else:
            words = part.split()
            # punteggiatura attaccata a una parola evidenziata (es. "*parola*.") resta unita
            if words and not part[:1].isspace() and prev and not prev[-1:].isspace() and out and out[-1][0] != "\n":
                pw, phi = out.pop()
                out.append((pw, phi))
                out.append(("\u2060" + words[0], hi))
                words = words[1:]
            for w in words:
                out.append((w, hi))
            if part:
                prev = part
    return out


def plain(text):
    return text.replace("*", "")


def wrap_tokens(draw, toks, f, max_w):
    lines, cur = [], []
    sp = draw.textlength(" ", font=f)

    def width(ws):
        glued = sum(1 for i, (w, _) in enumerate(ws) if i and w.startswith("\u2060"))
        return (sum(draw.textlength(w.lstrip("\u2060"), font=f) for w, _ in ws)
                + sp * (max(len(ws) - 1, 0) - glued))

    for t in toks:
        if t[0] == "\n":
            lines.append(cur)
            cur = []
            continue
        if cur and width(cur + [t]) > max_w and not t[0].startswith("\u2060"):
            lines.append(cur)
            cur = [t]
        else:
            cur.append(t)
    if cur:
        lines.append(cur)
    return lines


def fit_rich(draw, text, path, max_w, max_h, start=112, min_size=52, weight=700, lh_ratio=1.12):
    toks = tokens(text)
    size = start
    while size >= min_size:
        f = font(path, size, weight)
        lines = wrap_tokens(draw, toks, f, max_w)
        lh = int(size * lh_ratio)
        if len(lines) * lh <= max_h and all(draw.textlength(w.lstrip("\u2060"), font=f) <= max_w for w, _ in toks if w != "\n"):
            return f, lines, lh
        size -= 4
    f = font(path, min_size, weight)
    return f, wrap_tokens(draw, toks, f, max_w), int(min_size * lh_ratio)


def draw_rich(draw, x, y, lines, f, lh, color, hi_color, marker=None, align="left", box_w=None):
    """Disegna righe di token. marker=(colore_sfondo, colore_testo) evidenzia con un riquadro."""
    sp = draw.textlength(" ", font=f)
    asc, desc = f.getmetrics()
    for ln in lines:
        lw = sum(draw.textlength(w.lstrip("\u2060"), font=f) for w, _ in ln) + sp * max(len(ln) - 1, 0)
        cx = x + ((box_w - lw) / 2 if align == "center" and box_w else 0)
        for i, (w, hi) in enumerate(ln):
            if w.startswith("\u2060"):
                w = w[1:]
                if i:
                    cx -= sp
            ww = draw.textlength(w, font=f)
            if hi and marker:
                pad = int(f.size * 0.12)
                draw.rounded_rectangle([cx - pad, y + int(asc * 0.18), cx + ww + pad, y + asc + int(desc * 0.6)],
                                       radius=int(f.size * 0.14), fill=marker[0])
                draw.text((cx, y), w, font=f, fill=marker[1])
            else:
                draw.text((cx, y), w, font=f, fill=hi_color if hi else color)
            cx += ww + sp
        y += lh
    return y


def wrap_plain(draw, text, f, max_w):
    return [" ".join(w for w, _ in ln) for ln in wrap_tokens(draw, tokens(plain(text)), f, max_w)]


# ---------------------------------------------------------------- elementi grafici

def tinted_mark(size, color, alpha=255):
    if not os.path.exists(MARK_PATH):
        return None
    m = Image.open(MARK_PATH).convert("RGBA")
    m = m.crop(m.split()[3].getbbox())
    ratio = size / max(m.size)
    m = m.resize((max(1, int(m.width * ratio)), max(1, int(m.height * ratio))), Image.LANCZOS)
    a = m.split()[3].point(lambda v: v * alpha // 255)
    solid = Image.new("RGBA", m.size, color + (255,))
    solid.putalpha(a)
    return solid


def logo(img, d, th, sora, x, y, theme, color=None, size=44):
    """Marchio Y + 'yattayo.ai'."""
    color = color or th["logo"]
    mk = tinted_mark(int(size * 1.15), color)
    tx = x
    if mk:
        img.paste(mk, (x, y + int(size * 0.02)), mk)
        tx = x + mk.width + 14
    lf = font(sora, size, 800)
    d.text((tx, y), "yattayo", font=lf, fill=color)
    lw = d.textlength("yattayo", font=lf)
    dot_col = th["accent"] if theme not in ("orange",) else VIOLET
    if color != th["logo"]:
        dot_col = ORANGE if color != ORANGE else VIOLET
    d.text((tx + lw, y), ".ai", font=lf, fill=dot_col)


def deco(img, d, th, kind, area=(0, 0, W, H)):
    x0, y0, x1, y1 = area
    if kind == "circles":
        d.ellipse([x1 - 420, y0 - 260, x1 + 260, y0 + 420], fill=th["bg2"])
        d.ellipse([x0 - 220, y1 - 360, x0 + 260, y1 + 120], fill=th["bg2"])
    elif kind == "dots":
        step = 34
        for gy in range(y0 + 60, y0 + 60 + 6 * step, step):
            for gx in range(x1 - 60 - 7 * step, x1 - 60, step):
                d.ellipse([gx - 4, gy - 4, gx + 4, gy + 4], fill=th["bg2"])
        d.ellipse([x1 - 200, y1 - 220, x1 + 160, y1 + 140], outline=th["dot"], width=10)
    elif kind == "lines":
        for i in range(6):
            off = i * 46
            d.line([(x1 - 380 + off, y0), (x1 + off, y0 + 380)], fill=th["bg2"], width=14)
    elif kind == "mark":
        mk = tinted_mark(760, th["bg2"])
        if mk:
            img.paste(mk, (x1 - mk.width + 210, y1 - mk.height + 300), mk)


def cta_button(d, dm, th, text, x, y, bg=None, fg=None):
    cf = font(dm, 38, 700)
    cw = d.textlength(text, font=cf)
    d.rounded_rectangle([x, y, x + cw + 80, y + 96], radius=48, fill=bg or th["cta_bg"])
    d.text((x + 40, y + 24), text, font=cf, fill=fg or th["cta_fg"])


# ---------------------------------------------------------------- layout

def layout_classic(img, d, th, a, sora, dm):
    deco(img, d, th, a.deco)
    add_art(img, a)
    d.rounded_rectangle([M, 250, M + 120, 262], radius=6, fill=th["accent"])
    logo(img, d, th, sora, M, 110, a.theme)
    y = 300
    if a.kicker:
        kf = font(dm, 34, 700)
        d.text((M, y), a.kicker.upper(), font=kf, fill=th["accent"] if a.theme == "light" else th["text"])
        y += 70
    cta_h = 120 if a.cta else 0
    sub_f = font(dm, 40, 450)
    sub_lines = wrap_plain(d, a.subtitle, sub_f, W - 2 * M) if a.subtitle else []
    sub_h = len(sub_lines) * 56 + (40 if sub_lines else 0)
    avail = H - y - 120 - cta_h - sub_h - 60
    if a.art != "none":
        avail = ART_TOP - y - sub_h - 20
    tf, tl, tlh = fit_rich(d, a.title, sora, W - 2 * M, avail)
    y = draw_rich(d, M, y, tl, tf, tlh, th["title"], th["hi"] if a.theme != "light" else ORANGE)
    y += 40
    for l in sub_lines:
        d.text((M, y), l, font=sub_f, fill=th["text"])
        y += 56
    if a.cta:
        cta_button(d, dm, th, a.cta, M, H - 120 - 96)


def add_art(img, a, cx=W - 195, cy=H - 330, width=360, angle=-7):
    if a.art and a.art != "none":
        card_art.place(img, card_art.ARTS[a.art](), cx, cy, width, angle)


def layout_split(img, d, th, a, sora, dm):
    split_y = int(H * 0.60)
    deco(img, d, th, a.deco, (0, 0, W, split_y))
    logo(img, d, th, sora, M, 100, a.theme)
    y = 230
    if a.kicker:
        kf = font(dm, 32, 700)
        kw = d.textlength(a.kicker.upper(), font=kf)
        d.rounded_rectangle([M, y, M + kw + 44, y + 58], radius=29, fill=th["accent"] if a.theme != "light" else VIOLET)
        d.text((M + 22, y + 10), a.kicker.upper(), font=kf, fill=WHITE)
        y += 100
    tf, tl, tlh = fit_rich(d, a.title, sora, W - 2 * M, split_y - y - 60, start=104)
    marker = (th["hi"], WHITE) if a.theme != "light" else (ORANGE, WHITE)
    if a.theme == "orange":
        marker = (INK, WHITE)
    draw_rich(d, M, y, tl, tf, tlh, th["title"], th["hi"], marker=marker)

    # pannello inferiore
    d.rectangle([0, split_y, W, H], fill=th["panel"] if a.theme != "light" else WHITE)
    d.rectangle([0, split_y, W, split_y + 14], fill=th["accent"] if a.theme != "violet" else ORANGE)
    add_art(img, a, cx=W - 200, cy=split_y + 250, width=330, angle=6)
    py = split_y + 70
    if a.subtitle:
        sf = font(dm, 42, 500)
        sub_w = W - 2 * M - (330 if a.art != "none" else 0)
        for l in wrap_plain(d, a.subtitle, sf, sub_w):
            d.text((M, py), l, font=sf, fill=th["panel_text"])
            py += 58
    if a.cta:
        cta_button(d, dm, th, a.cta, M, H - 100 - 96, bg=VIOLET if a.theme != "violet" else ORANGE, fg=WHITE)


def layout_steps(img, d, th, a, sora, dm):
    a.art = "none"
    deco(img, d, th, a.deco)
    logo(img, d, th, sora, M, 100, a.theme)
    steps = [s.strip() for s in (a.steps or "").split("|") if s.strip()]
    if not 2 <= len(steps) <= 4:
        raise SystemExit("--steps richiede da 2 a 4 passaggi separati da '|'")
    y = 220
    if a.kicker:
        kf = font(dm, 32, 700)
        d.text((M, y), a.kicker.upper(), font=kf, fill=th["accent"] if a.theme == "light" else th["text"])
        y += 60
    cta_h = 140 if a.cta else 0
    row_h = 168 if len(steps) <= 3 else 140
    steps_h = len(steps) * row_h
    tf, tl, tlh = fit_rich(d, a.title, sora, W - 2 * M, H - y - steps_h - cta_h - 150, start=88, min_size=48)
    y = draw_rich(d, M, y, tl, tf, tlh, th["title"], th["hi"] if a.theme != "light" else ORANGE)
    y += 50

    nf = font(sora, 44, 800)
    hf = font(sora, 42, 700)
    bf = font(dm, 34, 450)
    circle_bg = th["accent"] if a.theme != "light" else VIOLET
    line_x = M + 40
    d.line([(line_x, y + 40), (line_x, y + (len(steps) - 1) * row_h + 40)], fill=th["bg2"] if a.theme != "light" else (210, 200, 245), width=6)
    for i, s in enumerate(steps):
        head, _, body = s.partition(":")
        cy = y + i * row_h
        d.ellipse([M, cy, M + 80, cy + 80], fill=circle_bg)
        num = str(i + 1)
        d.text((M + 40 - d.textlength(num, font=nf) / 2, cy + 12), num, font=nf, fill=WHITE)
        tx = M + 115
        d.text((tx, cy + 2), head.strip(), font=hf, fill=th["title"])
        by = cy + 58
        for l in wrap_plain(d, body.strip(), bf, W - tx - M)[:2]:
            d.text((tx, by), l, font=bf, fill=th["text"])
            by += 42
    if a.cta:
        cta_button(d, dm, th, a.cta, M, H - 100 - 96)


def layout_quote(img, d, th, a, sora, dm):
    deco(img, d, th, a.deco if a.art == "none" else "none")
    add_art(img, a, cx=W - 175, cy=H - 215, width=300, angle=-7)
    logo(img, d, th, sora, M, 100, a.theme)
    qf = font(sora, 300, 800)
    d.text((M - 10, 150), "“", font=qf, fill=th["accent"] if a.theme != "orange" else VIOLET)
    y = 420
    cta_h = 140 if a.cta else 0
    att_h = 90 if a.attribution else 0
    avail = H - y - cta_h - att_h - 140
    if a.art != "none":
        avail = H - 400 - y - att_h
    tf, tl, tlh = fit_rich(d, a.title, sora, W - 2 * M, avail, start=84, min_size=46, weight=600, lh_ratio=1.2)
    y = draw_rich(d, M, y, tl, tf, tlh, th["title"], th["hi"] if a.theme != "light" else ORANGE)
    if a.attribution:
        y += 30
        d.rounded_rectangle([M, y + 22, M + 60, y + 28], radius=3, fill=th["accent"] if a.theme != "orange" else VIOLET)
        af = font(dm, 34, 600)
        d.text((M + 80, y), a.attribution, font=af, fill=th["text"])
    if a.cta:
        cta_button(d, dm, th, a.cta, M, H - 100 - 96)


def layout_bigword(img, d, th, a, sora, dm):
    deco(img, d, th, a.deco)
    add_art(img, a)
    logo(img, d, th, sora, M, 100, a.theme)
    word = (a.bigword or plain(a.title).split()[0]).upper()
    size = 260
    while size > 90:
        bf = font(sora, size, 800)
        if d.textlength(word, font=bf) <= W - 2 * M:
            break
        size -= 8
    y = 230
    if a.kicker:
        kf = font(dm, 32, 700)
        d.text((M, y), a.kicker.upper(), font=kf, fill=th["accent"] if a.theme == "light" else th["text"])
        y += 60
    d.text((M - 6, y), word, font=bf, fill=th["accent"] if a.theme != "orange" else INK)
    y += int(size * 1.22)
    d.rounded_rectangle([M, y, M + 120, y + 12], radius=6, fill=th["title"])
    y += 50
    cta_h = 140 if a.cta else 0
    sub_f = font(dm, 40, 450)
    sub_lines = wrap_plain(d, a.subtitle, sub_f, W - 2 * M) if a.subtitle else []
    sub_h = len(sub_lines) * 56 + (30 if sub_lines else 0)
    avail = H - y - cta_h - sub_h - 120
    if a.art != "none":
        avail = ART_TOP - y - sub_h - 10
    tf, tl, tlh = fit_rich(d, a.title, sora, W - 2 * M, avail, start=80, min_size=44)
    y = draw_rich(d, M, y, tl, tf, tlh, th["title"], th["hi"] if a.theme != "light" else ORANGE)
    y += 30
    for l in sub_lines:
        d.text((M, y), l, font=sub_f, fill=th["text"])
        y += 56
    if a.cta:
        cta_button(d, dm, th, a.cta, M, H - 100 - 96)


def gradient(c1, c2):
    """Sfondo con leggera sfumatura diagonale."""
    if c1 == c2:
        return Image.new("RGB", (W, H), c1)
    small = Image.new("RGB", (64, 80))
    px = small.load()
    for yy in range(80):
        for xx in range(64):
            t = (xx / 63 * 0.35 + yy / 79 * 0.65)
            px[xx, yy] = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
    return small.resize((W, H), Image.BICUBIC)


LAYOUTS = {"classic": layout_classic, "split": layout_split, "steps": layout_steps,
           "quote": layout_quote, "bigword": layout_bigword}


def render(a):
    th = THEMES[a.theme]
    a.deco = a.deco or DEFAULT_DECO[a.layout]
    sora = os.path.join(a.fonts, "Sora.ttf")
    dm = os.path.join(a.fonts, "DMSans.ttf")
    a.art = a.art or "none"
    img = gradient(th["bg"], th.get("bg_end", th["bg"]))
    d = ImageDraw.Draw(img)
    LAYOUTS[a.layout](img, d, th, a, sora, dm)
    img.save(a.out, "JPEG", quality=90, optimize=True, progressive=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--fonts", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--kicker", default="")
    p.add_argument("--subtitle", default="")
    p.add_argument("--cta", default="")
    p.add_argument("--theme", default="violet", choices=list(THEMES))
    p.add_argument("--layout", default="classic", choices=list(LAYOUTS))
    p.add_argument("--deco", default=None, choices=["circles", "dots", "mark", "lines", "none"])
    p.add_argument("--steps", default="")
    p.add_argument("--attribution", default="")
    p.add_argument("--bigword", default="")
    p.add_argument("--art", default="none", choices=list(card_art.ARTS) + ["none"])
    render(p.parse_args())
