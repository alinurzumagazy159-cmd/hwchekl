BG = "#07050F"
PANEL = "#0D0919"
CARD = "#150E2B"
CARD_HOVER = "#1F1442"
PURPLE = "#A855F7"
PURPLE_DARK = "#4C1D95"
PURPLE_DIM = "#3B2468"
CYAN = "#22D3EE"
CYAN_DARK = "#0E7490"
TEXT = "#EDE9FE"
MUTED = "#8B83A8"
OK, WARN, FAIL = "#34D399", "#FBBF24", "#F87171"
KIND_COLOR = {"ok": OK, "warn": WARN, "fail": FAIL}


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lerp(c1: str, c2: str, t: float) -> str:
    a, b = _rgb(c1), _rgb(c2)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))
