"""Reads school math written as plain text and works out its value. Standard library only.

    value('2^{3} + √16')                      12.0
    value('sin 30°')                          0.5   (angles are in degrees unless the World says radians)
    value('3x + 1', World({'x': 2}))          7.0

How to write math:
    x^{2}  √(x + 1)  ∛8  √[4]{16}  a/b  2 · 3  |x|  log_{2} 8  ln x  sin^{2} x  sin^{-1}(1/2)  t_{n+1}  5 ± 2
    ⟨3, 4⟩ is a vector, ⟨5, 30°⟩ a vector given by length and direction
    (3, 4) is a point, (5, 30°) a point in polar coordinates, 3 + 4i a complex number
    f'(x)  y''  dy/dx  d/dx(x^{2})  ∫ 2x dx  ∫_{0}^{3} x^{2} dx  [x^{3}/3]_{0}^{3}  lim_{x→2} (x^{2} - 4)/(x - 2)
    Σ(x - x̄)^{2} adds up over the data
    5!  C(5, 2)  P(X < 85)  P(A ∩ B)  P(Senior | Drives)  E(X)  x̄  p̂  z*  95%
Nothing here runs code from the text: the text is parsed into a small tree, and only arithmetic is done on it.
"""
import cmath
import itertools
import math
import re
import unicodedata
from fractions import Fraction

import numeric
from numeric import Unsettled

FUNCTIONS = {'sin', 'cos', 'tan', 'sec', 'csc', 'cot', 'arcsin', 'arccos', 'arctan', 'log', 'ln'}
TRIG = {'sin', 'cos', 'tan', 'sec', 'csc', 'cot'}
RELATIONS = ('=', '<', '>', '≤', '≥', '≠', '≈', '→')
SPELLED = {'pi': 'π', 'theta': 'θ', 'alpha': 'α', 'beta': 'β', 'sqrt': '√', 'cbrt': '∛', 'infinity': '∞'}
SAME_AS = {'<=': '≤', '>=': '≥', '!=': '≠', '*': '·', '×': '·', '⋅': '·', '−': '-', '〈': '⟨', '〉': '⟩', '->': '→'}
DIFFERENTIAL = re.compile(r'd[hlr-zAPQSVθ]')                         # dx, dy, du, dt, dV, ...
PROSE = {'or', 'and', 'if', 'the', 'for', 'not'}
SUPERSCRIPTS = '⁰¹²³⁴⁵⁶⁷⁸⁹'
NUMBER = re.compile(r'\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+')
SYMBOLS = set('+-·÷/=<>≤≥≠≈±∓⇒→()[]{}⟨⟩|,^°√∛…?∞πθαβφμσλχρ△∠ξ∫Σ!%\'') | set(SUPERSCRIPTS)
_NAME = r"(?:not )?(?:[A-Z]'*|[A-Za-z][a-z]{2,}(?: [a-z]{3,})*)"
EVENT = rf"P\({_NAME}(?:\s*(?:[∩∪|]|\band\b|\bor\b|\bgiven\b)\s*{_NAME})*\)|(?:E|SD|Var)\([A-Z]\)|[zt]\*(?=\s*(?:[=≈·),]|$))"   # P(A ∩ B), E(X) and z*: one name
TOKEN = re.compile(EVENT + r"|[A-Z]'*(?:\s*[∩∪]\s*[A-Z]'*)+|[A-Za-z][\u0304\u0302]|[A-Za-z]'+|" + r'_\{|<=|>=|!=|->|\d{1,3}(?:,\d{3})+(?:\.\d+)?(?!\d)|\d+(?:\.\d+)?|\.\d+|[A-Za-z]+|\S')


class MathError(ValueError):
    """The text can't be read as math, or it is unclear what it means."""


class Unknown(Exception):
    """The value depends on a letter that has no value here."""


# ---------------------------------------------------------------- reading
def tokenize(text):
    if len(text) > 600:
        raise MathError('this math is too long for one line')
    if re.search(r'[(⟨]\s*-?\d{1,3},\d{3}\s*[)⟩]', text):
        raise MathError(f'"{text}" could be a pair or a thousands comma: put a space after the comma in a pair')
    text = text.replace('\\%', '%').replace('...', '…')
    text = ''.join(unicodedata.normalize('NFD', ch) if unicodedata.normalize('NFD', ch)[1:] in ('\u0304', '\u0302') else ch for ch in text)
    text = re.sub(r'_([A-Za-z0-9])', r'_{\1}', text.replace('′', "'").replace('’', "'"))
    text = re.sub(r"([A-Za-z])(?=[A-Za-z](?:'|[\u0304\u0302]))", r'\1 ', text)
    text = re.sub(r'(?<![A-Za-z])lim(?![A-Za-z])', ' lim ', text).replace('dθ', ' dθ ')
    out = []
    for tok in TOKEN.findall(text):
        tok = SAME_AS.get(tok, tok)
        if tok == 'θ' and out and out[-1] == 'd':
            out[-1] = 'dθ'
        elif len(tok) > 1 and (tok[-1] in "'\u0304\u0302*)" or '∩' in tok or '∪' in tok):
            out.append(re.sub(r'\s*([∩∪|])\s*', r' \1 ', tok))       # f'  x̄  P(A ∩ B)
        elif re.fullmatch('[A-Za-z]+', tok):
            if tok in FUNCTIONS or tok == 'lim' or DIFFERENTIAL.fullmatch(tok):
                out.append(tok)
            elif len(tok) == 3 and DIFFERENTIAL.fullmatch(tok[1:]):
                out += [tok[0], tok[1:]]                            # xdx
            elif tok in SPELLED:
                out.append(SPELLED[tok])
            elif len(tok) > 1 and tok.isupper():
                out.append(tok)                                     # AB, ABC: the name of a segment or a triangle
            elif tok in PROSE or len(tok) > 3:
                raise MathError(f'"{tok}" is a word, so it goes outside the $...$')
            else:
                out.extend(tok)                                     # xy means x times y
        elif tok == '_{' or NUMBER.fullmatch(tok) or tok in SYMBOLS:
            out.append(tok)
        else:
            raise MathError(f'can\'t read "{tok}" in "{text}"')
    return out


class Expr:
    __slots__ = ('tag', 'args')

    def __init__(self, tag, *args):
        self.tag, self.args = tag, args

    def __repr__(self):
        return show(self)


def _names_function(e):
    while e.tag in ('pow', 'sub'):
        e = e.args[0]
    return e.tag == 'atom' and e.args[0] in FUNCTIONS


class Parser:
    def __init__(self, tokens):
        self.t, self.i, self.integrals = tokens, 0, 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self):
        tok = self.peek()
        self.i += 1
        return tok

    def need(self, tok):
        got = self.take()
        if got != tok:
            raise MathError(f'expected "{tok}" but found "{got or "the end"}"')

    def parse(self):
        out = self.sequence()
        if self.peek() is not None:
            raise MathError(f'can\'t read the part after "{"".join(self.t[:self.i])}"')
        return out

    def sequence(self):
        items = [self.relation()]
        while self.peek() == ',':
            self.take()
            if self.peek() in (None, ')', ']', '}', '⟩'):
                break
            items.append(self.relation())
        return items[0] if len(items) == 1 else Expr('list', *items)

    def relation(self):
        out = self.addition()
        while self.peek() in RELATIONS + ('⇒',):
            op = self.take()
            out = Expr('binary', op, out, self.addition())
        return out

    def addition(self):
        out = self.product()
        while self.peek() in ('+', '-', '±', '∓'):
            op = self.take()
            out = Expr('binary', op, out, self.product())
        return out

    def product(self):
        """A · B ÷ C. The dots and ÷ split it into blocks, so a/b · c/d is two fractions side by side."""
        out = self.block()
        while self.peek() in ('·', '÷'):
            op = self.take()
            right = self.block()
            if op == '÷' and right.tag == 'join':
                raise MathError(f'"÷ {show(right)}" is unclear: add brackets')
            out = Expr('binary', op, out, right)
        return out

    def block(self):
        out = self.unary()
        while True:
            tok = self.peek()
            if tok == '/' and out.tag == 'join' and is_differential(out.args[1]) and self.i + 1 < len(self.t) and \
                    DIFFERENTIAL.fullmatch(self.t[self.i + 1]):     # 2x dx/dt is 2x times dx/dt
                self.take()
                out = Expr('join', out.args[0], Expr('frac', out.args[1], Expr('atom', self.take())))
            elif tok == '/':
                self.take()
                under = self.unary()
                if _names_function(under):                          # log 20/log 3 is one fraction
                    under = Expr('join', under, self.unary())
                    if self.starts_factor():
                        raise MathError(f'"/{show(under)}{self.peek()}" is unclear: add brackets')
                elif self.peek() == '(' and under.tag == 'atom' and re.fullmatch("[fgh]'*", under.args[0]):
                    end = self.i
                    under = Expr('join', under, self.primary())     # f(x)/g(x) is one fraction, but 1/h (x + 1) is not
                    if under.args[0].args[0] == 'h' and self.i - end != 3:
                        self.i, under = end, under.args[0]
                out = Expr('frac', out, under)
            elif self.starts_factor():
                out = Expr('join', out, self.unary())
            else:
                return out

    def starts_factor(self):
        tok = self.peek()
        if self.integrals and tok is not None and DIFFERENTIAL.fullmatch(tok):
            return False                                            # the dx that ends an integral
        return tok is not None and tok not in RELATIONS and tok not in SUPERSCRIPTS and tok not in (
            '·', '÷', '/', '⇒', '+', '-', '±', '∓', ')', ']', '}', '⟩', ',', '^', '_{', '°', '!', '%', "'")

    def unary(self):
        if self.peek() in ('+', '-', '±', '∓'):
            return Expr('unary', self.take(), self.unary())
        out = self.primary()
        while True:
            tok = self.peek()
            if tok == '_{':
                self.take()
                low = self.sequence()
                self.need('}')
                if out.tag == 'group' and out.args[0] == '[' and self.peek() == '^':
                    self.take()                                     # [x^{3}/3]_{0}^{2}
                    out = Expr('between', out.args[1], low, self.primary())
                else:
                    out = Expr('sub', out, low)
            elif tok == '!':
                self.take()
                out = Expr('fact', out)
            elif tok == '%':
                self.take()
                out = Expr('percent', out)
            elif tok == "'" and out.tag == 'group':                 # (fg)'
                count = 0
                while self.peek() == "'":
                    self.take()
                    count += 1
                out = Expr('prime', out, count)
            elif tok == '^':
                self.take()
                out = Expr('pow', out, self.primary() if self.peek() == '{' else self.unary())
            elif tok == '°':
                self.take()
                out = Expr('deg', out)
            elif tok is not None and tok in SUPERSCRIPTS:
                self.take()
                out = Expr('pow', out, Expr('atom', str(SUPERSCRIPTS.index(tok))))
            else:
                return out

    def primary(self):
        tok = self.take()
        if tok is None:
            raise MathError('something is missing at the end')
        if tok == 'lim':
            return self.limit()
        if tok == '∫':
            return self.integral()
        if tok == 'Σ':
            if not self.starts_factor():
                raise MathError('nothing comes after Σ')
            return Expr('sum', self.block())
        if tok == 'd' and self.peek() in ('/', '^'):
            out = self.operator()
            if out:
                return out
        if tok == '|':
            if '|' not in self.t[self.i:]:
                raise MathError('an absolute value bar is not closed')
            end = self.t.index('|', self.i)
            inside = Parser(self.t[self.i:end]).parse()
            self.i = end + 1
            return Expr('group', '|', inside, '|')
        if tok in ('√', '∛'):
            degree = 2 if tok == '√' else 3
            if tok == '√' and self.peek() == '[':
                self.take()
                degree = self.take()
                if not (degree or '').isdigit() or int(degree) < 2:
                    raise MathError('the root index must be a whole number, like √[4]{16}')
                degree = int(degree)
                self.need(']')
            return Expr('root', degree, self.under_root())
        if tok == '⟨':
            inside = self.sequence()
            self.need('⟩')
            return Expr('group', '⟨', inside, '⟩')
        if tok in ('(', '[', '{'):
            inside = self.sequence()
            self.need({'(': ')', '[': ']', '{': '}'}[tok])
            return Expr('group', '(' if tok == '{' else tok, inside, ')' if tok == '{' else {'(': ')', '[': ']'}[tok])
        if tok in SYMBOLS and tok not in '…?∞πθαβφμσλχρ△∠ξ':
            raise MathError(f'"{tok}" is in the wrong place')
        return Expr('atom', tok)

    def limit(self):
        self.need('_{')
        var = self.take()
        if self.take() != '→':
            raise MathError('write a limit like lim_{x→2} (x + 1)')
        depth, inner = 1, []
        while depth:
            tok = self.take()
            if tok is None:
                raise MathError('a limit is not closed with }')
            depth += (tok in ('{', '_{')) - (tok == '}')
            inner.append(tok)
        inner.pop()
        side = 0
        for mark, s in (('+', 1), ('-', -1)):                       # 0^{+} and 0^+
            for tail in (['^', '{', mark, '}'], ['^', mark]):
                if inner[-len(tail):] == tail:
                    inner, side = inner[:-len(tail)], s
        if not self.starts_factor() and self.peek() not in ('-', '+'):
            raise MathError('nothing comes after lim')
        return Expr('lim', var, Parser(inner).parse(), side, self.unary() if self.peek() in ('-', '+') else self.block())

    def integral(self):
        ends = {}
        while self.peek() in ('_{', '^'):
            if self.take() == '_{':
                ends['low'] = self.sequence()
                self.need('}')
            else:
                ends['high'] = self.primary() if self.peek() == '{' else self.unary()
        if len(ends) == 1:
            raise MathError('an integral needs both ends, like ∫_{0}^{3}')
        self.integrals += 1
        d = self.peek()
        if d and DIFFERENTIAL.fullmatch(d):                         # ∫ dx/x
            self.take()
            body = Expr('atom', '1')
            if self.peek() == '/':
                self.take()
                body = Expr('frac', body, self.unary())
        else:
            body, d = self.addition(), self.take()
            if not (d and DIFFERENTIAL.fullmatch(d)):
                raise MathError('an integral ends with dx: write ∫ (x + 1) dx')
        self.integrals -= 1
        return Expr('int', d[1:], ends.get('low'), ends.get('high'), body)

    def operator(self):
        """d/dx(...) or d^{2}y/dx^{2}, with the d already taken. None if it is just a letter d."""
        rest = self.t[self.i:]
        if rest[0] == '/' and len(rest) > 1 and DIFFERENTIAL.fullmatch(rest[1]):
            self.i += 2
            body = self.unary()
            if _names_function(body):
                body = Expr('join', body, self.unary())
            if self.starts_factor():
                raise MathError(f'"d/{rest[1]} {show(body)}{self.peek()}" is unclear: add brackets')
            return Expr('diff', rest[1][1:], body)
        flat = [x for x in rest[:12] if x not in '{}']
        if len(flat) >= 6 and flat[0] == '^' and flat[1].isdigit() and flat[3] == '/' and DIFFERENTIAL.fullmatch(flat[4]) and flat[5:7] == flat[:2]:
            while self.take() != '/':
                pass
            self.take()
            self.need('^')
            self.primary()
            return Expr('dn', int(flat[1]), flat[2], flat[4][1:])
        return None

    def under_root(self):
        """√2x is (√2)x: a root with no brackets covers one thing only."""
        if self.peek() in ('+', '-'):
            return Expr('unary', self.take(), self.under_root())
        out = self.primary()
        if self.peek() == '^':
            self.take()
            out = Expr('pow', out, self.primary())
        return out


def parse(text):
    tokens = tokenize(text)
    if not tokens:
        raise MathError('there is no math here')
    try:
        return Parser(tokens).parse()
    except RecursionError:
        raise MathError('this math has too many brackets inside each other')


def show(e):
    """The tree as plain text, for messages and for names like x_{1}."""
    t, a = e.tag, e.args
    if t == 'atom':
        return a[0]
    if t == 'deg':
        return show(a[0]) + '°'
    if t == 'group':
        return a[0] + show(a[1]) + a[2]
    if t == 'root':
        return {2: '√', 3: '∛'}.get(a[0], f'√[{a[0]}]') + show(a[1])
    if t in ('pow', 'sub'):
        inner = a[1].args[1] if a[1].tag == 'group' and a[1].args[0] == '(' else a[1]
        return show(a[0]) + ('^{' if t == 'pow' else '_{') + show(inner) + '}'
    if t == 'frac':
        return show(a[0]) + '/' + show(a[1])
    if t == 'unary':
        return a[0] + show(a[1])
    if t == 'binary':
        return f'{show(a[1])} {a[0]} {show(a[2])}'
    if t == 'fact':
        return show(a[0]) + '!'
    if t == 'percent':
        return show(a[0]) + '%'
    if t == 'prime':
        return show(a[0]) + "'" * a[1]
    if t == 'between':
        return f'[{show(a[0])}]_{{{show(a[1])}}}^{{{show(unwrap(a[2]))}}}'
    if t == 'lim':
        return f'lim_{{{a[0]}→{show(a[1])}{ {0: "", 1: "^{+}", -1: "^{-}"}[a[2]]}}} {show(a[3])}'
    if t == 'int':
        return '∫' + (f'_{{{show(a[1])}}}^{{{show(unwrap(a[2]))}}}' if a[1] else '') + f' {show(a[3])} d{a[0]}'
    if t == 'diff':
        return f'd/d{a[0]} {show(a[1])}'
    if t == 'sum':
        return f'Σ{show(a[0])}'
    if t == 'dn':
        return f'd^{{{a[0]}}}{a[1]}/d{a[2]}^{{{a[0]}}}'
    if t == 'join':
        last = a[0].args[1] if a[0].tag == 'join' else a[0]
        return show(a[0]) + (' ' if _names_function(last) or _names_function(a[1]) else '') + show(a[1])
    return ', '.join(show(x) for x in a)


def walk(e):
    yield e
    for x in e.args:
        if isinstance(x, Expr):
            yield from walk(x)


def atoms(e):
    return [x.args[0] for x in walk(e) if x.tag == 'atom']


def is_number(e):
    return e.tag == 'atom' and bool(NUMBER.fullmatch(e.args[0]))


def is_differential(e):
    return e.tag == 'atom' and bool(DIFFERENTIAL.fullmatch(e.args[0]))


def letters(e):
    """The letters that stand for something: not numbers, functions, π or a sign, and not the x of a limit or a definite integral."""
    if e.tag == 'lim':
        return letters(e.args[1]) | letters(e.args[3]) - {e.args[0]}
    if e.tag == 'int' and e.args[1]:
        return letters(e.args[1]) | letters(e.args[2]) | letters(e.args[3]) - {e.args[0]}
    if e.tag == 'between':
        return letters(e.args[1]) | letters(e.args[2])
    if e.tag == 'sum':
        return letters(e.args[0]) - {'x', 'y'}
    if e.tag == 'dn':
        return {e.args[1]}
    if e.tag != 'atom':
        return set().union(*(letters(x) for x in e.args if isinstance(x, Expr)))
    return {a for a in e.args if not NUMBER.fullmatch(a) and a not in FUNCTIONS and a not in ('π', '…', '?', '∞', '△', '∠')}


CALC = ('lim', 'int', 'diff', 'dn', 'between', 'prime')


def has_calc(e):
    """Is there a derivative, integral or limit in it? A' and B' are points in geometry."""
    return any(x.tag in CALC or x.tag == 'atom' and (re.fullmatch("[a-zF-H]'+", x.args[0]) or DIFFERENTIAL.fullmatch(x.args[0])) for x in walk(e))


def called(e, functions):
    """('f', 'x') for f(x), ("f'", 'x') for f'(x), when f is one of these functions. Else None."""
    if e.tag == 'join' and e.args[0].tag == 'atom' and e.args[0].args[0].rstrip("'") in functions and e.args[1].tag == 'group':
        inside = e.args[1].args[1]
        if inside.tag == 'atom' and not is_number(inside) and inside.args[0] not in ('e', 'π', '∞'):
            return e.args[0].args[0], inside.args[0]
    return None


def unwrap(e):
    while e.tag == 'group' and e.args[0] == '(' and e.args[1].tag != 'list':
        e = e.args[1]
    return e


def chain(e):
    """'a = b < c' as ([a, b, c], ['=', '<'])."""
    if e.tag == 'binary' and e.args[0] in RELATIONS:
        xs, ops = chain(e.args[1])
        return xs + [e.args[2]], ops + [e.args[0]]
    return [e], []


def statements(e):
    """Splits 'x - 2 = 0 ⇒ x = 2' and 'x = 1, y = 2' into separate chains."""
    if e.tag == 'list':
        return [s for x in e.args for s in statements(x)]
    flat = []

    def go(x):
        if x.tag == 'binary' and x.args[0] in RELATIONS + ('⇒',):
            go(x.args[1])
            flat.append(x.args[0])
            flat.append(x.args[2])
        else:
            flat.append(x)
    go(e)
    out, xs, ops = [], [flat[0]], []
    for op, x in zip(flat[1::2], flat[2::2]):
        if op == '⇒':
            out.append((xs, ops))
            xs, ops = [x], []
        else:
            xs.append(x)
            ops.append(op)
    return out + [(xs, ops)]


# ---------------------------------------------------------------- values
class Vec:
    """A vector. The dot product is written with ·"""
    __slots__ = ('v',)

    def __init__(self, *v):
        self.v = tuple(real(x) for x in v)

    def __repr__(self):
        return '⟨' + ', '.join(nice(x) for x in self.v) + '⟩'

    def __abs__(self):
        return math.sqrt(sum(x * x for x in self.v))


class Body:
    """A function that was given by its formula. A copy of the world gets its own, so f(x) = x^{2} + k follows k."""

    def __init__(self, var, body, world):
        self.var, self.body, self.world = var, body, world

    def __call__(self, v):
        return evaluate(self.body, self.world.copy(**{self.var: v}))


class World:
    """What the letters stand for while a piece of math is worked out.

    values     {'x': 2.0, 'u': Vec(3, 4), 'x_{1}': 5.0}
    sequences  {'t': function from a whole number to a term}
    functions  {'f': function of one number}
    """

    def __init__(self, values=None, degrees=True, sequences=None, functions=None, kind=None):
        self.values = dict(values or {})
        self.degrees = degrees
        self.sequences = dict(sequences or {})
        self.functions = dict(functions or {})
        self.kind = kind                                            # 'true' or 'rejected' when it holds a possible solution, 'place' for a point on a curve
        self.sign = 1                                               # which way ± goes
        self.complex = False                                        # may √ of a negative number give i?
        self.nudge = {}                                             # id(atom) -> value, to see how much rounding matters
        self.tolerance = 1e-9
        self.free = None                                            # the letter that varies in a calculus problem
        self.depends = {}                                           # letters that change with it: {'u': its tree, or a function of the world}
        self.base = {}                                              # where ∫ f(x) dx starts from, when it has no ends
        self.chance = None                                          # the distribution behind P(X < 5)
        self.data = None                                            # what Σ adds up over: [{'x': 3.0}, {'x': 5.0}]

    def copy(self, **values):
        w = World(self.values, self.degrees, self.sequences, self.functions, self.kind)
        w.tolerance, w.free, w.depends, w.base, w.chance = self.tolerance, self.free, dict(self.depends), self.base, self.chance
        w.data = self.data
        w.functions = {n: Body(f.var, f.body, w) if isinstance(f, Body) else f for n, f in self.functions.items()}
        w.values.update(values)
        return w

    def move(self, var, v):
        """The same world with another x, and everything that depends on x worked out again."""
        w = self.copy(**{var: v})
        if var == self.free:
            for name, how in self.depends.items():
                w.values[name] = how(w) if callable(how) else evaluate(how, w)
        return w

    def slope(self, e, order=1):
        """The derivative of a tree with respect to the letter that varies."""
        return numeric.derivative(lambda t: real(evaluate(e, self.move(self.free, t))), real(self.values[self.free]), order)

    def to_radians(self, a):
        return math.radians(a) if self.degrees else a

    def from_radians(self, a):
        return math.degrees(a) if self.degrees else a


def real(v):
    if isinstance(v, complex):
        if abs(v.imag) > 1e-9 * max(1, abs(v)):
            raise MathError('this needs a real number')
        return v.real
    if isinstance(v, Vec):
        raise MathError('this needs a number, not a vector')
    return float(v)


def nice(v):
    if isinstance(v, Vec):
        return repr(v)
    if isinstance(v, complex):
        if abs(v.imag) < 1e-9:
            return nice(v.real)
        return f'{v.real:.6g} {"-" if v.imag < 0 else "+"} {abs(v.imag):.6g}i'
    return f'{v:.8g}'


def gap(a, b):
    """How far apart two values are. A point or complex number can equal a vector with the same parts."""
    if isinstance(a, float) and isinstance(b, float) and (math.isinf(a) or math.isinf(b)):
        return 0.0 if a == b else math.inf
    if isinstance(a, Vec) or isinstance(b, Vec):
        a, b = (Vec(x.real, x.imag) if isinstance(x, complex) else x for x in (a, b))
        if not (isinstance(a, Vec) and isinstance(b, Vec) and len(a.v) == len(b.v)):
            return math.inf
        return math.sqrt(sum((p - q) ** 2 for p, q in zip(a.v, b.v)))
    return abs(a - b)


def close(a, b, tolerance=1e-9):
    apart = gap(a, b)
    return apart == 0 or math.isfinite(apart) and apart <= tolerance * max(1.0, abs(a), abs(b))


def _add(a, b, s=1):
    if isinstance(a, Vec) or isinstance(b, Vec):
        a, b = (Vec(x.real, x.imag) if isinstance(x, complex) else x for x in (a, b))
        if not (isinstance(a, Vec) and isinstance(b, Vec)) or len(a.v) != len(b.v):
            raise MathError('a vector can only be added to a vector of the same size')
        return Vec(*(p + s * q for p, q in zip(a.v, b.v)))
    return a + s * b


def _times(a, b, dot=False):
    if isinstance(a, Vec) and isinstance(b, Vec):
        if not dot or len(a.v) != len(b.v):
            raise MathError('write the dot product with ·')
        return sum(p * q for p, q in zip(a.v, b.v))
    if isinstance(a, Vec):
        return Vec(*(p * real(b) for p in a.v))
    if isinstance(b, Vec):
        return Vec(*(p * real(a) for p in b.v))
    return a * b


def _divide(a, b):
    if isinstance(b, Vec):
        raise MathError('nothing can be divided by a vector')
    if abs(b) < 1e-300:
        raise ZeroDivisionError
    return Vec(*(p / real(b) for p in a.v)) if isinstance(a, Vec) else a / b


def exact(e):
    """A fraction if the tree is a plain number like 2/3, -4 or 0.5, else None."""
    e = unwrap(e)
    if is_number(e):
        return Fraction(e.args[0].replace(',', ''))
    if e.tag == 'unary' and e.args[0] in '+-':
        v = exact(e.args[1])
        return v if v is None or e.args[0] == '+' else -v
    if e.tag == 'frac':
        p, q = exact(e.args[0]), exact(e.args[1])
        return p / q if p is not None and q else None
    return None


def _root(v, n, w):
    if isinstance(v, Vec):
        raise MathError('a vector has no root')
    if isinstance(v, complex) and abs(v.imag) > 1e-12:
        return v ** (1.0 / n)
    v = real(v)
    if v >= 0:
        return v ** (1.0 / n)
    if n % 2:
        return -((-v) ** (1.0 / n))
    if w.complex:
        return complex(0, math.sqrt(-v)) if n == 2 else complex(v) ** (1.0 / n)
    raise MathError('an even root of a negative number')


def _power(p, q, q_tree, w):
    if isinstance(p, Vec) or isinstance(q, Vec):
        raise MathError('a vector has no power')
    if isinstance(p, complex) or isinstance(q, complex):
        q = real(q)
        return complex(p) ** (int(q) if q == int(q) else q)
    if p < 0 and q != int(q):
        f = exact(q_tree)
        if f is not None and f.denominator % 2:
            return (-1 if f.numerator % 2 else 1) * abs(p) ** q
        if w.complex:
            return complex(p) ** q
        raise MathError('an even root of a negative number')
    if p == 0 and q < 0:
        raise ZeroDivisionError
    return p ** (int(q) if q == int(q) and abs(q) < 1e6 else q)


def _trig(name, v, w):
    a = w.to_radians(real(v))
    s, c = math.sin(a), math.cos(a)
    if name == 'sin':
        return s
    if name == 'cos':
        return c
    top, bottom = {'tan': (s, c), 'cot': (c, s), 'sec': (1.0, c), 'csc': (1.0, s)}[name]
    if abs(bottom) < 1e-12:
        raise ZeroDivisionError
    return top / bottom


def _function(e, w):
    """If the tree is a function name (sin, log_{2}, sin^{2}, f, ...), the function itself, else None."""
    if e.tag == 'atom':
        name = e.args[0]
        if name in w.functions:
            return w.functions[name]
        if name.endswith("'") and name.rstrip("'") in w.functions:
            f, order = w.functions[name.rstrip("'")], name.count("'")
            return lambda v: numeric.derivative(lambda t: real(f(t)), real(v), order)
        if name in TRIG:
            return lambda v: _trig(name, v, w)
        if name in ('arcsin', 'arccos', 'arctan'):
            inverse = {'arcsin': math.asin, 'arccos': math.acos, 'arctan': math.atan}[name]
            return lambda v: w.from_radians(inverse(real(v)))
        if name == 'log':
            return lambda v: math.log10(real(v))
        if name == 'ln':
            return lambda v: math.log(real(v))
    if e.tag == 'sub' and e.args[0].tag == 'atom' and e.args[0].args[0] == 'log':
        base = real(evaluate(e.args[1], w))
        if base <= 0 or base == 1:
            raise MathError('that number can\'t be the base of a log')
        return lambda v: math.log(real(v)) / math.log(base)
    if e.tag == 'pow' and e.args[0].tag == 'atom' and (e.args[0].args[0] in FUNCTIONS or e.args[0].args[0] in w.functions):
        name, power = e.args[0].args[0], exact(e.args[1])
        if power == -1:
            if name in ('sin', 'cos', 'tan'):
                return _function(Expr('atom', 'arc' + name), w)
            if name + '^{-1}' in w.functions:
                return w.functions[name + '^{-1}']
            raise MathError(f'{name}^(-1) could mean two things: write it another way')
        plain = _function(e.args[0], w)
        k = real(evaluate(e.args[1], w))
        return lambda v: _power(plain(v), k, e.args[1], w)
    return None


def _flat(e):
    return [f for x in e.args for f in _flat(x)] if e.tag == 'join' else [e]


def _chance(name, inside, w):
    """P(X < 5), or C(5, 2) and P(5, 2) for the number of ways to choose and to arrange."""
    if inside.tag != 'group' or inside.args[0] != '(':
        return None
    e = inside.args[1]
    if e.tag == 'list' and len(e.args) == 2:
        n, k = (real(evaluate(x, w)) for x in e.args)
        if n != int(n) or k != int(k) or not 0 <= k <= n:
            raise MathError(f'{name}({show(e)}) needs whole numbers, with the bigger one first')
        return float(math.comb(int(n), int(k)) if name == 'C' else math.perm(int(n), int(k)))
    xs, ops = chain(e)
    if name != 'P' or not ops:
        return None
    where = [k for k, x in enumerate(xs) if unwrap_bars(x).tag == 'atom' and unwrap_bars(x).args[0] in 'XZz']
    if len(where) != 1 or len(xs) > 3 or len(xs) == 3 and where != [1]:
        raise MathError(f'write a probability like P(X < 5) or P(2 ≤ X ≤ 5), with X, or z for the standard normal: "{show(e)}"')
    k = where[0]
    letter = unwrap_bars(xs[k]).args[0]
    d = numeric.Normal() if letter in 'Zz' else w.chance
    if d is None:
        raise Unknown('the distribution of X')
    bars = xs[k].tag == 'group'
    lo, hi, lo_in, hi_in = -math.inf, math.inf, True, True
    for j, op in enumerate(ops):
        v = real(evaluate(xs[j] if j < k else xs[j + 1], w))
        if j < k:                                                   # 2 ≤ X is X ≥ 2
            op = {'<': '>', '>': '<', '≤': '≥', '≥': '≤'}.get(op, op)
        if op == '=' and not bars:
            return d.exactly(v)
        if op in '<≤':
            hi, hi_in = v, op == '≤'
        elif op in '>≥':
            lo, lo_in = v, op == '≥'
        else:
            raise MathError(f'can\'t work out P({show(e)})')
    if bars:                                                        # |z| < 2 or |z| > 2
        c, c_in = (hi, hi_in) if hi < math.inf else (lo, lo_in)
        inner = max(0.0, d.below(c, c_in) - d.below(-c, not c_in)) if hi < math.inf else 1 - max(0.0, d.below(c, not c_in) - d.below(-c, c_in))
        return inner
    return max(0.0, d.below(hi, hi_in) - (d.below(lo, not lo_in) if lo > -math.inf else 0.0))


def unwrap_bars(e):
    return unwrap(e.args[1]) if e.tag == 'group' and e.args[0] == '|' else e


def _factor(fs, j, w):
    """The value of the factor that starts at j, and where the next one starts. A function takes what follows it."""
    if fs[j].tag == 'atom' and fs[j].args[0] in ('C', 'P') and j + 1 < len(fs) and fs[j].args[0] not in w.functions:
        v = _chance(fs[j].args[0], fs[j + 1], w)
        if v is not None:
            return v, j + 2
    name = fs[j].args[0] if fs[j].tag == 'pow' else fs[j]           # y or y^{2}
    if name.tag == 'atom' and name.args[0] in w.functions and name.args[0] in w.values:
        inside = fs[j + 1] if j + 1 < len(fs) else None             # y stands for a number, unless it is y(0) or y(x)
        if inside is None or inside.tag != 'group' or letters(inside) - {w.free} or letters(inside) and unwrap(inside).tag != 'atom':
            return evaluate(fs[j], w), j + 1
    minus = fs[j].tag == 'unary' and fs[j].args[0] == '-' and _function(fs[j].args[1], w) is not None
    head = fs[j].args[1] if minus else fs[j]
    fn = _function(head, w)
    if fn is None:
        return evaluate(fs[j], w), j + 1
    k = j + 1
    if k == len(fs):
        raise MathError(f'nothing comes after {show(head)}')
    first = fs[k]
    if head.tag == 'atom' and head.args[0] in w.functions and first.tag != 'group':
        raise MathError(f'write {show(head)}(...) with brackets')
    if _function(first, w) is not None:
        v, k = _factor(fs, k, w)
    elif first.tag == 'group':
        v, k = evaluate(first, w), k + 1
    else:
        v, k = evaluate(first, w), k + 1
        simple = lambda f: f.tag in ('atom', 'pow', 'sub', 'root', 'frac', 'deg') and _function(f, w) is None and not is_differential(f)
        if is_number(first):                                        # sin 2x is sin(2x)
            while k < len(fs) and simple(fs[k]):
                v = _times(v, evaluate(fs[k], w))
                k += 1
        elif k < len(fs) and simple(fs[k]):
            raise MathError(f'"{show(head)} {show(first)}{show(fs[k])}" is unclear: add brackets')
    if w.degrees and any(x in TRIG for x in atoms(head)) and 'π' in atoms(first):
        raise MathError('this test is set to degrees, but there is a π inside a trig function: set "angles" to "radians"')
    v = fn(v)
    return (_times(-1.0, v) if minus else v), k


def is_angle(e, w):
    """Is the second number of a pair an angle, so that the pair is polar?"""
    a = atoms(e)
    if any(x in FUNCTIONS for x in a):
        return False
    return any(x.tag == 'deg' for x in walk(e)) or 'θ' in a or (not w.degrees and 'π' in a)


def evaluate(e, w):
    t, a = e.tag, e.args
    if t == 'atom':
        name = a[0]
        if id(e) in w.nudge:
            return w.nudge[id(e)]
        if NUMBER.fullmatch(name):
            return float(name.replace(',', ''))
        if name in w.values:
            return w.values[name]
        if name == 'π':
            return math.pi
        if name == 'e':
            return math.e
        if name == 'i':
            return 1j
        if name == '∞':
            return math.inf
        if DIFFERENTIAL.fullmatch(name) and name[1:] in w.depends:  # du = u'(x) dx
            return w.slope(Expr('atom', name[1:])) * w.values.get('d' + w.free, 1.0)
        if name.endswith("'") and name.rstrip("'") in w.depends:
            return w.slope(Expr('atom', name.rstrip("'")), name.count("'"))
        raise Unknown(name)
    if t == 'dn':
        if a[1] in w.functions and a[2] in w.values:
            return numeric.derivative(lambda x: real(w.functions[a[1]](x)), real(w.values[a[2]]), a[0])
        if a[1] not in w.depends:
            raise Unknown(show(e))
        return w.slope(Expr('atom', a[1]), a[0])
    if t == 'fact':
        v = real(evaluate(a[0], w))
        if v != int(v) or not 0 <= v <= 170:
            raise MathError('a factorial needs a whole number from 0 to 170')
        return float(math.factorial(int(v)))
    if t == 'percent':
        return real(evaluate(a[0], w)) / 100
    if t == 'sum':
        if not w.data:
            raise Unknown('the data that Σ adds up')
        return math.fsum(real(evaluate(a[0], w.copy(**row))) for row in w.data)
    if t == 'prime':
        if w.free not in w.values:
            raise Unknown(show(e))
        return w.slope(a[0], a[1])
    if t == 'lim':
        return numeric.limit(lambda x: real(evaluate(a[3], w.move(a[0], x))), real(evaluate(a[1], w)), a[2])
    if t == 'diff':
        if a[0] not in w.values:
            raise Unknown(a[0])
        return numeric.derivative(lambda x: real(evaluate(a[1], w.move(a[0], x))), real(w.values[a[0]]))
    if t == 'int':
        inside = lambda x: real(evaluate(a[3], w.move(a[0], x)))
        if a[1]:
            return numeric.integral(inside, real(evaluate(a[1], w)), real(evaluate(a[2], w)))
        if a[0] not in w.base or a[0] not in w.values:
            raise Unknown(f'an integral with no ends, in {a[0]}')
        var = a[0]
        if var in w.depends and w.free in w.base:                   # ∫ u dv is ∫ u v'(x) dx
            var = w.free

            def inside(x):
                there = w.move(w.free, x)
                return real(evaluate(a[3], there)) * there.slope(Expr('atom', a[0]))
        lo, hi = real(w.base[var]), real(w.values[var])
        whole, mid = numeric.panel(inside, lo, hi), (lo + hi) / 2
        if not close(whole, numeric.panel(inside, lo, mid) + numeric.panel(inside, mid, hi)):
            raise Unsettled('there is a gap in the graph here')
        return whole
    if t == 'between':
        names = [n for n in letters(a[0]) if n not in w.values or n == w.free or n in w.depends]
        names = [n for n in names if n not in 'eiC'] if len(names) > 1 else names
        if len(names) != 1:
            raise MathError(f'it is unclear which letter to put the ends into in {show(e)}')

        def end(x, inward):
            f = lambda t: real(evaluate(a[0], w.copy(**{names[0]: t})))
            if math.isfinite(x):
                try:
                    return f(x)
                except (ValueError, ZeroDivisionError):
                    pass
            return numeric.limit(f, x, 0 if math.isinf(x) else inward)
        lo, hi = real(evaluate(a[1], w)), real(evaluate(a[2], w))
        way = 1 if hi > lo else -1
        return end(hi, -way) - end(lo, way)
    if t == 'deg':
        v = real(evaluate(a[0], w))
        return v if w.degrees else math.radians(v)
    if t == 'sub':
        if show(e) in w.values:
            return w.values[show(e)]
        name = a[0].args[0] if a[0].tag == 'atom' else None
        if name not in w.sequences:
            raise Unknown(show(e))
        k = real(evaluate(a[1], w))
        if abs(k - round(k)) > 1e-9:
            raise MathError('a term number must be a whole number')
        return w.sequences[name](int(round(k)))
    if t == 'group':
        inside = a[1]
        if a[0] == '|':
            return abs(evaluate(inside, w))
        if inside.tag == 'list':
            if a[0] == '[':
                raise MathError('an interval has no single value')
            parts = [evaluate(x, w) for x in inside.args]
            if len(parts) == 2 and is_angle(inside.args[1], w):
                z = cmath.rect(real(parts[0]), w.to_radians(real(parts[1])))
                return Vec(z.real, z.imag) if a[0] == '⟨' else z
            if len(parts) == 2 and a[0] == '(':
                return complex(real(parts[0]), real(parts[1]))
            return Vec(*parts)
        return evaluate(inside, w)
    if t == 'frac':
        return _divide(evaluate(a[0], w), evaluate(a[1], w))
    if t == 'root':
        return _root(evaluate(a[1], w), a[0], w)
    if t == 'pow':
        return _power(evaluate(a[0], w), evaluate(a[1], w), a[1], w)
    if t == 'unary':
        v = evaluate(a[1], w)
        s = {'+': 1, '-': -1, '±': w.sign, '∓': -w.sign}[a[0]]
        return v if s == 1 else _times(-1.0, v)
    if t == 'binary':
        op = a[0]
        if op in RELATIONS or op == '⇒':
            raise MathError(f'"{show(e)}" is a statement, not a value')
        p, q = evaluate(a[1], w), evaluate(a[2], w)
        if op == '·':
            return _times(p, q, dot=True)
        if op == '÷':
            return _divide(p, q)
        return _add(p, q, {'+': 1, '-': -1, '±': w.sign, '∓': -w.sign}[op])
    if t == 'join':
        fs, j, out = _flat(e), 0, 1.0
        while j < len(fs):
            v, j = _factor(fs, j, w)
            out = _times(out, v)
        return out
    raise MathError(f'"{show(e)}" is a list, not one value')


def value(text, world=None):
    return evaluate(parse(text) if isinstance(text, str) else text, world or World())


UNDEFINED = (ValueError, ZeroDivisionError, OverflowError, RecursionError)       # MathError is a ValueError. The last one is a rule that uses itself


# ---------------------------------------------------------------- comparing
def _ends(e, w):
    """What a value becomes at the two ends of what each rounded number in it stands for. '2.24' is anything from 2.235 to 2.245."""
    numbers = [x for x in walk(e) if is_number(x)]
    decimals = [x for x in numbers if '.' in x.args[0]]
    for x in decimals or numbers:
        text = x.args[0].replace(',', '')
        half = .5 * 10 ** -(len(text.split('.')[1]) if '.' in text else 0)
        ends = []
        for v in (float(text) + half, float(text) - half):
            w.nudge = {id(x): v}
            try:
                ends.append(evaluate(e, w))
            except (ValueError, ZeroDivisionError, OverflowError):          # log 0.0 has only one end
                pass
            finally:
                w.nudge = {}
        yield ends


def rounding_room(e, w):
    """How far a rounded value may be from the true one."""
    base = evaluate(e, w)
    return sum(max((gap(v, base) for v in ends), default=0.0) for ends in _ends(e, w)) * (1 + 1e-6) + 1e-9


def rounds_to(e, v, true, w):
    """Is v, the value of this tree, the true value with some rounding? Each number of a pair has its own room: (73.05, 76.96) is not (73.04, 76.96)."""
    pair = lambda x: x.v if isinstance(x, Vec) else (x.real, x.imag) if isinstance(x, complex) else (x,)
    base, want = pair(evaluate(e, w)), pair(true)
    if len(base) == 1 or not len(base) == len(want) == len(pair(v)):
        return gap(v, true) <= rounding_room(e, w)
    rooms = [0.0] * len(base)
    for ends in _ends(e, w):
        for k, b in enumerate(base):
            rooms[k] += max((abs(pair(x)[k] - b) for x in ends), default=0.0)
    return all(abs(p - q) <= room * (1 + 1e-6) + 1e-9 for p, q, room in zip(pair(v), want, rooms))


def compare(op, a_tree, b_tree, w):
    a, b = evaluate(a_tree, w), evaluate(b_tree, w)
    if op == '=':
        return close(a, b, w.tolerance)
    if op == '≈':
        return rounds_to(b_tree, b, a, w)
    if op == '≠':
        return not close(a, b, w.tolerance)
    a, b = real(a), real(b)
    slack = 1e-12 * max(1, abs(a), abs(b))
    return {'<': a < b, '>': a > b, '≤': a <= b + slack, '≥': a >= b - slack}[op]


def signs(*xs):
    """The two ways to read these trees when there is a ± in them."""
    return (1, -1) if any(x.tag in ('unary', 'binary') and x.args[0] in ('±', '∓') for e in xs for x in walk(e)) else (1,)


def holds(xs, ops, w):
    """Is the chain true in this world? With ±, both signs must work, or either one when x is a possible solution."""
    names = [a for x in xs for a in atoms(x)]
    w.complex = 'i' in names and 'i' not in w.values or w.kind == 'true' and any(isinstance(v, complex) and v.imag for v in w.values.values())
    results = []
    try:
        for w.sign in signs(*xs):
            results.append(all(compare(op, p, q, w) for op, p, q in zip(ops, xs, xs[1:])))
    finally:
        w.sign, w.complex = 1, False
    return any(results) if w.kind else all(results)


def every_value(e, w):
    """The values of a tree: two of them when it has a ±."""
    out = []
    w.complex = 'i' in atoms(e) and 'i' not in w.values
    try:
        for w.sign in signs(e):
            v = evaluate(e, w)
            if not any(close(v, u) for u in out):
                out.append(v)
    finally:
        w.sign, w.complex = 1, False
    return out


# ---------------------------------------------------------------- solving
def find_roots(f, lo, hi, steps=4000):
    """Every x from lo to hi where f(x) = 0, as far as a fine search can tell. f may be undefined in places."""
    def at(x):
        try:
            v = f(x)
            return v if math.isfinite(v) else None
        except UNDEFINED:
            return None

    def good(x, near):
        v = at(x)
        return v is not None and abs(v) <= 1e-7 * max(1.0, near)

    found = []

    def alone(x):
        """A real solution stands out: right next to it f is far bigger. 2^{x} is nearly 0 at -50, but so is everything near it."""
        v, d = abs(at(x) or 0.0), 1e-3 * max(1.0, abs(x))
        beside = [abs(y) for y in (at(x - d), at(x + d)) if y is not None]
        return not beside or max(beside) > 50 * v and max(beside) > 0

    def keep(x):
        for whole in (round(x), round(x * 12) / 12):                # a root found at 2.9999999996 is 3
            if abs(x - whole) < 1e-6 * max(1, abs(x)):
                v = at(whole)
                if v is not None and abs(v) < 1e-9 * max(1, abs(whole)):
                    x = float(whole)
                    break
        if lo - 1e-9 <= x <= hi + 1e-9 and alone(x) and not any(abs(x - y) <= 1e-6 * max(1, abs(x)) for y in found):
            found.append(x)

    h = (hi - lo) / steps
    xs = [lo + k * h for k in range(steps + 1)]
    ys = [at(x) for x in xs]
    for q in (1, 2, 3, 4):                                          # whole numbers and simple fractions, tried exactly
        for p in range(math.ceil(max(lo, -200) * q), math.floor(min(hi, 200) * q) + 1):
            v = at(p / q)
            if v is not None and abs(v) < 1e-11:
                keep(p / q)
    for x0, x1, y0, y1 in zip(xs, xs[1:], ys, ys[1:]):
        if y0 is None or y1 is None:
            continue
        if y0 == 0:
            keep(x0)
        elif y0 * y1 < 0:
            a, b, ya = x0, x1, y0
            for _ in range(100):
                m = (a + b) / 2
                ym = at(m)
                if ym is None:
                    break
                if ya * ym <= 0:
                    b = m
                else:
                    a, ya = m, ym
            if good((a + b) / 2, min(abs(y0), abs(y1))):
                keep((a + b) / 2)
    for k in range(1, steps):                                       # places where f touches 0 without crossing it
        y0, y1, y2 = ys[k - 1:k + 2]
        if None in (y0, y1, y2) or not (abs(y1) <= abs(y0) and abs(y1) <= abs(y2)) or y0 * y1 < 0 or y1 * y2 < 0:
            continue
        a, b = xs[k - 1], xs[k + 1]
        for _ in range(120):
            p, q = a + (b - a) / 3, b - (b - a) / 3
            yp, yq = at(p), at(q)
            if yp is None or yq is None:
                break
            if abs(yp) < abs(yq):
                b = q
            else:
                a = p
        m = (a + b) / 2
        v = at(m)
        if v is not None and abs(v) < 1e-10 * max(1.0, abs(y0), abs(y2)):
            keep(m)
    return sorted(found)


# ---------------------------------------------------------------- polynomials (to see if something is fully factored)
def polynomial(e):
    """{((letter, power), ...): coefficient} if the tree is a polynomial, else None."""
    t, a = e.tag, e.args
    if t == 'atom':
        if is_number(e):
            return {(): Fraction(a[0].replace(',', ''))}
        return {((a[0], 1),): Fraction(1)} if a[0] not in FUNCTIONS else None
    if t == 'group' and a[0] in '([' and a[1].tag != 'list':
        return polynomial(a[1])
    if t == 'unary' and a[0] in '+-':
        p = polynomial(a[1])
        return p and {m: (c if a[0] == '+' else -c) for m, c in p.items()}
    if t == 'binary' and a[0] in '+-':
        p, q = polynomial(a[1]), polynomial(a[2])
        if p is None or q is None:
            return None
        out = dict(p)
        for m, c in q.items():
            out[m] = out.get(m, 0) + (c if a[0] == '+' else -c)
        return {m: c for m, c in out.items() if c}
    if t == 'join' or (t == 'binary' and a[0] == '·'):
        p, q = polynomial(a[-2]), polynomial(a[-1])
        return None if p is None or q is None else _poly_times(p, q)
    if t == 'frac':
        p, q = polynomial(a[0]), exact(a[1])
        return None if p is None or not q else {m: c / q for m, c in p.items()}
    if t == 'pow':
        p, k = polynomial(a[0]), exact(a[1])
        if p is None or k is None or k.denominator != 1 or not 0 <= k <= 12:
            return None
        out = {(): Fraction(1)}
        for _ in range(int(k)):
            out = _poly_times(out, p)
        return out
    return None


def _poly_times(p, q):
    out = {}
    for (m1, c1), (m2, c2) in itertools.product(p.items(), q.items()):
        powers = dict(m1)
        for name, k in m2:
            powers[name] = powers.get(name, 0) + k
        m = tuple(sorted(powers.items()))
        out[m] = out.get(m, 0) + c1 * c2
    return {m: c for m, c in out.items() if c}
