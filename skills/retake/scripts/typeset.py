"""Draws math and text on a PDF page: fractions, roots, exponents, subscripts, tall brackets, and lines of text with math in them.

The math is read by mathread.py, so what is drawn is exactly what was checked. It is set in Computer Modern, the font of LaTeX.
"""
import functools
import re
import unicodedata
from pathlib import Path

from PIL import ImageFont
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable

from mathread import DIFFERENTIAL, FUNCTIONS, NUMBER, RELATIONS, Expr, MathError, is_differential, parse, unwrap

INK = colors.HexColor('#182536')
BLUE = colors.HexColor('#315b79')
GRAY = colors.HexColor('#6a7480')
SOFT = colors.HexColor('#55606b')
LINE = colors.HexColor('#d6dfe7')
PALE = colors.HexColor('#eef3f7')
RUST = colors.HexColor('#ae543f')
GREEN = colors.HexColor('#2f7a57')

FONT_FOLDER = Path(__file__).resolve().parent / 'fonts'
FONTS = {'Body': 'KaTeX_Main-Regular.ttf', 'Body-Bold': 'KaTeX_Main-Bold.ttf', 'Body-Italic': 'KaTeX_Math-Italic.ttf',
         'Size1': 'KaTeX_Size1-Regular.ttf', 'Size2': 'KaTeX_Size2-Regular.ttf', 'Size3': 'KaTeX_Size3-Regular.ttf',
         'Size4': 'KaTeX_Size4-Regular.ttf', 'Serif': 'DejaVuSerif.ttf', 'Serif-Bold': 'DejaVuSerif-Bold.ttf',
         'Sans': 'DejaVuSans.ttf', 'Sans-Bold': 'DejaVuSans-Bold.ttf'}
for _name, _file in FONTS.items():
    if _name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(_name, str(FONT_FOLDER / _file)))

AXIS, RULE = .25, .042                  # height of a fraction bar above the line of text, and its thickness, in font sizes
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


@functools.lru_cache(maxsize=None)
def _lean(ch):
    """How far a slanted letter hangs over the space after it, in font sizes."""
    return max(0., _pil('Body-Italic').getbbox(ch, anchor='ls')[2] / 1000. - pdfmetrics.stringWidth(ch, 'Body-Italic', 1))


def has(font, ch):
    return ord(ch) in pdfmetrics.getFont(font).face.charToGlyph


class Box:
    """Something drawn: its width, height above the line, depth below it, and the marks that make it up."""

    def __init__(self, w=0., h=0., d=0.):
        self.w, self.h, self.d, self.lean, self.items = w, h, d, 0., []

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


def font_for(ch, font):
    """This font, or the next one that has the letter."""
    bold = '-Bold' if font.endswith('Bold') else ''
    return next((f for f in (font, 'Body' + bold, 'Serif' + bold, 'Sans' + bold) if has(f, ch)), 'Sans')


def runs(text, font):
    """The text in pieces that each fit one font: [(piece, font), ...]"""
    out = []
    for ch in text.replace('·', '⋅'):
        f = font if ch == ' ' else font_for(ch, font)
        if out and out[-1][1] == f:
            out[-1][0] += ch
        else:
            out.append([ch, f])
    return out


def glyphs(text, font, size):
    if text == '≠':
        return over(glyphs('=', font, size), glyphs('/', font, size))
    box = Box()
    for piece, f in runs(text, font):
        for ch in piece:
            h, d = _extent(f, ch)
            box.h, box.d = max(box.h, h * size), max(box.d, d * size)
        box.items.append(('text', box.w, 0., piece, f, size))
        box.w += pdfmetrics.stringWidth(piece, f, size)
    return box


def letter(name, size):
    """A letter in math, with room after it so it doesn't run into a bracket."""
    box = glyphs(name, 'Body-Italic', size)
    if has('Body-Italic', name[-1]):
        box.lean = _lean(name[-1]) * size
        box.w += box.lean
    return box


def over(one, two):
    """Two marks on top of each other, centered."""
    out = Box(max(one.w, two.w))
    out.add(one, (out.w - one.w) / 2)
    out.add(two, (out.w - two.w) / 2)
    return out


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


TALL = (('Body', .5), ('Size1', .6), ('Size2', .9), ('Size3', 1.2), ('Size4', 1.5))   # fonts for brackets and roots: half their height


def root(body, size, index=None):
    bar, gap = RULE * size, .13 * size
    top, low = body.h + gap + bar, -(body.d + .03 * size)
    font = next((f for f, half in TALL if 2 * half * size >= top - low), None)
    if font:                                                        # the root sign of the font, moved up or down to meet its bar
        sign = glyphs('√', font, size)
        w, low = sign.w, min(low, top - (sign.h + sign.d))
        out = Box(w + body.w + .06 * size, top, -low)
        out.add(sign, 0., top - sign.h)
        out.items.append(('bar', w - .012 * size, top - bar, body.w + .072 * size, bar))
        out.h, out.d = top, -low
        start = w + .02 * size
    else:
        tall = top - low
        w = .5 * size + .1 * tall
        out = Box(w + body.w + .1 * size, top, -low)
        out.items += [('line', [(0., low + .42 * tall), (.24 * w, low + .5 * tall)], .9 * bar),
                      ('line', [(.24 * w, low + .5 * tall), (.52 * w, low)], 2 * bar),
                      ('line', [(.52 * w, low), (w, top - bar / 2)], .9 * bar),
                      ('bar', w, top - bar, body.w + .1 * size, bar)]
        start = w + .05 * size
    out.add(body, start)
    if index:
        small = glyphs(str(index), 'Body', size * .55)
        shift = max(0., small.w - .3 * w)
        moved = Box()
        moved.add(small, max(0., .3 * w - small.w), low + .6 * (top - low))
        moved.add(out, shift)
        moved.w = out.w + shift
        return moved
    return out


def bracket(ch, body, size):
    """A bracket as tall as what it holds."""
    axis = AXIS * size
    half = max(body.h - axis, body.d + axis)
    if ch == '|':
        half = max(half + .04 * size, .5 * size)
        out = Box(.28 * size, axis + half, half - axis)
        out.items.append(('bar', .118 * size, axis - half, .044 * size, 2 * half))
        return out
    font = next((f for f, tall in TALL if tall * size >= .92 * half), None)
    if font:
        return glyphs(ch, font, size)
    top, low = axis + half, axis - half                             # taller than the font has: drawn
    tall, thick = top - low, .07 * size
    w = .8 * size
    out = Box(w, top, -low)
    if ch in '()':
        near, far = .2 * size, w - .08 * size
        steps = [k / 24 for k in range(25)]
        curve = [(near + (far - near) * (2 * t - 1) ** 2, top - tall * t) for t in steps]
        inner = [(x + thick * (1.1 - abs(2 * t - 1)) + .012 * size, y) for (x, y), t in zip(curve, steps)]
        shape = curve + inner[::-1]
        out.items.append(('fill', [(w - x, y) for x, y in shape] if ch == ')' else shape, 0))
    elif ch in '⟨⟩':
        ends = [(w - .15 * size, top), (.2 * size, axis), (w - .15 * size, low)]
        out.items.append(('line', ends[:2] if ch == '⟨' else [(w - x, y) for x, y in ends[:2]], .7 * thick))
        out.items.append(('line', ends[1:] if ch == '⟨' else [(w - x, y) for x, y in ends[1:]], .7 * thick))
    else:
        x = .25 * size if ch == '[' else w - .25 * size - thick
        arm = .45 * size
        left = x if ch == '[' else x + thick - arm
        out.items += [('bar', x, low, thick, tall), ('bar', left, top - thick, arm, thick), ('bar', left, low, arm, thick)]
    return out


def raised(text, size):
    """Small text above the line, like the 2 in d²y."""
    out, small = Box(), glyphs(text, 'Body', size * SMALL)
    out.add(small, .03 * size, .4 * size)
    out.w = small.w + .06 * size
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
        if name[-1] == '*':                                         # z*
            return beside(letter(name[0], size), raised('∗', size))
        if name[-1] == ')' or '∩' in name or '∪' in name:           # A ∪ B, P(A ∩ B), P(Senior | Drives), E(X)
            out = []
            for x in re.findall(r"[A-Za-z]+|.", name):
                word = len(x) > 1 or x in 'aeiou'
                out.append(.16 * size if x == ' ' else glyphs(x, 'Body', size) if word or not x.isalpha() and x != "'" else
                           raised('′', size) if x == "'" else letter(x, size))
            return beside(*out)
        if name[-1] in '\u0304\u0302':                              # x̄ and p̂
            box = glyphs(name[0], 'Body-Italic', size)
            top, w = box.h + .1 * size, box.w
            if name[-1] == '\u0304':
                box.items.append(('bar', .08 * size, top, w - .1 * size, .055 * size))
            else:
                box.items += [('line', [(.16 * size, top), (w / 2 + .05 * size, top + .13 * size)], .055 * size),
                              ('line', [(w / 2 + .05 * size, top + .13 * size), (w - .06 * size, top)], .055 * size)]
            box.h = top + .15 * size
            return box
        if name.endswith("'"):
            return beside(letter(name.rstrip("'"), size), raised('′' * name.count("'"), size))
        if name == 'lim' or name in 'μσλχρ':
            return glyphs(name, 'Body', size) if name == 'lim' else letter(name, size)
        if NUMBER.fullmatch(name) or name in FUNCTIONS or not name.isalpha():
            return glyphs(name, 'Body', size)
        return letter(name, size)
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
        x = base.w - (base.lean if t == 'sub' else 0.) + .04 * size
        out.add(script, x, max(.4 * size, base.h - .32 * size) if t == 'pow' else -max(.18 * size, script.h - .42 * size))
        out.w = x + script.w + .03 * size
        return out
    if t == 'frac':
        top, bottom = a
        if top.tag == 'unary' and top.args[0] in '-±':              # -1/2 has its minus in front of the bar
            return beside(glyphs('−' if top.args[0] == '-' else '±', 'Body', size), build(Expr('frac', top.args[1], bottom), size, small))
        inner = size * (.86 if small else 1)
        return fraction(build(unwrap(top), inner, small), build(unwrap(bottom), inner, small), size)
    if t == 'fact':
        return beside(build(a[0], size, small), glyphs('!', 'Body', size))
    if t == 'percent':
        return beside(build(a[0], size, small), glyphs('%', 'Body', size))
    if t == 'prime':
        return beside(build(a[0], size, small), raised('′' * a[1], size))
    if t == 'dn':
        d = lambda: glyphs('d', 'Body-Italic', size)
        top = beside(d(), raised(str(a[0]), size), glyphs(a[1], 'Body-Italic', size))
        return fraction(top, beside(d(), glyphs(a[2], 'Body-Italic', size), raised(str(a[0]), size)), size)
    if t == 'diff':
        op = fraction(glyphs('d', 'Body-Italic', size), glyphs('d' + a[0], 'Body-Italic', size), size)
        return beside(op, .1 * size, build(a[1], size, small))
    if t == 'lim':
        under = beside(glyphs(a[0], 'Body-Italic', size * SMALL), glyphs('→', 'Body', size * SMALL), build(unwrap(a[1]), size * SMALL, True))
        if a[2]:
            under = beside(under, raised('+' if a[2] > 0 else '−', size * SMALL))
        word = glyphs('lim', 'Body', size)
        out = Box(max(word.w, under.w))
        out.add(word, (out.w - word.w) / 2)
        out.add(under, (out.w - under.w) / 2, -under.h - .14 * size)
        return beside(out, .2 * size, build(a[3], size, small))
    if t == 'sum':
        return beside(glyphs('∑', 'Size1', size), .1 * size, build(a[0], size, small))
    if t == 'int':
        body = build(a[3], size, small) if a[3] else None
        big = size >= 10 and not small
        sign = glyphs('∫', 'Size2' if big else 'Size1', size)
        out, lean = Box(sign.w), (.39 if big else .14) * size       # the top of the sign leans to the right
        out.add(sign, 0.)
        if a[1]:
            low, high = (build(unwrap(x), size * SMALL, True) for x in a[1:3])
            out.add(high, sign.w + lean + .06 * size, sign.h - .75 * high.h)
            out.add(low, sign.w + .03 * size, -sign.d + .1 * size)
            out.w = max(sign.w + lean + .06 * size + high.w, sign.w + low.w) + .08 * size
        else:
            out.w = sign.w + .6 * lean
        if body is None:
            return out
        plain = a[3].tag == 'atom' and a[3].args[0] == '1'
        return beside(out, .08 * size, *(() if plain else (body, .16 * size)), glyphs('d' + a[0], 'Body-Italic', size))
    if t == 'between':
        body = build(a[0], size, small)
        left, right = bracket('[', body, size), bracket(']', body, size)
        low, high = (build(unwrap(x), size * SMALL, True) for x in a[1:3])
        ends = Box(max(low.w, high.w) + .05 * size)
        ends.add(high, .04 * size, max(right.h, .8 * size) - high.h * .7)
        ends.add(low, .04 * size, -max(right.d, .2 * size) - low.h * .3)
        return beside(left, body, right, ends)
    if t == 'unary':
        return beside(glyphs({'-': '−'}.get(a[0], a[0]), 'Body', size), build(a[1], size, small))
    if t == 'binary':
        gap = (.08 if small else .278 if a[0] in RELATIONS else .222) * size
        return beside(build(a[1], size, small), gap, glyphs({'-': '−'}.get(a[0], a[0]), 'Body', size), gap, build(a[2], size, small))
    if t == 'join':
        left, right = a
        if right.tag == 'atom' and DIFFERENTIAL.fullmatch(right.args[0]) or right.tag in ('int', 'lim', 'diff') or \
                right.tag == 'frac' and is_differential(right.args[0]):
            return beside(build(left, size, small), .16 * size, build(right, size, small))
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
    if re.fullmatch('[-+·÷=<>≤≥≠≈±∓→]', s):                         # a sign by itself, like the ± in a sentence
        return glyphs(s.replace('-', '−'), 'Body', size)
    bare = re.fullmatch(r'∫(_\{[^{}]*\}\^\{[^{}]*\})?', s)
    if bare:                                                        # an integral sign by itself, with or without its ends
        e = parse(s + ' 1 dx')
        return build(Expr('int', 'x', *e.args[1:3], None), size)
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
BARRED = re.compile('[A-Za-z][\u0304\u0302]')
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
        self.math_size = math_size or look.fontSize * (1.16 if look.fontName.startswith('Sans') else 1)
        text = re.sub(r'(?<![\w.])([A-Za-z]|[\d.]*\d) - (?=([A-Za-z]|\d[\d.]*)(?!\w))', r'\1 − ', text.replace('\\$', '¤'))
        self.tokens = self._split(text)                             # n - 1 gets a real minus, also outside the math
        self.lines, self.drop = [], 0.                              # drop: extra room above, to line up with a taller neighbor

    def _split(self, text):
        look, out, bold = self.look, [], False
        pieces = re.split(r'(\$[^$]*\$|\*\*)', text)
        pieces = [p for piece in pieces for p in ([piece] if piece[:1] == '$' else                      # x̄ in a sentence is drawn like x̄ in math
                  [f'${x}$' if BARRED.fullmatch(x) else x for x in re.split(r'(?<!\w)([A-Za-z][\u0304\u0302])(?!\w)', unicodedata.normalize('NFD', piece)
                                                                           if re.search('[\u0304\u0302ŷâêîôûāēīōūŶŷŵ]', piece) else piece)])]
        if '$' in ''.join(p for p in pieces if not (len(p) > 1 and p[0] == p[-1] == '$')):
            raise MathError(f'a $ is not closed in: {text}')
        for piece in pieces:
            if piece == '**':
                bold = not bold
            elif len(piece) > 1 and piece[0] == piece[-1] == '$':
                box = math_box(piece[1:-1], self.math_size)
                out.append(dict(math=piece[1:-1], box=box, w=box.w, h=box.h, d=box.d, space=False))
            else:
                before = out[-1:] and not out[-1]['space']          # does a word or math stand right before this?
                piece = re.sub(r'(^|[\s(\[])"' if not before else r'([\s(\[])"', r'\1“', piece).replace('"', '”')
                for word in re.findall(r'[^\S\xa0]+|[\S\xa0]+', piece):       # a line never breaks at \xa0
                    word = word.replace('¤', '$').replace('\xa0', ' ')
                    font = look.fontName
                    if bold and not font.endswith('Bold'):
                        font += '-Bold'
                    if word.isspace():
                        word = ' '
                    pieces = runs(word, font)
                    out.append(dict(runs=pieces, w=sum(pdfmetrics.stringWidth(t, f, look.fontSize) for t, f in pieces),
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
                self.lines.append((line, up, max(self.look.leading, up + down + (6 if down > .4 * self.look.fontSize else 3))))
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

    def on_one_line(self, canvas, x, y):
        """Draws it so that the line it stands on starts at x, y."""
        self.wrapOn(canvas, self.natural_width() + 1, 0)
        self.drawOn(canvas, x, y - self.height + self.first_line(self.width) + 1.5)

    def draw(self):
        c, top = self.canv, self.height - self.drop
        for line, up, h in self.lines:
            y = top - up - 1.5
            x = (self.width - sum(t['w'] * t['scale'] for t in line)) / 2 if self.center else 0.
            for t in line:
                if 'box' in t:
                    if t['scale'] < 1 and t['math'] not in SHRUNK:
                        SHRUNK.append(t['math'])
                    c.saveState()
                    c.translate(x, y)
                    c.scale(t['scale'], t['scale'])
                    draw_box(c, t['box'], 0, 0, self.look.textColor)
                    c.restoreState()
                else:
                    c.setFillColor(self.look.textColor)
                    at = x
                    for piece, font in t['runs']:
                        c.setFont(font, self.look.fontSize)
                        c.drawString(at, y, piece)
                        at += pdfmetrics.stringWidth(piece, font, self.look.fontSize)
                x += t['w'] * t['scale']
            top -= h
