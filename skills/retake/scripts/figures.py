"""Figures for a test or its key: polar graphs, the x-y plane (graphs, points, vectors, complex numbers), normal curves, rows and tables.

A graph is drawn from its equation, the same text the checker reads. See references/test-format.md.
"""
import math
import re

from reportlab.lib import colors
from reportlab.platypus import Flowable, Table, TableStyle

import mathread as M
from mathread import MathError, World, chain, letters, parse
from typeset import BLUE, GRAY, GREEN, INK, PALE, RUST, Text, draw_box, glyphs, math_box, style

SHADE = colors.HexColor('#cfdcec')
GRID, RING = colors.HexColor('#dbe2e9'), colors.HexColor('#c3ccd6')
AXIS = colors.HexColor('#7d8a98')
NAMED = {'red': colors.HexColor('#c0392b'), 'blue': colors.HexColor('#1f4e8c'), 'green': GREEN, 'gray': GRAY, 'black': INK,
         'orange': RUST}
ORDER = ['red', 'blue', 'green', 'orange']


def number(v, world):
    return M.real(M.value(str(v), world))


def color_of(thing, k=0):
    name = thing.get('color') if isinstance(thing, dict) else None
    if name and name not in NAMED:
        raise MathError(f'"{name}" is not a color here (use {", ".join(NAMED)})')
    return NAMED[name or ORDER[k % len(ORDER)]]


def label(text, size):
    """The words on a figure. Math in them is between $ and $, or is all of it, like z_{1}."""
    text = re.sub(r'(?<!\w)-(?=\d)', '−', str(text))
    return Text(f'${text}$' if re.search('[_^√]', text) and '$' not in text else text, style('Sans-Bold', size, size + 2))


def branches(curve, degrees, lo, hi, steps, polar):
    """The points of a graph, in pieces, so that a gap is not drawn as a line."""
    text = curve if isinstance(curve, str) else curve['of']
    xs, ops = chain(parse(text))
    if ops != ['=']:
        raise MathError(f'"{text}" is not the equation of a graph')
    var, dep = ('θ', 'r') if polar else ('x', 'y')
    direct = xs[0].tag == 'atom' and xs[0].args[0] == dep and dep not in letters(xs[1])
    if xs[0].tag == 'atom' and xs[0].args[0] == var and not letters(xs[1]):
        c = number(M.show(xs[1]), World(degrees=degrees))           # x = 3 or θ = 60°
        return [[(-1e3, c), (1e3, c)]] if polar else [[(c, -1e3), (c, 1e3)]]
    pieces, now = [], []
    for k in range(steps + 1):
        t = lo + (hi - lo) * k / steps
        w = World({var: t}, degrees)
        try:
            if direct:
                v = M.real(M.evaluate(xs[1], w))
            else:                                                   # r sin θ = 3: find r, as long as it appears once
                f = []
                for r in (0., 1., 2.):
                    w.values[dep] = r
                    f.append(M.real(M.evaluate(xs[0], w)) - M.real(M.evaluate(xs[1], w)))
                if abs(f[2] - 2 * f[1] + f[0]) > 1e-9 * max(map(abs, f)):
                    raise MathError(f'can\'t draw "{text}": write it as {dep} = ...')
                if abs(f[1] - f[0]) < 1e-9:
                    raise ZeroDivisionError
                v = -f[0] / (f[1] - f[0])
        except MathError as err:
            if 'can\'t draw' in str(err):
                raise
            v = None
        except (ValueError, ZeroDivisionError, OverflowError):
            v = None
        if v is None or abs(v) > 1e3 or (now and abs(v - now[-1][0 if polar else 1]) > 25):
            if now:
                pieces.append(now)
            now = []
        if v is not None and abs(v) <= 1e3:
            now.append((v, t) if polar else (t, v))
    return pieces + ([now] if now else [])


class Drawing(Flowable):
    def name_point(self, x, y, p):
        """The label of a point, above and to the right of it, or on the "side" that is asked for."""
        text, side = label(p.get('label', ''), 8.4), p.get('side', 'right')
        wide = text.natural_width()
        if side not in ('right', 'left', 'below', 'above'):
            raise MathError(f'the "side" of a point is right, left, above or below, not "{side}"')
        dx, dy = {'right': (4, 3.2), 'left': (-wide - 4, 3.2), 'below': (-wide / 2, -11), 'above': (-wide / 2, 5)}[side]
        text.on_one_line(self.canv, x + dx, y + dy)

    def heading(self):
        if self.f.get('title'):
            text = label(self.f['title'], 9.5)
            text.on_one_line(self.canv, (self.width - text.natural_width()) / 2, self.height - 10)

    def wrap(self, *_):
        return self.width, self.height

    def path(self, points):
        p = self.canv.beginPath()
        p.moveTo(*points[0])
        for q in points[1:]:
            p.lineTo(*q)
        self.canv.drawPath(p, stroke=1, fill=0)

    def words(self, x, y, text, font='Sans-Bold', size=8.4, color=INK, center=False):
        self.canv.setFont(font, size)
        self.canv.setFillColor(color)
        (self.canv.drawCentredString if center else self.canv.drawString)(x, y, text)


class Polar(Drawing):
    """A polar grid with rings, angle labels, graphs and points."""

    def __init__(self, f, degrees):
        Flowable.__init__(self)
        self.f, self.degrees = f, degrees
        self.labels = f.get('labels', f.get('size', 170) >= 130)
        self.size, self.rings, self.unit = f.get('size', 170), f.get('rings', 5), f.get('unit', 1)
        self.pad = 20 if self.labels else 5
        self.width = self.size + 2 * self.pad
        self.height = self.width + (14 if f.get('title') else 0)

    def draw(self):
        c, R = self.canv, self.size / 2
        cx = cy = self.pad + R
        g = R / self.rings
        full = 360 if self.degrees else 2 * math.pi
        at = lambda r, t: (cx + r * math.cos(t), cy + r * math.sin(t))
        angles = sorted(set(range(0, 360, 30)) | set(range(0, 360, 45)))
        c.saveState()
        c.setLineWidth(.45)
        c.setStrokeColor(GRID)
        for a in angles:
            c.line(cx, cy, *at(R, math.radians(a)))
        c.setStrokeColor(RING)
        c.setLineWidth(.6)
        for k in range(1, self.rings + 1):
            c.circle(cx, cy, k * g)
        c.setStrokeColor(AXIS)
        c.setLineWidth(.8)
        c.line(cx - R, cy, cx + R, cy)
        c.line(cx, cy - R, cx, cy + R)
        if self.labels:
            for a in angles:
                x, y = at(R + 10.5, math.radians(a))
                self.words(x, y - 2.3, f'{a}°' if self.degrees else pi_name(a), 'Sans', 6.3, GRAY, True)
            for k in range(1, self.rings + 1):
                self.words(cx + k * g - 3.4, cy - 7.4, f'{k * self.unit:g}', 'Sans', 5.8, GRAY, True)
        c.saveState()
        clip = c.beginPath()
        clip.circle(cx, cy, R + .6)
        c.clipPath(clip, stroke=0, fill=0)
        c.setLineJoin(1)
        for k, cv in enumerate(self.f.get('curves', [])):
            c.setStrokeColor(color_of(cv, k))
            c.setLineWidth(1.6)
            turns = cv.get('turns', 1) if isinstance(cv, dict) else 1
            for piece in branches(cv, self.degrees, 0, full * turns, int(1080 * turns), True):
                rad = [(r * g / self.unit, math.radians(t) if self.degrees else t) for r, t in piece]
                self.path([at(r, t) for r, t in rad])
        c.restoreState()
        w = World(degrees=self.degrees)
        for p in self.f.get('points', []):
            r, t = (number(v, w) for v in p['at'])
            x, y = at(r * g / self.unit, math.radians(t) if self.degrees else t)
            c.setFillColor(color_of(p, 1))
            c.circle(x, y, 2.4, stroke=0, fill=1)
            self.name_point(x, y, p)
        self.heading()
        c.restoreState()


def pi_name(a):
    """30 -> π/6"""
    g = math.gcd(a, 180)
    top, low = a // g, 180 // g
    return '0' if not a else ('' if top == 1 else str(top)) + 'π' + ('' if low == 1 else f'/{low}')


class Plane(Drawing):
    """The x-y plane with graphs, points and arrows. With "complex" the axes are named Re and Im."""

    def __init__(self, f, degrees):
        Flowable.__init__(self)
        self.f, self.degrees = f, degrees
        (self.x0, self.x1), (self.y0, self.y1) = f.get('x', [-6, 6]), f.get('y', [-6, 6])
        self.loose = f.get('size')                                  # [width, height]: x and y are stretched to fit, with no squares
        if not (self.x0 < self.x1 and self.y0 < self.y1) or not self.loose and (self.x1 - self.x0 > 60 or self.y1 - self.y0 > 60):
            raise MathError('the x and y ranges of a plane go from low to high, at most 60 apart (or give it a "size", like [220, 130])')
        self.cell = f.get('cell', min(17, 230 / (self.x1 - self.x0), 200 / (self.y1 - self.y0)))
        self.across = self.loose[0] / (self.x1 - self.x0) if self.loose else self.cell
        self.up = self.loose[1] / (self.y1 - self.y0) if self.loose else self.cell
        self.pad = 13
        self.width = (self.x1 - self.x0) * self.across + 2 * self.pad
        self.height = (self.y1 - self.y0) * self.up + 2 * self.pad + (14 if f.get('title') else 0)

    def at(self, x, y):
        return self.pad + (x - self.x0) * self.across, self.pad + (y - self.y0) * self.up

    @staticmethod
    def every(one):
        """Label every 1, 2, 5, 10, 20, ... so that the numbers don't touch, when a step of 1 is this wide."""
        return next(k * 10 ** p for p in range(9) for k in (1, 2, 5) if k * 10 ** p * one >= 15)

    def draw(self):
        c, f = self.canv, self.f
        c.saveState()
        if f.get('grid', not self.loose):
            c.setStrokeColor(GRID)
            c.setLineWidth(.5)
            for x in range(math.ceil(self.x0), math.floor(self.x1) + 1):
                c.line(*self.at(x, self.y0), *self.at(x, self.y1))
            for y in range(math.ceil(self.y0), math.floor(self.y1) + 1):
                c.line(*self.at(self.x0, y), *self.at(self.x1, y))
        if f.get('axes', True):
            c.setStrokeColor(AXIS)
            c.setLineWidth(.9)
            across, up = ('Re', 'Im') if f.get('complex') else f.get('names', ('x', 'y'))
            look = 'Sans-Bold' if f.get('complex') else 'Body-Italic'
            if self.y0 <= 0 <= self.y1:
                c.line(*self.at(self.x0, 0), *self.at(self.x1, 0))
                x, y = self.at(self.x1, 0)
                self.words(x + 2.5, y - 2.5, across, look, 7.5 if f.get('complex') else 9.5, GRAY)
            if self.x0 <= 0 <= self.x1:
                c.line(*self.at(0, self.y0), *self.at(0, self.y1))
                x, y = self.at(0, self.y1)
                self.words(x + 2, y + 3.5, up, look, 7.5 if f.get('complex') else 9.5, GRAY)
            if f.get('numbers', self.loose or self.cell >= 9):
                every, tall = (self.every(self.across), self.every(self.up)) if self.loose else (1 if self.cell >= 15 else 2 if self.cell >= 9 else 5,) * 2
                for x in range(math.ceil(self.x0), math.floor(self.x1) + 1):
                    if x and x % every == 0 and self.y0 <= 0 <= self.y1:
                        px, py = self.at(x, 0)
                        self.words(px, py - 7.6, str(x).replace('-', '−'), 'Sans', 5.6, GRAY, True)
                for y in range(math.ceil(self.y0), math.floor(self.y1) + 1):
                    if y and y % tall == 0 and self.x0 <= 0 <= self.x1:
                        px, py = self.at(0, y)
                        c.setFont('Sans', 5.6)
                        c.setFillColor(GRAY)
                        c.drawRightString(px - 2.6, py - 2, str(y).replace('-', '−'))
        c.saveState()
        clip = c.beginPath()
        clip.rect(*self.at(self.x0, self.y0), (self.x1 - self.x0) * self.across, (self.y1 - self.y0) * self.up)
        c.clipPath(clip, stroke=0, fill=0)
        c.setLineJoin(1)
        w = World(degrees=self.degrees)
        for k, cv in enumerate(f.get('curves', [])):
            c.setStrokeColor(color_of(cv, k))
            c.setLineWidth(1.6)
            low, high = (cv.get(k, v) if isinstance(cv, dict) else v for k, v in (('from', self.x0), ('to', self.x1)))
            for piece in branches(cv, self.degrees, number(low, w), number(high, w), 1200, False):
                self.path([self.at(x, y) for x, y in piece])
        c.restoreState()
        for k, a in enumerate(f.get('arrows', [])):
            self.arrow(a, color_of(a, k + 1))
        for p in f.get('points', []):
            x, y = self.at(*(number(v, w) for v in p['at']))
            c.setFillColor(color_of(p, 1))
            c.circle(x, y, 2.3, stroke=0, fill=1)
            self.name_point(x, y, p)
        self.heading()
        c.restoreState()

    def arrow(self, a, col):
        c, w = self.canv, World(degrees=self.degrees)
        sx, sy = (number(v, w) for v in a.get('from', [0, 0]))
        dx, dy = (number(v, w) for v in a['vec'])
        (x0, y0), (x1, y1) = self.at(sx, sy), self.at(sx + dx, sy + dy)
        long = math.hypot(x1 - x0, y1 - y0)
        if long < 1:
            return
        ux, uy, head = (x1 - x0) / long, (y1 - y0) / long, 7.5
        c.setStrokeColor(col)
        c.setFillColor(col)
        c.setLineWidth(1.6)
        if a.get('dashed'):
            c.setDash(4, 2.5)
        c.line(x0, y0, x1 - ux * head * .8, y1 - uy * head * .8)
        c.setDash()
        p = c.beginPath()
        p.moveTo(x1, y1)
        p.lineTo(x1 - ux * head - uy * head * .38, y1 - uy * head + ux * head * .38)
        p.lineTo(x1 - ux * head + uy * head * .38, y1 - uy * head - ux * head * .38)
        p.close()
        c.drawPath(p, stroke=0, fill=1)
        name = str(a.get('label') or '').replace('$', '')
        if name:
            side = -1 if a.get('side') == 'right' else 1
            try:
                box = math_box(name, 10.5)
            except MathError:                                       # a word, like wind
                box = glyphs(name, 'Body', 10)
            half = box.w / 2
            off = 6 + abs(uy) * half + abs(ux) * 3.5                # a long name needs more room beside a steep arrow
            tx, ty = (x0 + x1) / 2 - uy * off * side, (y0 + y1) / 2 + ux * off * side
            c.setFillColor(colors.white)
            c.rect(tx - half - 1, ty - 4.5, 2 * half + 2, 10, stroke=0, fill=1)
            draw_box(self.canv, box, tx - half, ty - 3, col)


class Row(Drawing):
    """Figures side by side, going to a new line when the page is full."""

    def __init__(self, figures, gap, width):
        Flowable.__init__(self)
        self.lines, line, used = [], [], 0
        for f in figures:
            w, h = f.wrap(width, 1000)
            if line and used + gap + w > width:
                self.lines.append(line)
                line, used = [], 0
            used += w + (gap if line else 0)
            line.append((f, w, h))
        self.lines.append(line)
        self.gap = gap
        self.width = max(sum(w for _, w, _ in ln) + gap * (len(ln) - 1) for ln in self.lines)
        self.height = sum(max(h for _, _, h in ln) for ln in self.lines) + 8 * (len(self.lines) - 1)

    def draw(self):
        y = self.height
        for ln in self.lines:
            tall = max(h for _, _, h in ln)
            y -= tall
            x = 0
            for f, w, h in ln:
                f.drawOn(self.canv, x, y + tall - h)
                x += w + self.gap
            y -= 8


class Normal(Drawing):
    """A bell curve with a part of it shaded: "shade": "X < 87"."""

    def __init__(self, f, degrees):
        Flowable.__init__(self)
        self.f, self.width = f, f.get('size', 220)
        self.tall, self.under = self.width * .34, 26
        self.height = self.tall + self.under + 4 + (14 if f.get('title') else 0)
        w = World(degrees=degrees)
        self.mean, self.sd = number(f.get('mean', 0), w), number(f.get('sd', 1), w)
        if self.sd <= 0:
            raise MathError('a normal curve needs an "sd" above 0')
        self.parts, self.edges = [], []
        shade = f.get('shade', [])
        for text in shade if isinstance(shade, list) else [shade]:
            xs, ops = chain(parse(text))
            at = [k for k, x in enumerate(xs) if x.tag == 'atom' and x.args[0] in 'XxZz']
            if len(at) != 1 or not ops or any(op not in '<>≤≥' for op in ops) or len(xs) == 3 and (at != [1] or (ops[0] in '<≤') != (ops[1] in '<≤')):
                raise MathError(f'write "shade" like "X < 87" or "60 < X < 70", not "{text}"')
            lo, hi = -math.inf, math.inf
            for k, x in enumerate(xs):
                if k != at[0]:
                    v = M.real(M.evaluate(x, w))
                    below = (ops[0 if k < at[0] else -1] in '<≤') == (k < at[0])       # is v below X?
                    lo, hi = (max(lo, v), hi) if below else (lo, min(hi, v))
                    self.edges.append((v, M.show(x)))
            self.parts.append((lo, hi))

    def draw(self):
        c, side = self.canv, 3.6
        X = lambda v: (max(-side, min(side, (v - self.mean) / self.sd)) + side) / (2 * side) * self.width
        Y = lambda v: self.under + self.tall * math.exp(-((v - self.mean) / self.sd) ** 2 / 2)
        points = lambda lo, hi: [(X(v), Y(v)) for v in (lo + (hi - lo) * k / 120 for k in range(121))]
        first, last = self.mean - side * self.sd, self.mean + side * self.sd
        c.saveState()
        c.setLineJoin(1)
        for lo, hi in self.parts:
            lo, hi = max(lo, first), min(hi, last)
            if lo < hi:
                p = c.beginPath()
                p.moveTo(X(lo), self.under)
                for q in points(lo, hi):
                    p.lineTo(*q)
                p.lineTo(X(hi), self.under)
                p.close()
                c.setFillColor(SHADE)
                c.drawPath(p, stroke=0, fill=1)
        c.setStrokeColor(NAMED['blue'])
        c.setLineWidth(1.5)
        self.path(points(first, last))
        c.setStrokeColor(AXIS)
        c.setLineWidth(.8)
        c.line(0, self.under, self.width, self.under)
        for k in range(-3, 4):
            v = self.mean + k * self.sd
            c.line(X(v), self.under - 2.5, X(v), self.under)
            self.words(X(v), self.under - 10.5, f'{v:.6g}'.replace('-', '−'), 'Sans', 6.5, GRAY, True)
        c.setStrokeColor(RUST)
        for v, name in self.edges:
            if first < v < last:
                c.line(X(v), self.under, X(v), Y(v))
                self.words(X(v), self.under - 21, name.replace('-', '−'), size=8, color=RUST, center=True)
        if self.f.get('area') and self.parts:                       # how big the shaded part is, beside the curve
            lo, hi = self.parts[0]
            lo, hi = max(lo, first), min(hi, last)
            mid = (lo + hi) / 2
            if hi - lo > 1.6 * self.sd:                             # inside, as close to the tall middle as it fits
                mid = min(max(self.mean, lo + .7 * self.sd), hi - .7 * self.sd)
            text = str(self.f['area'])
            if hi - lo > 1.6 * self.sd and Y(mid) - self.under > 24:
                self.words(X(mid), self.under + 9, text, size=8.6, color=NAMED['blue'], center=True)
            else:
                side_x = min(self.width - 18, X(mid) + 12) if mid > self.mean else max(18, X(mid) - 12)
                self.words(side_x, Y(mid) + 12, text, size=8.6, color=NAMED['blue'], center=True)
        self.heading()
        c.restoreState()


def table(f):
    """Rows of cells. With "header": false the first row is a row like the others, as in the lines of someone's work."""
    look, header = style('Body', 9.4, 12.5), f.get('header', True)
    rows = [[Text(str(x), look, center=header) for x in r] for r in f['rows']]
    if header:
        wide = [max(t.natural_width() for r in rows for t in r) + 14] * len(rows[0])
    else:
        wide = [max(t.natural_width() for t in col) + 14 for col in zip(*rows)]
    t = Table(rows, colWidths=[max(30, w) for w in wide], hAlign='LEFT')
    t.setStyle(TableStyle([('GRID', (0, 0), (-1, -1), .6, GRAY), *([('BACKGROUND', (0, 0), (-1, 0), PALE)] if header else []),
                           ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('TOPPADDING', (0, 0), (-1, -1), 3),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('LEFTPADDING', (0, 0), (-1, -1), 3 if header else 7),
                           ('RIGHTPADDING', (0, 0), (-1, -1), 3)]))
    return t


class Venn(Drawing):
    """Two circles that overlap: {"type": "venn", "names": ["Sport", "Music"], "only": ["12", "8"], "both": "6", "neither": "14"}"""

    def __init__(self, f):
        Flowable.__init__(self)
        if len(f.get('names', [])) != 2:
            raise MathError('a venn figure needs two "names"')
        self.f, self.width, self.height = f, f.get('size', 210), f.get('size', 210) * .62

    def draw(self):
        c, f, w, h = self.canv, self.f, self.width, self.height
        r, y = h * .36, h * .47
        left, right = w / 2 - r * .62, w / 2 + r * .62
        c.saveState()
        c.setFillColor(SHADE)
        for one, other in ((left, right), (right, left)) if f.get('shade', 'both') == 'either' else ():
            c.circle(one, y, r, stroke=0, fill=1)
        if f.get('shade', 'both') == 'both':
            c.saveState()
            clip = c.beginPath()
            clip.circle(left, y, r)
            c.clipPath(clip, stroke=0, fill=0)
            c.circle(right, y, r, stroke=0, fill=1)
            c.restoreState()
        c.setStrokeColor(GRAY)
        c.setLineWidth(.8)
        c.rect(.5, .5, w - 1, h - 1)
        c.setLineWidth(1.4)
        for x, name, col in ((left, f['names'][0], 'blue'), (right, f['names'][1], 'green')):
            c.setStrokeColor(NAMED[col])
            c.circle(x, y, r)
            self.words(x + (-1 if x == left else 1) * r * .45, y + r + 4, str(name), color=NAMED[col], center=True)
        only = [str(v) for v in f.get('only', ['', ''])]
        for x, text in ((left - r * .5, only[0]), (right + r * .5, only[1]), (w / 2, str(f.get('both', ''))), (w - 16, str(f.get('neither', '')))):
            self.words(x, y - 3 if x != w - 16 else 7, text, 'Sans', 9.5, center=True)
        c.restoreState()


def make(f, degrees, width=492):
    kind = f.get('type')
    if kind == 'polar':
        return Polar(f, degrees)
    if kind == 'plane':
        return Plane(f, degrees)
    if kind == 'normal':
        return Normal(f, degrees)
    if kind == 'table':
        return table(f)
    if kind == 'venn':
        return Venn(f)
    if kind == 'row':
        gap, per_line = f.get('gap', 14), min(len(f['figures']), f.get('per_line', 4))
        room = (width - gap * (per_line - 1)) / per_line
        fitted = []
        for x in f['figures']:                                      # small enough that per_line of them fit across the page
            if x.get('type') == 'polar' and 'size' not in x:
                x = dict(x, size=min(170, room - (40 if room >= 170 else 10)))
            if x.get('type') == 'plane' and 'cell' not in x:
                x = dict(x, cell=min(17, (room - 26) / (x['x'][1] - x['x'][0])))
            fitted.append(make(x, degrees, width))
        return Row(fitted, gap, width)
    raise MathError(f'"{kind}" is not a figure (use polar, plane, normal, venn, row or table)')
