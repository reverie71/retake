"""Draws math and text on a PDF page: fractions, roots, exponents, subscripts, tall brackets, and lines of text with math in them.

The math is read by mathread.py, so what is drawn is exactly what was checked.
"""
import functools
import re
from pathlib import Path

from PIL import ImageFont
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable

from mathread import FUNCTIONS, NUMBER, Expr, MathError, parse, unwrap

INK = colors.HexColor('#182536')
BLUE = colors.HexColor('#315b79')
GRAY = colors.HexColor('#6a7480')
SOFT = colors.HexColor('#55606b')
LINE = colors.HexColor('#d6dfe7')
PALE = colors.HexColor('#eef3f7')
RUST = colors.HexColor('#ae543f')
GREEN = colors.HexColor('#2f7a57')

FONT_FOLDER = Path(__file__).resolve().parent / 'fonts'
FONTS = {'Body': 'DejaVuSerif.ttf', 'Body-Bold': 'DejaVuSerif-Bold.ttf', 'Body-Italic': 'DejaVuSerif-Italic.ttf',
         'Sans': 'DejaVuSans.ttf', 'Sans-Bold': 'DejaVuSans-Bold.ttf'}
for _name, _file in FONTS.items():
    if _name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(_name, str(FONT_FOLDER / _file)))

AXIS, RULE = .3, .05                    # height of a fraction bar above the line of text, and its thickness, in font sizes
SMALL = .7                              # size of an exponent


def style(font, size, leading, color=INK):
    return ParagraphStyle(f'{font}{size}{leading}{color.hexval()}', fontName=font, fontSize=size, leading=leading, textColor=color)


# ---------------------------------------------------------------- glyphs
@functools.lru_cache(maxsize=None)
def _pil(font):
    return ImageFont.truetype(str(FONT_FOLDER / FONTS[font]), 1000)


@functools.lru_cache(maxsize=None)
def _extent(font, ch):
    """How far one letter reaches above and below the line, in font sizes."""
    x0, y0, x1, y1 = _pil(font).getbbox(ch, anchor='ls')
    return (0., 0.) if x1 <= x0 else (max(0., -y0 / 1000.), max(0., y1 / 1000.))


def has(font, ch):
    return ord(ch) in pdfmetrics.getFont(font).face.charToGlyph


class Box:
    """Something drawn: its width, height above the line, depth below it, and the marks that make it up."""

    def __init__(self, w=0., h=0., d=0.):
        self.w, self.h, self.d, self.items = w, h, d, []

    def add(self, other, dx, dy=0.):
        for it in other.items:
            kind = it[0]
            if kind == 'text':
                self.items.append(('text', it[1] + dx, it[2] + dy) + it[3:])
            elif kind == 'bar':
                self.items.append(('bar', it[1] + dx, it[2] + dy, it[3], it[4]))
            else:
                self.items.append((kind, [(x + dx, y + dy) for x, y in it[1]], it[2]))
        self.h = max(self.h, other.h + dy)
        self.d = max(self.d, other.d - dy)


def glyphs(text, font, size):
    if not all(has(font, ch) for ch in text):
        font = 'Sans'
    box = Box(pdfmetrics.stringWidth(text, font, size))
    for ch in text:
        h, d = _extent(font, ch)
        box.h, box.d = max(box.h, h * size), max(box.d, d * size)
    box.items.append(('text', 0., 0., text, font, size))
    return box


def beside(*boxes):
    out = Box()
    for b in boxes:
        if isinstance(b, (int, float)):
            out.w += b
        else:
            out.add(b, out.w)
            out.w += b.w
    return out


# ---------------------------------------------------------------- math
def fraction(top, bottom, size):
    axis, bar, gap = AXIS * size, RULE * size, .16 * size
    w = max(top.w, bottom.w) + .16 * size
    out = Box(w + .2 * size)
    left = .1 * size
    out.add(top, left + (w - top.w) / 2, axis + bar / 2 + gap + top.d)
    out.add(bottom, left + (w - bottom.w) / 2, axis - bar / 2 - gap - bottom.h)
    out.items.append(('bar', left, axis - bar / 2, w, bar))
    return out


def root(body, size, index=None):
    bar = RULE * size
    top, low = body.h + .14 * size + bar, -(body.d + .1 * size)
    tall = top - low
    w = .36 * size + .12 * tall
    out = Box(w + body.w + .14 * size, top, -low)
    out.items += [('line', [(0., low + .42 * tall), (.24 * w, low + .5 * tall)], .9 * bar),
                  ('line', [(.24 * w, low + .5 * tall), (.52 * w, low)], 2 * bar),
                  ('line', [(.52 * w, low), (w, top - bar / 2)], .9 * bar),
                  ('bar', w, top - bar, body.w + .14 * size, bar)]
    out.add(body, w + .06 * size)
    if index:
        small = glyphs(str(index), 'Body', size * .55)
        shift = max(0., small.w - .3 * w)
        moved = Box()
        moved.add(small, 0., low + .6 * tall)
        moved.add(out, shift)
        moved.w = out.w + shift
        return moved
    return out


def bracket(ch, body, size):
    """A bracket as tall as what it holds."""
    axis = AXIS * size
    half = max(body.h - axis, body.d + axis) + .06 * size
    if ch in '⟨⟩' or 2 * half <= 1.35 * size:
        return glyphs(ch, 'Body', size)
    top, low = axis + half, axis - half
    tall = top - low
    thick = .06 * size
    if ch == '|':
        out = Box(.34 * size, top, -low)
        out.items.append(('bar', .14 * size, low, .055 * size, tall))
        return out
    w = min(.26 * size + .06 * tall, .6 * size)
    out = Box(w, top, -low)
    if ch in '()':
        near, far = .1 * size, w - .06 * size
        steps = [k / 24 for k in range(25)]
        # one side of the stroke, then back along the other: thick in the middle and thin at the ends
        curve = [(near + (far - near) * (2 * t - 1) ** 2, top - tall * t) for t in steps]
        inner = [(x + thick * (1.1 - abs(2 * t - 1)) + .012 * size, y) for (x, y), t in zip(curve, steps)]
        shape = curve + inner[::-1]
        if ch == ')':
            shape = [(w - x, y) for x, y in shape]
        out.items.append(('fill', shape, 0))
    else:
        x = .12 * size if ch == '[' else w - .12 * size - thick
        arm = w - .2 * size
        left = x if ch == '[' else x + thick - arm
        out.items += [('bar', x, low, thick, tall), ('bar', left, top - thick, arm, thick), ('bar', left, low, arm, thick)]
    return out


def _is_function(e):
    if e.tag in ('sub', 'pow'):
        e = e.args[0]
    return e.tag == 'atom' and e.args[0] in FUNCTIONS


def _ends_plain(e):
    """Does this end in a letter or number, so a function name after it needs a little space?"""
    return e.tag != 'binary'


def build(e, size, small=False):
    """The box for one piece of math."""
    t, a = e.tag, e.args
    if t == 'atom':
        name = a[0]
        if NUMBER.fullmatch(name) or name in FUNCTIONS or not (name.isalpha() or name in 'θαβφ') or name == 'π':
            return glyphs(name, 'Body', size)
        return glyphs(name, 'Body-Italic', size)
    if t == 'deg':
        return beside(build(a[0], size, small), glyphs('°', 'Body', size))
    if t == 'root':
        return root(build(unwrap(a[1]), size, small), size, a[0] if a[0] != 2 else None)
    if t == 'group':
        inside = build(a[1], size, small)
        return beside(bracket(a[0], inside, size), inside, bracket(a[2], inside, size))
    if t in ('pow', 'sub'):
        base = build(a[0], size, small)
        inner = unwrap(a[1]) if a[1].tag == 'group' else a[1]
        if inner.tag == 'frac' and t == 'pow':                      # x^{3/2} is easier to read with a slash
            script = beside(build(inner.args[0], size * SMALL, True), glyphs('/', 'Body', size * SMALL),
                            build(inner.args[1], size * SMALL, True))
        else:
            script = build(inner, size * SMALL, True)
        out = Box()
        out.add(base, 0.)
        x = base.w + .04 * size
        out.add(script, x, max(.4 * size, base.h - .32 * size) if t == 'pow' else -max(.18 * size, script.h - .42 * size))
        out.w = x + script.w + .03 * size
        return out
    if t == 'frac':
        top, bottom = a
        if top.tag == 'unary' and top.args[0] == '-':               # -1/2 has its minus in front of the bar
            return beside(glyphs('−', 'Body', size), build(Expr('frac', top.args[1], bottom), size, small))
        inner = size * (.86 if small else 1)
        return fraction(build(unwrap(top), inner, small), build(unwrap(bottom), inner, small), size)
    if t == 'unary':
        return beside(glyphs({'-': '−'}.get(a[0], a[0]), 'Body', size), build(a[1], size, small))
    if t == 'binary':
        gap = (.1 if small else .24) * size
        return beside(build(a[1], size, small), gap, glyphs({'-': '−'}.get(a[0], a[0]), 'Body', size), gap, build(a[2], size, small))
    if t == 'join':
        left, right = a
        last = left
        while last.tag == 'join':
            last = last.args[1]
        first = right
        while first.tag in ('join', 'unary') and isinstance(first.args[0], Expr):
            first = first.args[0]
        gap = 0.
        if _is_function(last if last.tag != 'unary' else last.args[1]):
            gap = 0. if first.tag == 'group' else .16 * size        # sin x, but sin(2x)
        elif _is_function(first):
            gap = .16 * size                                        # 3 log x
        return beside(build(left, size, small), gap, build(right, size, small))
    if t == 'list':
        out = []
        for k, x in enumerate(a):
            out += ([glyphs(',', 'Body', size), .3 * size] if k else []) + [build(x, size, small)]
        return beside(*out)
    raise MathError(f'can\'t draw {t}')


@functools.lru_cache(maxsize=4000)
def math_box(text, size):
    s = text.strip()
    if s[:1] in ('=', '≈', '<', '>', '≤', '≥'):                      # a line that goes on from the one above it
        return beside(glyphs(s[0], 'Body', size), .24 * size, build(parse(s[1:]), size))
    return build(parse(s), size)


def draw_box(c, box, x, y, color):
    c.saveState()
    c.setFillColor(color)
    c.setStrokeColor(color)
    c.setLineCap(1)
    c.setLineJoin(1)
    for it in box.items:
        if it[0] == 'text':
            c.setFont(it[4], it[5])
            c.drawString(x + it[1], y + it[2], it[3])
        elif it[0] == 'bar':
            c.rect(x + it[1], y + it[2], it[3], it[4], stroke=0, fill=1)
        elif it[0] == 'line':
            (x0, y0), (x1, y1) = it[1]
            c.setLineWidth(it[2])
            c.line(x + x0, y + y0, x + x1, y + y1)
        else:
            p = c.beginPath()
            p.moveTo(x + it[1][0][0], y + it[1][0][1])
            for px, py in it[1][1:]:
                p.lineTo(x + px, y + py)
            p.close()
            c.drawPath(p, stroke=0, fill=1)
    c.restoreState()


# ---------------------------------------------------------------- text with math in it
SHRUNK = []                                                         # math that was too wide and had to be made smaller


def line_up(items):
    """Puts the first lines of texts that sit side by side on the same line. items: (Text, its width)"""
    downs = [t.first_line(w) for t, w in items]
    for (t, _), down in zip(items, downs):
        t.drop += max(downs) - down


class Text(Flowable):
    """A paragraph. $...$ is math, **...** is bold, and \\$ is a dollar sign."""

    def __init__(self, text, look, math_size=None, center=False):
        Flowable.__init__(self)
        self.look, self.center = look, center
        self.math_size = math_size or look.fontSize + .4
        self.tokens = self._split(text.replace('\\$', '¤'))
        self.lines, self.drop = [], 0.                              # drop: extra room above, to line up with a taller neighbor

    def _split(self, text):
        look, out, bold = self.look, [], False
        pieces = re.split(r'(\$[^$]*\$|\*\*)', text)
        if '$' in ''.join(p for p in pieces if not (len(p) > 1 and p[0] == p[-1] == '$')):
            raise MathError(f'a $ is not closed in: {text}')
        for piece in pieces:
            if piece == '**':
                bold = not bold
            elif len(piece) > 1 and piece[0] == piece[-1] == '$':
                box = math_box(piece[1:-1], self.math_size)
                out.append(dict(math=piece[1:-1], box=box, w=box.w, h=box.h, d=box.d, space=False))
            else:
                for word in re.findall(r'\s+|\S+', piece):
                    word = word.replace('¤', '$')
                    font = look.fontName
                    if bold and not font.endswith('Bold'):
                        font += '-Bold'
                    if not all(has(font, ch) for ch in word if not ch.isspace()):
                        font = 'Sans'
                    if word.isspace():
                        word = ' '
                    out.append(dict(text=word, font=font, w=pdfmetrics.stringWidth(word, font, look.fontSize),
                                    h=look.fontSize * .78, d=look.fontSize * .22, space=word == ' '))
        return out

    def wrap(self, width, height):
        self.width, self.lines, line, used = width, [], [], 0.

        def flush():
            nonlocal line, used
            while line and line[-1]['space']:
                line.pop()
            if line:
                up, down = max(t['h'] for t in line), max(t['d'] for t in line)
                self.lines.append((line, up, max(self.look.leading, up + down + (5 if down > .6 * self.look.fontSize else 3))))
            line, used = [], 0.
        groups = []                                                 # a formula and the comma after it stay together
        for tok in self.tokens:
            if groups and not tok['space'] and not groups[-1][-1]['space']:
                groups[-1].append(tok)
            else:
                groups.append([tok])
        for g in groups:
            w = sum(t['w'] for t in g)
            if line and used + w > width + .01 and not g[0]['space']:
                flush()
            if not line and g[0]['space']:
                continue
            for t in g:
                t['scale'] = 1.
                if w > width and 'box' in t:
                    t['scale'] = max(.5, (width - (w - t['w'])) / t['w'])
                    if t['math'] not in SHRUNK:
                        SHRUNK.append(t['math'])
                line.append(t)
                used += t['w'] * t['scale']
        flush()
        self.height = self.drop + sum(h for _, _, h in self.lines)
        return width, self.height

    def first_line(self, width):
        """How far below the top the first line of text sits."""
        self.wrap(width, 0)
        return self.drop + (self.lines[0][1] if self.lines else 0.)

    def natural_width(self):
        return sum(t['w'] for t in self.tokens)

    def draw(self):
        c, top = self.canv, self.height - self.drop
        for line, up, h in self.lines:
            y = top - up - 1.5
            x = (self.width - sum(t['w'] * t['scale'] for t in line)) / 2 if self.center else 0.
            for t in line:
                if 'box' in t:
                    c.saveState()
                    c.translate(x, y)
                    c.scale(t['scale'], t['scale'])
                    draw_box(c, t['box'], 0, 0, self.look.textColor)
                    c.restoreState()
                else:
                    c.setFillColor(self.look.textColor)
                    c.setFont(t['font'], self.look.fontSize)
                    c.drawString(x, y, t['text'])
                x += t['w'] * t['scale']
            top -= h
