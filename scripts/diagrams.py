#!/usr/bin/env python3
"""Hand-drawn SVG diagrams for youtube-notes-skill (standard library only).

A diagram is a fenced block in notes.md:

    ```diagram
    type: graph
    nodes: s a x z
    edges: s-a s-x a-z
    caption: Levels from s
    ```

Types: graph, flow, cells, compare. See templates/diagrams.md for every option.
render(text) returns an SVG string, or raises DiagramError with a clear message.
"""
import html
import math
import random
import re

INK = "#1d1b19"
BLUE = "#2b4c9b"
ORANGE = "#e0552a"
YELLOW = "#ffd84a"
PINK = "#ffb3c1"
GREEN = "#9be3b0"
SKY = "#a8d4ff"
PAPER = "#fffdf6"
HAND = "Kalam, 'Noteworthy', 'Comic Sans MS', cursive"
TITLE = "Caveat, Kalam, cursive"
FILLS = {"yellow": YELLOW, "pink": PINK, "green": GREEN, "blue": SKY, "orange": "#ffc29e"}


class DiagramError(ValueError):
    pass


# ---------------- sketch primitives ----------------

class Pen:
    def __init__(self, seed):
        self.r = random.Random(seed)
        self.out = []

    def j(self, s=1.0):
        return self.r.uniform(-s, s)

    def line(self, x1, y1, x2, y2, color=INK, w=2.0, double=True):
        length = math.hypot(x2 - x1, y2 - y1) or 1
        nx, ny = -(y2 - y1) / length, (x2 - x1) / length
        for k in range(2 if double else 1):
            bow = self.j(min(2.2, length / 60))
            mx, my = (x1 + x2) / 2 + nx * bow, (y1 + y2) / 2 + ny * bow
            self.out.append('<path d="M%.1f %.1f Q%.1f %.1f %.1f %.1f" fill="none" stroke="%s" stroke-width="%.2f" '
                            'stroke-linecap="round" opacity="%s"/>'
                            % (x1 + self.j(.8), y1 + self.j(.8), mx, my, x2 + self.j(.8), y2 + self.j(.8),
                               color, w if k == 0 else w * .7, "1" if k == 0 else ".55"))

    def rect(self, x, y, w, h, color=INK, sw=2.0, fill=None):
        if fill:
            self.out.append('<path d="M%.1f %.1f L%.1f %.1f L%.1f %.1f L%.1f %.1f Z" fill="%s" opacity=".85"/>'
                            % (x + 3 + self.j(2), y + 4 + self.j(2), x + w - 2 + self.j(2), y + 2 + self.j(2),
                               x + w - 3 + self.j(2), y + h - 3 + self.j(2), x + 4 + self.j(2), y + h - 2 + self.j(2), fill))
        o = 3
        self.line(x - o * .6, y, x + w + o, y + self.j(), color, sw)
        self.line(x + w, y - o * .6, x + w + self.j(), y + h + o, color, sw)
        self.line(x + w + o * .6, y + h, x - o, y + h + self.j(), color, sw)
        self.line(x, y + h + o * .6, x + self.j(), y - o, color, sw)

    def ellipse(self, cx, cy, rx, ry, color=INK, sw=2.0, fill=None):
        if fill:
            self.out.append('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="%s" opacity=".9"/>'
                            % (cx + self.j(1.5), cy + self.j(1.5), rx * .96, ry * .96, fill))
        for k in range(2):
            start = self.r.uniform(0, 2 * math.pi)
            turn = 2 * math.pi + self.r.uniform(.15, .45)
            pts = []
            n = 36
            for i in range(n + 1):
                a = start + turn * i / n
                f = 1 + self.j(.035)
                pts.append((cx + math.cos(a) * rx * f, cy + math.sin(a) * ry * f))
            d = "M%.1f %.1f " % pts[0] + " ".join("L%.1f %.1f" % p for p in pts[1:])
            self.out.append('<path d="%s" fill="none" stroke="%s" stroke-width="%.2f" stroke-linejoin="round" '
                            'stroke-linecap="round" opacity="%s"/>' % (d, color, sw if k == 0 else sw * .6, "1" if k == 0 else ".5"))

    def arrow(self, x1, y1, x2, y2, color=INK, sw=2.0, head=11):
        self.line(x1, y1, x2, y2, color, sw)
        a = math.atan2(y2 - y1, x2 - x1)
        for side in (1, -1):
            b = a + math.pi + side * math.radians(26 + self.j(4))
            self.line(x2, y2, x2 + math.cos(b) * head, y2 + math.sin(b) * head, color, sw, double=False)

    def curve_arrow(self, pts, color=INK, sw=2.0, head=11):
        d = "M%.1f %.1f " % pts[0]
        d += "C" + " ".join("%.1f %.1f" % p for p in pts[1:4])
        self.out.append('<path d="%s" fill="none" stroke="%s" stroke-width="%.2f" stroke-linecap="round"/>' % (d, color, sw))
        (x1, y1), (x2, y2) = pts[2], pts[3]
        a = math.atan2(y2 - y1, x2 - x1)
        for side in (1, -1):
            b = a + math.pi + side * math.radians(26)
            self.line(x2, y2, x2 + math.cos(b) * head, y2 + math.sin(b) * head, color, sw, double=False)

    def text(self, x, y, s, size=17, color=INK, anchor="middle", font=HAND, weight=400, halo=False):
        extra = ' stroke="%s" stroke-width="5" stroke-linejoin="round" paint-order="stroke"' % PAPER if halo else ""
        self.out.append('<text x="%.1f" y="%.1f" font-family="%s" font-size="%s" font-weight="%d" fill="%s" '
                        'text-anchor="%s" dominant-baseline="central"%s>%s</text>'
                        % (x, y, font, size, weight, color, anchor, extra, html.escape(s)))

    def lines(self, x, y, rows, size=17, color=INK, gap=None, anchor="middle"):
        gap = gap or size * 1.3
        top = y - gap * (len(rows) - 1) / 2
        for i, r in enumerate(rows):
            self.text(x, top + i * gap, r, size, color, anchor)


def text_w(s, size=17):
    return len(s) * size * .5 + 4


def wrap(s, width=18):
    words, rows, cur = s.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            rows.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        rows.append(cur)
    return rows or [""]


# ---------------- parsing ----------------

def parse(text):
    spec = {}
    for raw in text.strip().split("\n"):
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        if ":" not in raw:
            raise DiagramError("line without 'key: value': %r" % raw.strip())
        k, v = raw.split(":", 1)
        spec[k.strip().lower()] = v.strip()
    if "type" not in spec:
        raise DiagramError("missing 'type:' (graph, flow, cells or compare)")
    return spec


def items(v, sep=None):
    if v is None:
        return []
    if sep is None:
        sep = "|" if "|" in v else ("," if "," in v else None)
    parts = v.split(sep) if sep else v.split()
    return [p.strip() for p in parts if p.strip()]


def pairs(v):
    out = {}
    for p in items(v, "," if "," in (v or "") else None):
        if "=" in p:
            k, val = p.split("=", 1)
            out[k.strip()] = val.strip()
    return out


def svg_wrap(pen, w, h, caption, title=None):
    pad_top = 34 if title else 6
    body = "".join(pen.out)
    need = max([w] + [len(t) * 11 + 40 for t in (title, caption) if t])   # Caveat at 22-25px is about 11px a letter
    shift = (need - w) / 2
    if shift > 0:
        body = '<g transform="translate(%.1f 0)">%s</g>' % (shift, body)
        w = int(need)
    parts = ['<svg class="dg" viewBox="0 0 %d %d" width="%d" xmlns="http://www.w3.org/2000/svg" role="img">'
             % (w, h + pad_top + (34 if caption else 8), w)]
    if title:
        parts.append('<text x="%d" y="22" font-family="%s" font-size="25" font-weight="700" fill="%s" '
                     'text-anchor="middle">%s</text>' % (w / 2, TITLE, BLUE, html.escape(title)))
    parts.append('<g transform="translate(0 %d)">%s</g>' % (pad_top, body))
    if caption:
        parts.append('<text x="%d" y="%d" font-family="%s" font-size="22" font-weight="700" fill="%s" '
                     'text-anchor="middle">%s</text>' % (w / 2, h + pad_top + 22, TITLE, ORANGE, html.escape(caption)))
    parts.append("</svg>")
    return "".join(parts)


# ---------------- graph ----------------

def render_graph(spec, seed):
    nodes = items(spec.get("nodes"), " " if "," not in spec.get("nodes", "") and "|" not in spec.get("nodes", "") else None)
    edges_raw = items(spec.get("edges"), "," if "," in spec.get("edges", "") else None)
    if not nodes:
        raise DiagramError("graph needs 'nodes:'")
    edges = []
    for e in edges_raw:
        m = re.match(r"^(.+?)\s*(->|>|--|-)\s*(.+)$", e)
        if not m:
            raise DiagramError("edge %r: write a-b (undirected) or a>b (directed)" % e)
        a, kind, b = m.group(1).strip(), m.group(2), m.group(3).strip()
        for n in (a, b):
            if n not in nodes:
                nodes.append(n)
        edges.append((a, b, kind in (">", "->")))
    root = spec.get("root", nodes[0])
    if root not in nodes:
        raise DiagramError("root %r is not a node" % root)
    highlight = set(items(spec.get("highlight"), " " if "," not in spec.get("highlight", "") else None))
    labels = pairs(spec.get("labels"))
    colors = pairs(spec.get("colors"))
    bands = spec.get("bands", "no").lower() in ("yes", "true", "1")
    horizontal = spec.get("direction", "down").lower() in ("right", "lr", "horizontal")

    adj = {n: [] for n in nodes}
    for a, b, _ in edges:
        adj[a].append(b)
        adj[b].append(a)
    level = {root: 0}
    order = [root]
    queue = [root]
    pending = [n for n in nodes if n != root]
    while True:
        while queue:
            u = queue.pop(0)
            for v in adj[u]:
                if v not in level:
                    level[v] = level[u] + 1
                    order.append(v)
                    queue.append(v)
        rest = [n for n in pending if n not in level]
        if not rest:
            break
        start = rest[0]
        level[start] = max(level.values()) + 1 if spec.get("layout", "levels") == "levels" else 0
        order.append(start)
        queue = [start]
    if "levels" in spec:
        for k, v in pairs(spec["levels"]).items():
            level[k] = int(v)
    rows = {}
    for n in order:
        rows.setdefault(level[n], []).append(n)
    depth = max(rows) + 1
    radius = {n: max(20, text_w(n, 18) / 2 + 8) for n in nodes}
    rad_y = {n: min(radius[n] * .92, 26) for n in nodes}     # long names become flat ovals, not huge circles
    widest = max(radius.values())
    gap_x, gap_y = max(96, widest * 2 + 30), 92
    width_n = max(len(r) for r in rows.values())
    pos = {}
    for lv in sorted(rows):
        row = rows[lv]
        if lv > 0:
            def bary(n):
                ps = [pos[p][0] for p in adj[n] if p in pos and level.get(p, 99) < lv]
                return sum(ps) / len(ps) if ps else 1e9
            row.sort(key=bary)
        span = (len(row) - 1) * gap_x
        for i, n in enumerate(row):
            pos[n] = ((width_n - 1) * gap_x / 2 - span / 2 + i * gap_x, lv * gap_y)
    left_pad = (110 if bands else 50) + max(0, widest - 30)
    if horizontal:
        pos = {n: (y, x) for n, (x, y) in pos.items()}
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    ox, oy = left_pad - min(xs), 40 - min(ys)
    pos = {n: (x + ox, y + oy) for n, (x, y) in pos.items()}
    W = int(max(x for x, _ in pos.values()) + max(60, widest + 40))
    H = int(max(y for _, y in pos.values()) + 46)
    pen = Pen(seed)
    if bands and not horizontal:
        for lv in range(depth):
            y = 40 + lv * gap_y
            pen.text(16, y, "level %d" % lv, 21, ORANGE, "start", TITLE, 700)
            if lv:
                ym = y - gap_y / 2
                x = 10
                while x < W - 10:
                    pen.line(x, ym, min(x + 14, W - 10), ym + pen.j(.6), "#c9bfa9", 1.4, double=False)
                    x += 24
    for a, b, directed in edges:
        (x1, y1), (x2, y2) = pos[a], pos[b]
        d = math.hypot(x2 - x1, y2 - y1) or 1
        ux, uy = (x2 - x1) / d, (y2 - y1) / d
        ra = 1 / math.sqrt((ux / radius[a]) ** 2 + (uy / rad_y[a]) ** 2)   # where the edge meets the oval
        rb = 1 / math.sqrt((ux / radius[b]) ** 2 + (uy / rad_y[b]) ** 2)
        sx, sy = x1 + ux * (ra + 3), y1 + uy * (ra + 3)
        ex, ey = x2 - ux * (rb + 4), y2 - uy * (rb + 4)
        if directed:
            pen.arrow(sx, sy, ex, ey, INK, 2)
        else:
            pen.line(sx, sy, ex, ey, INK, 2)
    for n in nodes:
        x, y = pos[n]
        fill = FILLS.get(colors.get(n, ""), None) or (YELLOW if n in highlight else PAPER)
        pen.ellipse(x, y, radius[n], rad_y[n], BLUE if n in highlight else INK, 2.2, fill)
        pen.text(x, y + 1, n, 19, INK)
    for n in nodes:                      # labels last, with a paper halo, so no edge runs through them
        if n in labels:
            x, y = pos[n]
            pen.text(x + radius[n] * .75 + 4, y - rad_y[n] - 6, labels[n], 21, ORANGE, "start", TITLE, 700, halo=True)
    return svg_wrap(pen, W, H, spec.get("caption"), spec.get("title"))


# ---------------- flow ----------------

def render_flow(spec, seed):
    steps = items(spec.get("steps"), "|")
    if len(steps) < 2:
        raise DiagramError("flow needs 'steps:' with at least 2 steps separated by |")
    loop = spec.get("loop", "no").lower() in ("yes", "true", "1")
    numbered = spec.get("numbers", "yes").lower() not in ("no", "false", "0")
    vertical = spec.get("direction", "").lower() in ("down", "vertical") or len(steps) > 4
    if not vertical and spec.get("direction", "").lower() not in ("right", "horizontal"):
        est = sum(max(110, max(text_w(r) for r in wrap(s, 16)) + 30) for s in steps) + 56 * (len(steps) - 1) + 64
        vertical = est > 700          # too wide to stay readable on a page: stack the steps
    pen = Pen(seed)
    wrapped = [wrap(s, 16 if not vertical else 30) for s in steps]
    lh = 23
    if not vertical:
        bw = [max(110, max(text_w(r) for r in rows) + 30) for rows in wrapped]
        bh = max(len(rows) for rows in wrapped) * lh + 28
        x, y = 30, 24
        boxes = []
        for i, rows in enumerate(wrapped):
            boxes.append((x, y, bw[i], bh))
            x += bw[i] + 56
        W, H = int(x - 56 + 34), int(y + bh + (64 if loop else 22))
        for i, (bx, by, w, h) in enumerate(boxes):
            pen.rect(bx, by, w, h, INK, 2.1, "#fff6c8" if i % 2 == 0 else "#e4f0ff")
            pen.lines(bx + w / 2, by + h / 2, wrapped[i], 17)
            if numbered:
                pen.ellipse(bx + 2, by + 2, 13, 13, ORANGE, 1.8, "#fff")
                pen.text(bx + 2, by + 3, str(i + 1), 15, ORANGE)
            if i:
                px, py, pw, ph = boxes[i - 1]
                pen.arrow(px + pw + 8, py + ph / 2, bx - 8, by + h / 2, INK, 2)
        if loop:
            (fx, fy, fw, fh), (lx, ly, lw, lh2) = boxes[0], boxes[-1]
            yb = fy + fh + 40
            pen.curve_arrow([(lx + lw / 2, ly + lh2 + 6), (lx + lw / 2, yb), (fx + fw / 2, yb), (fx + fw / 2, fy + fh + 8)],
                            ORANGE, 2)
            pen.text((fx + lx + lw) / 2, yb + 2, spec.get("loop_label", "repeat"), 21, ORANGE, "middle", TITLE, 700)
    else:
        bw = max(240, max(text_w(r) for rows in wrapped for r in rows) + 40)
        x, y = 60, 20
        boxes = []
        for rows in wrapped:
            h = len(rows) * lh + 24
            boxes.append((x, y, bw, h))
            y += h + 30
        loop_w = text_w(spec.get("loop_label", "repeat"), 21) * .8 + 70 if loop else 0
        W, H = int(x + bw + max(40, loop_w)), int(y - 30 + 16)
        for i, (bx, by, w, h) in enumerate(boxes):
            pen.rect(bx, by, w, h, INK, 2.1, "#fff6c8" if i % 2 == 0 else "#e4f0ff")
            pen.lines(bx + w / 2, by + h / 2, wrapped[i], 17)
            if numbered:
                pen.ellipse(bx - 2, by + 2, 13, 13, ORANGE, 1.8, "#fff")
                pen.text(bx - 2, by + 3, str(i + 1), 15, ORANGE)
            if i:
                px, py, pw, ph = boxes[i - 1]
                pen.arrow(bx + w / 2, py + ph + 6, bx + w / 2, by - 7, INK, 2)
        if loop:
            (fx, fy, fw, fh), (lx, ly, lw, lh2) = boxes[0], boxes[-1]
            xr = fx + fw + 56
            pen.curve_arrow([(lx + lw + 6, ly + lh2 / 2), (xr, ly + lh2 / 2), (xr, fy + fh / 2), (fx + fw + 8, fy + fh / 2)],
                            ORANGE, 2)
            pen.text(xr + 6, (fy + ly + lh2) / 2, spec.get("loop_label", "repeat"), 21, ORANGE, "start", TITLE, 700)
    return svg_wrap(pen, W, H, spec.get("caption"), spec.get("title"))


# ---------------- cells (array / queue / stack) ----------------

def render_cells(spec, seed):
    cells = items(spec.get("cells"), "|" if "|" in spec.get("cells", "") else ",")
    if not cells:
        raise DiagramError("cells needs 'cells:' separated by | or ,")
    pointers = pairs(spec.get("pointers"))
    highlight = set(items(spec.get("highlight"), ","))
    vertical = spec.get("direction", "").lower() in ("up", "vertical", "stack")
    label = spec.get("label", "")
    pen = Pen(seed)
    cw = max(58, max(text_w(c, 18) for c in cells) + 20)
    ch = 50
    marks = {}
    for name, idx in pointers.items():
        try:
            i = int(idx)
        except ValueError:
            raise DiagramError("pointer %s=%s: use the cell number, counting from 0" % (name, idx))
        if not 0 <= i < len(cells):
            raise DiagramError("pointer %s=%s is outside the %d cells" % (name, idx, len(cells)))
        marks.setdefault(i, []).append(name)
    if not vertical:
        x0 = 30 + (text_w(label, 22) + 20 if label else 0)
        y0 = 30
        for i, c in enumerate(cells):
            x = x0 + i * cw
            fill = YELLOW if str(i) in highlight or c in highlight else "#fffdf6"
            pen.rect(x, y0, cw, ch, INK, 2.1, fill)
            pen.text(x + cw / 2, y0 + ch / 2, c, 18)
            if spec.get("indices", "no").lower() in ("yes", "true"):
                pen.text(x + cw / 2, y0 - 12, str(i), 14, "#8a8070")
            if i in marks:
                pen.arrow(x + cw / 2, y0 + ch + 44, x + cw / 2, y0 + ch + 8, ORANGE, 2)
                pen.text(x + cw / 2, y0 + ch + 60, ", ".join(marks[i]), 22, ORANGE, "middle", TITLE, 700)
        if label:
            pen.text(26, y0 + ch / 2, label, 24, BLUE, "start", TITLE, 700)
        W = int(x0 + len(cells) * cw + 30)
        H = int(y0 + ch + (76 if marks else 20))
    else:
        x0, y0 = 60, 20
        n = len(cells)
        for i, c in enumerate(cells):
            y = y0 + (n - 1 - i) * ch
            fill = YELLOW if str(i) in highlight or c in highlight else "#fffdf6"
            pen.rect(x0, y, cw * 1.6, ch, INK, 2.1, fill)
            pen.text(x0 + cw * .8, y + ch / 2, c, 18)
            if i in marks:
                pen.arrow(x0 + cw * 1.6 + 60, y + ch / 2, x0 + cw * 1.6 + 8, y + ch / 2, ORANGE, 2)
                pen.text(x0 + cw * 1.6 + 66, y + ch / 2, ", ".join(marks[i]), 22, ORANGE, "start", TITLE, 700)
        # open-top container
        pen.line(x0 - 8, y0 - 14, x0 - 8, y0 + n * ch + 8, INK, 2.4)
        pen.line(x0 - 8, y0 + n * ch + 8, x0 + cw * 1.6 + 8, y0 + n * ch + 8, INK, 2.4)
        pen.line(x0 + cw * 1.6 + 8, y0 + n * ch + 8, x0 + cw * 1.6 + 8, y0 - 14, INK, 2.4)
        if label:
            pen.text(x0 + cw * .8, y0 + n * ch + 34, label, 24, BLUE, "middle", TITLE, 700)
        W = int(x0 + cw * 1.6 + (190 if marks else 40))
        H = int(y0 + n * ch + (50 if label else 20))
    return svg_wrap(pen, W, H, spec.get("caption"), spec.get("title"))


# ---------------- compare ----------------

def render_compare(spec, seed):
    left, right = items(spec.get("left"), "|"), items(spec.get("right"), "|")
    if len(left) < 2 or len(right) < 2:
        raise DiagramError("compare needs 'left:' and 'right:', each 'Heading | point | point'")
    pen = Pen(seed)
    rows_l = [wrap(p, 24) for p in left[1:]]
    rows_r = [wrap(p, 24) for p in right[1:]]
    colw = max(220, max(text_w(r) for rows in rows_l + rows_r for r in rows) + 50)
    lh = 23

    def height(rows):
        return 64 + sum(len(r) * lh + 10 for r in rows)

    h = max(height(rows_l), height(rows_r))
    xl, xr, y0 = 20, 20 + colw + 70, 14
    for x, head, rows, fill in ((xl, left[0], rows_l, "#fff6c8"), (xr, right[0], rows_r, "#e4f0ff")):
        pen.rect(x, y0, colw, h, INK, 2.1, fill)
        pen.text(x + colw / 2, y0 + 28, head, 28, BLUE, "middle", TITLE, 700)
        pen.line(x + 30, y0 + 48, x + colw - 30, y0 + 48 + pen.j(1), ORANGE, 1.8, double=False)
        y = y0 + 68
        for r in rows:
            pen.arrow(x + 18, y + 8, x + 34, y + 8, ORANGE, 1.6, head=6)
            for i, line in enumerate(r):
                pen.text(x + 42, y + 8 + i * lh, line, 17, INK, "start")
            y += len(r) * lh + 10
    cx = xl + colw + 35
    pen.ellipse(cx, y0 + h / 2, 22, 20, ORANGE, 2, "#fff")
    pen.text(cx, y0 + h / 2 + 1, "vs", 22, ORANGE, "middle", TITLE, 700)
    return svg_wrap(pen, int(xr + colw + 24), int(y0 + h + 14), spec.get("caption"), spec.get("title"))


RENDER = {"graph": render_graph, "tree": render_graph, "flow": render_flow, "steps": render_flow,
          "cells": render_cells, "array": render_cells, "queue": render_cells, "stack": render_cells,
          "compare": render_compare}


def render(text, seed=7):
    spec = parse(text)
    kind = spec["type"].lower()
    if kind not in RENDER:
        raise DiagramError("unknown type %r: use graph, flow, cells or compare" % kind)
    if kind == "stack" and "direction" not in spec:
        spec["direction"] = "stack"
    return RENDER[kind](spec, seed)
