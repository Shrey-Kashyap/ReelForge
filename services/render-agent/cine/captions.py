"""Large word-pop captions, one to three words, with the reveal highlighted."""
from bisect import bisect_right
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont, features

from cine.motion import spring

COLORS = {"surprise": "#FFD23F", "whisper": "#BFD7FF", "tension": "#FFB4A2"}


# First installed wins: Linux names, then Windows, then macOS.
FONTS = {"latin": ("DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf"),
         "devanagari": ("NotoSansDevanagari-Bold.ttf", "NirmalaB.ttf", "Nirmala.ttc", "Kohinoor.ttc")}


def font_name(text):
    script = "latin"
    if any("\u0900" <= c <= "\u097f" for c in text):
        if not features.check("raqm"):
            raise ValueError("Hindi captions need Pillow with complex text layout (libraqm)")
        script = "devanagari"
    for name in FONTS[script]:
        try:
            ImageFont.truetype(name, 20)
            return name
        except OSError:
            continue
    raise ValueError(f"No caption font found; install one of {', '.join(FONTS[script])}")


def chunks(words, max_words=3, max_chars=16):
    """words: (start, end, text, style). Never mixes styles or crosses punctuation."""
    out, group = [], []
    for w in words:
        if group and (len(group) >= max_words or w[3] != group[-1][3]
                      or group[-1][2][-1] in ".!?,;:।…" or w[0] - group[-1][1] > 0.12
                      or len(" ".join(x[2] for x in group + [w])) > max_chars):
            out.append(group)
            group = []
        group.append(w)
    if group:
        out.append(group)
    return [(g[0][0], g[-1][1], " ".join(x[2] for x in g), g[0][3]) for g in out]


@lru_cache(maxsize=256)
def sprite(text, style, width):
    size = round(width * (0.105 if style == "surprise" else 0.082))
    name = font_name(text)
    font = ImageFont.truetype(name, size)
    while font.getlength(text) > width * 0.82 and size > 20:
        size -= 2
        font = ImageFont.truetype(name, size)
    stroke = max(2, size // 9)
    left, top, right, bottom = font.getbbox(text, stroke_width=stroke)
    im = Image.new("RGBA", (right - left + stroke * 2, bottom - top + stroke * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((stroke - left, stroke - top), text, font=font,
                            fill=COLORS.get(style, "#FFFFFF"), stroke_width=stroke, stroke_fill="#0B0D12")
    return im


class Track:
    """Sorted cue list; lookup is a binary search."""

    def __init__(self, cues):
        self.cues = sorted(cues)
        self.starts = [c[0] for c in self.cues]

    def at(self, t):
        i = bisect_right(self.starts, t) - 1
        return self.cues[i] if i >= 0 and t < self.cues[i][1] + 0.08 else None

    def draw(self, frame, t):
        cue = self.at(t)
        if not cue:
            return frame
        start, _, text, style = cue
        im = sprite(text, style, frame.width)
        k = 0.65 + 0.35 * spring(t - start, 420, 24)
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.Resampling.BILINEAR)
        frame.paste(im, ((frame.width - im.width) // 2, round(frame.height * 0.70) - im.height // 2), im)
        return frame
