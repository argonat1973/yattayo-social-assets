"""Illustrazioni vettoriali (disegnate con Pillow) per le card Yattayo.

Ogni funzione art_* restituisce un'immagine RGBA trasparente (circa 400x500) con
un oggetto illustrato nei colori del brand. place() la ruota, aggiunge un'ombra
morbida e la incolla sulla card.

Le illustrazioni non contengono numeri o dati: sono simboliche (nessuna statistica).
"""
from PIL import Image, ImageDraw, ImageFilter

VIOLET = (108, 60, 224)
VIOLET_LT = (196, 178, 255)
VIOLET_PALE = (238, 232, 255)
ORANGE = (255, 107, 53)
ORANGE_LT = (255, 196, 172)
INK = (26, 18, 51)
GREY = (220, 216, 232)
GREY_DK = (160, 152, 185)
WHITE = (255, 255, 255)
GREEN = (46, 196, 140)

S = 2  # supersampling per bordi morbidi


def _canvas(w=400, h=500):
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def _done(im):
    return im.resize((im.width // S, im.height // S), Image.LANCZOS)


def _r(box):
    return [v * S for v in box]


def _heart(d, cx, cy, r, color):
    d.ellipse(_r([cx - r, cy - r * 0.6, cx, cy + r * 0.4]), fill=color)
    d.ellipse(_r([cx, cy - r * 0.6, cx + r, cy + r * 0.4]), fill=color)
    d.polygon([(v * S) for v in (cx - r * 0.95, cy + r * 0.05, cx + r * 0.95, cy + r * 0.05, cx, cy + r * 1.05)], fill=color)


def _check(d, x, y, s, color, width=5):
    d.line([((x) * S, (y + s * 0.5) * S), ((x + s * 0.38) * S, (y + s * 0.88) * S), ((x + s) * S, (y + s * 0.1) * S)],
           fill=color, width=width * S, joint="curve")


def _lines(d, x, y, widths, color, h=12, gap=24):
    for i, w in enumerate(widths):
        d.rounded_rectangle(_r([x, y + i * gap, x + w, y + i * gap + h]), radius=h // 2 * S, fill=color)


# ---------------------------------------------------------------- illustrazioni

def art_phone():
    """Smartphone con un post social pronto, cuori e notifica."""
    im, d = _canvas(400, 520)
    d.rounded_rectangle(_r([60, 10, 340, 510]), radius=44 * S, fill=INK)
    d.rounded_rectangle(_r([74, 24, 326, 496]), radius=34 * S, fill=WHITE)
    d.rounded_rectangle(_r([165, 34, 235, 46]), radius=6 * S, fill=INK)
    # intestazione post
    d.ellipse(_r([92, 64, 128, 100]), fill=VIOLET)
    _lines(d, 140, 70, [110, 70], GREY, h=10, gap=18)
    # immagine del post
    d.rounded_rectangle(_r([92, 114, 308, 300]), radius=16 * S, fill=VIOLET_PALE)
    d.ellipse(_r([230, 132, 280, 182]), fill=ORANGE_LT)
    d.polygon([(v * S) for v in (92, 300, 170, 200, 240, 300)], fill=VIOLET_LT)
    d.polygon([(v * S) for v in (170, 300, 245, 225, 308, 290, 308, 300)], fill=VIOLET)
    # azioni
    _heart(d, 108, 326, 13, ORANGE)
    d.ellipse(_r([134, 314, 160, 340]), outline=GREY_DK, width=4 * S)
    d.polygon([(v * S) for v in (176, 316, 200, 327, 176, 340)], outline=GREY_DK, width=4 * S)
    _lines(d, 92, 360, [200, 170, 120], GREY, h=11, gap=24)
    # bottone pubblica
    d.rounded_rectangle(_r([92, 440, 308, 476]), radius=18 * S, fill=VIOLET)
    _check(d, 186, 449, 22, WHITE, 5)
    # bolla notifica cuori
    d.rounded_rectangle(_r([6, 150, 118, 206]), radius=28 * S, fill=ORANGE)
    _heart(d, 40, 176, 14, WHITE)
    _lines(d, 64, 172, [36], WHITE, h=10)
    return _done(im)


def art_chart():
    """Pannello analisi: barre in crescita, linea di tendenza e lente."""
    im, d = _canvas(420, 460)
    d.rounded_rectangle(_r([20, 30, 400, 430]), radius=30 * S, fill=WHITE)
    _lines(d, 52, 66, [150], INK, h=14)
    _lines(d, 52, 92, [100], GREY, h=10)
    d.rounded_rectangle(_r([300, 58, 368, 92]), radius=17 * S, fill=VIOLET_PALE)
    _check(d, 322, 64, 22, VIOLET, 5)
    base = 380
    bars = [70, 110, 95, 160, 210]
    for i, hgt in enumerate(bars):
        x = 60 + i * 64
        col = VIOLET_LT if i < len(bars) - 1 else ORANGE
        d.rounded_rectangle(_r([x, base - hgt, x + 40, base]), radius=10 * S, fill=col)
    d.line([(v * S) for v in (52, base, 372, base)], fill=GREY, width=4 * S)
    pts = [(80, 285), (144, 250), (208, 262), (272, 200), (336, 150)]
    d.line([(x * S, y * S) for x, y in pts], fill=VIOLET, width=7 * S, joint="curve")
    for x, y in pts:
        d.ellipse(_r([x - 9, y - 9, x + 9, y + 9]), fill=WHITE, outline=VIOLET, width=5 * S)
    # freccia
    d.polygon([(v * S) for v in (336, 120, 360, 150, 312, 152)], fill=VIOLET)
    # badge "su"
    d.ellipse(_r([330, 2, 410, 82]), fill=ORANGE)
    d.polygon([(v * S) for v in (370, 20, 392, 50, 348, 50)], fill=WHITE)
    d.rectangle(_r([362, 48, 378, 66]), fill=WHITE)
    return _done(im)


def art_browser():
    """Finestra browser con la URL del sito che diventa strategia (checklist)."""
    im, d = _canvas(430, 440)
    d.rounded_rectangle(_r([10, 20, 420, 420]), radius=26 * S, fill=WHITE)
    d.rounded_rectangle(_r([10, 20, 420, 84]), radius=26 * S, fill=VIOLET_PALE)
    d.rectangle(_r([10, 60, 420, 84]), fill=VIOLET_PALE)
    for i, c in enumerate([ORANGE, (255, 196, 61), GREEN]):
        d.ellipse(_r([34 + i * 28, 42, 52 + i * 28, 60]), fill=c)
    d.rounded_rectangle(_r([130, 38, 396, 66]), radius=14 * S, fill=WHITE)
    d.ellipse(_r([142, 45, 156, 59]), outline=GREY_DK, width=3 * S)
    _lines(d, 166, 47, [140], GREY_DK, h=10)
    # strategia generata
    rows = [(VIOLET, 230), (ORANGE, 190), (VIOLET, 210), (ORANGE, 160)]
    for i, (c, w) in enumerate(rows):
        y = 116 + i * 72
        d.rounded_rectangle(_r([40, y, 86, y + 46]), radius=12 * S, fill=c)
        _check(d, 50, y + 11, 26, WHITE, 5)
        _lines(d, 104, y + 6, [w, w - 70], GREY if i else INK, h=12, gap=22)
    # cursore AI / scintilla
    _sparkle(d, 380, 380, 34, ORANGE)
    _sparkle(d, 336, 340, 16, VIOLET)
    return _done(im)


def art_calendar():
    """Calendario con post pianificati."""
    im, d = _canvas(420, 440)
    d.rounded_rectangle(_r([10, 30, 410, 430]), radius=28 * S, fill=WHITE)
    d.rounded_rectangle(_r([10, 30, 410, 104]), radius=28 * S, fill=VIOLET)
    d.rectangle(_r([10, 80, 410, 104]), fill=VIOLET)
    for x in (110, 310):
        d.rounded_rectangle(_r([x - 9, 10, x + 9, 56]), radius=9 * S, fill=INK)
    _lines(d, 150, 58, [120], WHITE, h=14)
    filled = {(0, 1): ORANGE, (1, 3): VIOLET, (2, 0): VIOLET, (2, 4): ORANGE, (3, 2): VIOLET, (1, 5): ORANGE, (3, 6): VIOLET}
    for r in range(4):
        for c in range(7):
            x, y = 34 + c * 52, 128 + r * 72
            col = filled.get((r, c))
            if col:
                d.rounded_rectangle(_r([x, y, x + 42, y + 56]), radius=10 * S, fill=col)
                d.ellipse(_r([x + 14, y + 20, x + 28, y + 34]), fill=WHITE)
            else:
                d.rounded_rectangle(_r([x, y, x + 42, y + 56]), radius=10 * S, fill=VIOLET_PALE)
    # orologio
    d.ellipse(_r([320, 340, 416, 436]), fill=ORANGE)
    d.ellipse(_r([332, 352, 404, 424]), fill=WHITE)
    d.line([(v * S) for v in (368, 388, 368, 364)], fill=INK, width=6 * S)
    d.line([(v * S) for v in (368, 388, 386, 398)], fill=INK, width=6 * S)
    return _done(im)


def art_chat():
    """Chat: l'AI propone, il titolare approva."""
    im, d = _canvas(420, 480)
    # bolla AI
    d.rounded_rectangle(_r([10, 30, 350, 210]), radius=30 * S, fill=WHITE)
    d.polygon([(v * S) for v in (40, 200, 30, 244, 86, 206)], fill=WHITE)
    d.ellipse(_r([34, 54, 84, 104]), fill=VIOLET)
    _sparkle(d, 59, 79, 15, WHITE)
    _lines(d, 100, 62, [200, 170], INK, h=13, gap=26)
    _lines(d, 40, 126, [270, 230], GREY, h=12, gap=24)
    # pulsanti approva / rifiuta
    d.rounded_rectangle(_r([150, 240, 410, 300]), radius=30 * S, fill=VIOLET)
    _check(d, 176, 255, 30, WHITE, 6)
    _lines(d, 222, 263, [150], WHITE, h=14)
    d.rounded_rectangle(_r([150, 314, 410, 374]), radius=30 * S, fill=VIOLET_PALE)
    _lines(d, 222, 337, [120], GREY_DK, h=14)
    d.line([(v * S) for v in (180, 332, 204, 356)], fill=GREY_DK, width=6 * S)
    d.line([(v * S) for v in (204, 332, 180, 356)], fill=GREY_DK, width=6 * S)
    # cursore mano
    d.ellipse(_r([300, 270, 340, 310]), fill=ORANGE_LT)
    d.polygon([(v * S) for v in (318, 288, 318, 370, 338, 352, 352, 386, 368, 378, 354, 346, 380, 344)], fill=INK)
    _sparkle(d, 380, 450, 22, ORANGE)
    return _done(im)


def _sparkle(d, cx, cy, r, color):
    k = r * 0.28
    d.polygon([(v * S) for v in (cx, cy - r, cx + k, cy - k, cx + r, cy, cx + k, cy + k, cx, cy + r,
                                  cx - k, cy + k, cx - r, cy, cx - k, cy - k)], fill=color)


def art_sparkles():
    """Scintille AI (decorazione leggera)."""
    im, d = _canvas(400, 400)
    _sparkle(d, 220, 190, 120, ORANGE)
    _sparkle(d, 90, 80, 48, VIOLET_LT)
    _sparkle(d, 340, 330, 40, WHITE)
    _sparkle(d, 80, 320, 26, ORANGE_LT)
    return _done(im)


ARTS = {"phone": art_phone, "chart": art_chart, "browser": art_browser,
        "calendar": art_calendar, "chat": art_chat, "sparkles": art_sparkles}


def place(img, art, cx, cy, width, angle=-6, shadow=True, shadow_color=(20, 10, 50)):
    """Ridimensiona l'illustrazione a 'width', la ruota e la incolla centrata in (cx, cy)."""
    ratio = width / art.width
    art = art.resize((int(art.width * ratio), int(art.height * ratio)), Image.LANCZOS)
    pad = 60
    canvas = Image.new("RGBA", (art.width + 2 * pad, art.height + 2 * pad), (0, 0, 0, 0))
    canvas.paste(art, (pad, pad), art)
    canvas = canvas.rotate(angle, resample=Image.BICUBIC, expand=True)
    x, y = int(cx - canvas.width / 2), int(cy - canvas.height / 2)
    if shadow:
        a = canvas.split()[3].point(lambda v: int(v * 0.35))
        sh = Image.new("RGBA", canvas.size, shadow_color + (0,))
        sh.putalpha(a)
        sh = sh.filter(ImageFilter.GaussianBlur(18))
        img.paste(sh, (x + 14, y + 24), sh)
    img.paste(canvas, (x, y), canvas)
