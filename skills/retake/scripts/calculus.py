"""The calculus part of the checker: derivatives, integrals, limits, related rates, and biggest and smallest values.

Everything is worked out with numbers (numeric.py), not with the rules of calculus, so the check does not depend on the
rules used in the key. In the worked steps x stands for several different numbers at once: a line like f'(x) = 2x must be
true for all of them, and a line like 2x - 6 = 0 is an equation that the next x = 3 has to solve.
"""
import math
import re

import mathread as M
import numeric
from mathread import Expr, MathError, Unknown, chain, close, letters, nice, parse, show, statements

CLOSE = 1e-6                                                        # how closely two worked out values have to agree
NOT_THERE = re.compile(r'does not exist|doesn.t exist|\bDNE\b|diverge|no limit|undefined', re.I)
FROM_TO = r'(?: from (.+) to (.+))?'


def as_list(x):
    return [] if x is None else list(x) if isinstance(x, (list, tuple)) else [x]


def function_name(e):
    """('f', 'x') if the tree is f(x), a function with a letter in it. Else None."""
    if e.tag == 'join' and e.args[0].tag == 'atom' and e.args[1].tag == 'group' and e.args[1].args[0] == '(':
        name, inside = e.args[0].args[0], e.args[1].args[1]
        if re.fullmatch("[A-Za-z]", name) and inside.tag == 'atom' and not M.is_number(inside) and inside.args[0] not in ('e', 'π', '∞'):
            return name, inside.args[0]
    return None


def rename(e, old, new):
    """The same tree with one letter called something else."""
    if e.tag == 'atom':
        return Expr('atom', new) if e.args[0] == old else e
    return Expr(e.tag, *(rename(x, old, new) if isinstance(x, Expr) else x for x in e.args))


def has_open_integral(e):
    return any(x.tag == 'int' and x.args[1] is None for x in M.walk(e))


def uses_calculus(texts):
    for t in texts:
        try:
            if M.has_calc(parse(str(t))):
                return True
        except MathError:
            pass
    return False


class Calculus:
    """Used by PartCheck in check.py."""

    def set_up_calculus(self):
        self.free = None                                            # the letter that varies, once a check has said so
        self.loose = set()                                          # it, and other letters that can be any number
        self.at, self.at_row = [], None                             # after a line like x = 2: that number, and the line it is on
        self.implicit = False                                       # a curve like x^{2} + y^{2} = 25
        self.everywhere = []                                        # every number that x has been set to
        self.points = []                                            # the point of a problem about one point on a curve
        self.others = []                                            # on a tangent line, y is not the y of the curve
        self.twins = {}                                             # the other y of "y = x^{2} is parallel to y = 4x + 1": {'y': [4x + 1]}
        self.pending, self.solved = [], False                       # equations that wait for an x = ...
        self.equations = []                                         # all of them, to see which were never solved
        self.said = {}                                              # "the curves meet at x = 0 and x = 2", said under a step
        self.constants = []                                         # values that C must have had in the lines so far
        self.integrand = None
        self.unfinished = None                                      # h(t) = ∫ ... : h gets its formula from the line after it
        self.tries = []
        self.joined = False
        self.row = 0

    # ---------------------------------------------------------------- worlds with different values of x
    def varying(self, world, var, trees, within=None, count=6):
        """Copies of this world with different values of x, where everything in `trees` can be worked out."""
        trees = trees + [b for _, b in self.bodies.values()]
        if self.degrees and any(a in M.TRIG or a.startswith('arc') for t in trees for a in M.atoms(t)):
            raise MathError('calculus with trig functions needs radians: set "angles" to "radians"')
        inside = {v for v, _ in self.bodies.values()}
        known = set(world.values) | set(world.functions) | set(world.depends) | set(M.FUNCTIONS) | {var, 'e', 'i', 'C'} | inside
        extra = {n for t in trees for n in letters(t) if n.rstrip("'") not in known and not M.DIFFERENTIAL.fullmatch(n)}
        world = world.copy(**{n: self.random.uniform(.5, 2.5) for n in sorted(extra)})
        if var != 'x' and 'x' not in world.values and 'x' in inside:
            world.values['x'] = self.random.uniform(.5, 2.5)
            self.loose.add('x')
        out = []
        for k in range(400):
            if len(out) == count:
                break
            lo, hi = within or ((.3, 2.7) if k % 2 == 0 else (-2.7, -.3))
            if k >= 60 and not within:
                lo, hi = [(-12, 12), (-1, 1), (-.2, .2), (-100, 100)][k % 4]
            v = self.random.uniform(lo, hi)
            near = .05 * min(3.0, hi - lo)
            near = v + near if v + near < hi else v - near
            w = world.copy(**{var: v, 'd' + var: .7})
            w.free, w.tolerance, w.base = var, CLOSE, {var: near}
            try:
                for u in (v, near):
                    there = w.move(var, u)
                    if not all(math.isfinite(M.real(M.evaluate(t, there))) for t in trees if letters(t) <= set(there.values) | set(M.FUNCTIONS) | {'e'}):
                        raise ValueError
                    for name in w.depends:
                        (w.values if u == v else w.base)[name] = there.values[name]
            except (Unknown, *M.UNDEFINED):
                continue
            out.append(w)
        if len(out) < 2:
            raise MathError('nothing here is defined at the values of ' + var + ' that were tried')
        return out

    def body_letter(self, default='x'):
        """The x of the functions that the check was given."""
        return next(iter(self.bodies.values()))[0] if self.bodies else default

    def use_varying(self, worlds):
        """The worlds that the worked steps are checked in. A second check on the same part adds what it knows."""
        if self.free is None:
            old, self.worlds, self.free = self.worlds[0], worlds, worlds[0].free
            self.loose.add(self.free)
            worlds = [old]
        for w in self.worlds:
            for mine, extra in ((w.values, worlds[0].values), (w.functions, worlds[0].functions), (w.depends, worlds[0].depends)):
                for k, v in extra.items():
                    mine.setdefault(k, v)

    # ---------------------------------------------------------------- the checks
    def check_derivative(self, c):
        """Compare the answer with the slope of the function, worked out with numbers."""
        text, var, order = c['of'], c.get('for', 'x'), int(c.get('order', 1))
        world = self.define(c.get('given'))
        xs, ops = chain(parse(text))
        call = function_name(xs[0])
        point = self.read_point(c.get('at'), world)
        curve_letter = 'y'
        if ops == ['='] and call and call[0] not in world.functions:
            (name, var), body = call, xs[1]
            self.define_function(world, name, var, body)
            target = xs[0]
        elif ops == ['='] and xs[0].tag == 'atom' and xs[0].args[0] not in letters(xs[1]) | {var}:
            curve_letter, body, target = xs[0].args[0], xs[1], xs[0]
            world.depends[curve_letter] = body
            self.define_function(world, curve_letter, var, body, note=False)        # y(2) is the y at x = 2
        elif not ops:
            body = target = xs[0]
        elif ops == ['=']:
            others = sorted((letters(xs[0]) | letters(xs[1])) - {var, 'e'} - set(world.values))
            curve_letter = 'y' if 'y' in others else others[0] if len(others) == 1 else None
            if curve_letter is None:
                raise MathError(f'"{text}" should have {var} and y in it')
            body, target = None, Expr('atom', curve_letter)
        else:
            raise MathError(f'can\'t take a derivative of "{text}"')
        if body is not None:
            worlds = self.varying(world, var, [body])
            if point:
                self.points = [worlds[0].move(var, point[0])]
        else:
            self.implicit = True
            worlds, self.points = self.on_curve(world, xs, var, curve_letter, point, text)
        self.use_varying(worlds)
        given = [text] + as_list(c.get('given')) + as_list(None if c.get('at') is None else str(c['at']))
        if c.get('tangent') or c.get('normal'):
            if not point:
                raise KeyError('at')
            here = self.points[0]
            x0, y0, m = point[0], M.real(M.evaluate(target, here)), here.slope(target)
            self.compare_line(c, var, curve_letter, x0, y0, m)
            return self.source(*given)
        if point:
            here = self.points[0]
            true = here.slope(target, order)
            for s in self.chosen(c, 1):
                self.compare_answer(s, true, c.get('round'), here)
            self.say(f'slope at {var} = {nice(point[0])}' if order == 1 else f'derivative number {order} at {var} = {nice(point[0])}')
            return self.source(*given)
        for s in self.chosen(c, 1):
            done = [x for x in chain(parse(s))[0] if not M.has_calc(x)]
            if not done:
                self.out.fail(f'"{s}" still has a derivative in it')
            for x in done:
                self.same_everywhere(x, lambda w: w.slope(target, order), var, 'the derivative')
            for form in as_list(c.get('form')):
                self.check_form(form, done[-1])
        self.say(f'compared at {len(self.worlds)} values of {var}')
        return self.source(*given)

    def same_everywhere(self, x, truth, var, what):
        """Does this answer have the true value at every x that was tried?"""
        tried = 0
        for w in self.worlds:
            try:
                want = truth(w)
            except M.UNDEFINED:
                continue
            tried += 1
            try:
                got = M.real(M.evaluate(x, w))
            except M.UNDEFINED:
                got = None
            if got is None or not close(got, want, CLOSE):
                hint = ' (does a log need | |?)' if got is None and 'ln' in M.atoms(x) else ''
                self.out.fail(f'{show(x)} is not {what}: at {var} = {w.values[var]:.4g} it is {"undefined" if got is None else nice(got)}, '
                              f'and it should be {nice(want)}{hint}')
                return
        if not tried:
            raise MathError(f'{what} could not be worked out anywhere')

    def read_point(self, at, world):
        """'3' -> (3,)  'x = 3' -> (3,)  '(3, 4)' -> (3, 4)"""
        if at is None:
            return None
        e = chain(parse(str(at)))[0][-1]
        parts = e.args[1].args if e.tag == 'group' and e.args[1].tag == 'list' else (e,)
        return tuple(M.real(M.evaluate(x, world)) for x in parts)

    def on_curve(self, world, xs, var, dep, point, text):
        """Points on a curve like x^{2} + y^{2} = 25, where y moves along the curve when x changes."""
        def off(w, y):
            w.values[dep] = y
            return M.real(M.evaluate(xs[0], w)) - M.real(M.evaluate(xs[1], w))

        def follow(w):
            y, w = w.values[dep], w.copy()
            w.depends = {}
            for _ in range(60):
                h = 1e-5 * max(1.0, abs(y))
                v = off(w, y)
                slope = (off(w, y + h) - off(w, y - h)) / (2 * h)
                if slope == 0:
                    raise ValueError(f'the curve has no slope at {var} = {nice(w.values[var])}')
                y -= v / slope
                if abs(v / slope) < 1e-15 * max(1.0, abs(y)):
                    break
            return y

        def there(x, y):
            w = world.copy(**{var: x, dep: y, 'd' + var: .7})
            w.free, w.tolerance = var, CLOSE
            w.depends[dep] = follow
            return w
        at = []
        if point:
            if len(point) != 2:
                raise MathError(f'"at" needs the whole point for a curve like this: "at": "(3, 4)"')
            w = world.copy(**{var: point[0]})
            if abs(off(w, point[1])) > 1e-7:
                self.out.fail(f'the point is not on {text}')
            at = [there(*point)]
        out = []
        for k in range(120):
            if len(out) == 4:
                break
            x = self.random.uniform(-3, 3) if k < 60 else self.random.uniform(-15, 15)
            w = world.copy(**{var: x})
            ys = [y for y in M.find_roots(lambda y: off(w, y), -20, 20, 300) if abs(y) > .05]
            if ys:
                w = there(x, self.random.choice(ys))
                try:
                    if abs(w.slope(Expr('atom', dep))) < 50:
                        out.append(w)
                except M.UNDEFINED:
                    pass
        if not out:
            raise MathError(f'no points were found on {text}')
        return out, at

    def compare_line(self, c, var, dep, x0, y0, m):
        """The answer is the tangent line (or the normal line) at this point."""
        kind = 'normal' if c.get('normal') else 'tangent'
        if kind == 'normal':
            m = math.inf if abs(m) < 1e-9 else -1 / m
        line = [(x0, y0 + d) for d in (-2, 0, 1.5, 3)] if math.isinf(m) else [(x0 + d, y0 + m * d) for d in (-2, 0, 1.5, 3)]
        off = [(x0 + 1.1, y0 + (0 if math.isinf(m) else m * 1.1) + (0 if math.isinf(m) else .9))]
        s = self.chosen(c, 1)[0]
        xs, ops = chain(parse(s))
        if '=' not in ops or not any(letters(x) & {var, dep} for x in xs):
            raise MathError(f'write the line like ${dep} = 2{var} + 1$')

        def fits(p):
            w = self.points[0].copy(**{var: p[0], dep: p[1]})
            w.depends, w.free = {}, None
            return M.holds(xs, ops, w)
        if not all(fits(p) for p in line) or any(fits(p) for p in off):
            self.out.fail(f'{s} is not the {kind} line: it goes through ({nice(x0)}, {nice(y0)}) with '
                          + ('no slope (it is vertical)' if math.isinf(m) else f'slope {nice(m)}'))
        for x, y in line:
            w = self.points[0].copy(**{var: x, dep: y})
            w.depends = {k: v for k, v in w.depends.items() if k != dep}
            self.others.append(w)
        self.say(f'{kind} line at {var} = {nice(x0)}')

    def check_integral(self, c):
        """With ends, work the integral out. Without, the derivative of the answer must be what is inside."""
        text = c['integral']
        tree = parse(text)
        if tree.tag != 'int' or tree.args[1] is not None:
            if not any(x.tag == 'int' for x in M.walk(tree)):
                raise MathError(f'"{text}" has no integral in it: write it like ∫ 2x dx')
            return self.check_value({**{k: v for k, v in c.items() if k != 'integral'}, 'expression': text})
        world, var, inside = self.define(c.get('given')), tree.args[0], tree.args[3]
        self.integrand = inside
        self.use_varying(self.varying(world, var, [inside]))
        for s in self.chosen(c, 1):
            done = [x for x in chain(parse(s))[0] if not has_open_integral(x)]
            if not done:
                self.out.fail(f'"{s}" still has an integral in it')
                continue
            if not any(re.fullmatch(r'C|C_\{\d\}|K|c', n) for n in letters(done[-1])):
                self.out.fail(f'{show(done[-1])} needs "+ C"')
            for x in done:
                self.antiderivative(x, inside, var)
        self.say(f'took the derivative at {len(self.worlds)} values of {var}')
        return self.source(text, *as_list(c.get('given')))

    def antiderivative(self, x, inside, var):
        extra = {n: 1.3 for n in letters(x) - {'e'} if n not in self.worlds[0].values}
        for w in self.worlds:
            want = M.real(M.evaluate(inside, w))
            try:
                got = w.copy(**extra).slope(x)
            except M.UNDEFINED:
                got = None
            if got is None or not close(got, want, CLOSE):
                hint = ' (does a log need | |?)' if got is None and 'ln' in M.atoms(x) else ''
                self.out.fail(f'the derivative of {show(x)} is not {show(inside)}: at {var} = {w.values[var]:.4g} it is '
                              f'{"undefined" if got is None else nice(got)}, and it should be {nice(want)}{hint}')
                return

    def steps_for(self, world, tree):
        """After the answer is known: worlds for the worked steps of a problem with this expression in it."""
        found = next((x for x in M.walk(tree) if x.tag in ('lim', 'int', 'diff')), None)
        var, trees, within = self.body_letter(), [], None
        if found:
            var, trees = found.args[0], [found.args[1] if found.tag == 'diff' else found.args[3]]
            if found.tag == 'lim':                                  # (3 + 1/x)/2 = (3 + 0)/2 puts in the end of the limit
                self.everywhere.append((var, M.real(M.evaluate(found.args[1], world))))
            if found.tag == 'int' and found.args[1]:
                ends = [M.real(M.evaluate(x, world)) for x in found.args[1:3]]
                lo, hi = min(ends), max(ends)
                if hi > lo and math.isfinite(hi - lo):
                    within = (lo, hi)
                elif math.isfinite(lo):
                    within = (lo, lo + 4)
                elif math.isfinite(hi):
                    within = (hi - 4, hi)
                self.integrand = found.args[3]
        self.use_varying(self.varying(world, var, trees, within))

    def value_or_none(self, tree, world, c):
        """The value, or None when the problem is about a limit or integral that does not exist and it really doesn't."""
        if not c.get('does_not_exist'):
            return M.evaluate(tree, world)
        try:
            v = M.evaluate(tree, world)
        except numeric.Unsettled:
            v = None
        if v is not None and math.isfinite(M.real(v)):
            self.out.fail(f'{show(tree)} does exist: it is {nice(v)}')
        if not NOT_THERE.search(self.part['answer']):
            self.out.fail('the answer should say that it does not exist (or that the integral diverges)')
        self.say('does not exist')
        return None

    # ---------------------------------------------------------------- "maximum of f from 0 to 4", for the find check
    def phrase(self, what, world):
        """The values of something written in words, or None if it is not one of these."""
        def fn(name):
            if name not in world.functions:
                raise Unknown(name)
            return lambda v: M.real(world.functions[name](v))

        def ends(a, b):
            return (M.real(M.value(a, world)), M.real(M.value(b, world))) if a else (-50.0, 50.0)
        m = re.fullmatch(r'(maximum|minimum) of (\w)' + FROM_TO, what)
        if m and m[3]:
            return [numeric.extreme(fn(m[2]), *ends(m[3], m[4]), 1 if m[1] == 'maximum' else -1)[1]]
        m = re.fullmatch(r'where (\w) is (largest|smallest)' + FROM_TO, what)
        if m and m[3]:
            return [numeric.extreme(fn(m[1]), *ends(m[3], m[4]), 1 if m[2] == 'largest' else -1)[0]]
        m = re.fullmatch(r'where (\w) has a local (maximum|minimum)' + FROM_TO, what) or \
            re.fullmatch(r'(?=local \w+ of (\w))local (maximum|minimum) of \w' + FROM_TO, what)
        if m:
            f, (lo, hi), sign = fn(m[1]), ends(m[3], m[4]), 1 if m[2] == 'maximum' else -1
            at = [x for x in self.turns(f, 1, lo, hi) if sign * f(x) > max(sign * f(x - 1e-3), sign * f(x + 1e-3))]
            return at if what.startswith('where') else sorted({round(f(x), 10) for x in at})
        m = re.fullmatch(r'where (\w) has an inflection point' + FROM_TO, what)
        if m:
            f, (lo, hi) = fn(m[1]), ends(m[2], m[3])
            return [x for x in self.turns(f, 2, lo, hi) if numeric.derivative(f, x - 1e-2, 2) * numeric.derivative(f, x + 1e-2, 2) < 0]
        if re.search(r'maximum|minimum|largest|smallest|inflection', what):
            raise MathError(f'can\'t read "{what}": see the find check in checks.md for the ways to write it')
        return None

    @staticmethod
    def turns(f, order, lo, hi):
        return [x for x in M.find_roots(lambda x: numeric.derivative(f, x, order, False), lo, hi, 1000) if lo < x < hi]

    def compare_list(self, texts, wants, digits, world, what):
        """The answer gives exactly these values, in any order."""
        got = []
        for s in texts:
            for xs, ops in statements(parse(s)):
                last = xs[-1]
                got += [(v, M.rounding_room(last, world) if ops[-1:] == ['≈'] or digits is not None and '.' in show(last) else None, show(last))
                        for v in M.every_value(last, world)]
        fits = lambda g, v: M.gap(g[0], v) <= g[1] if g[1] is not None else close(g[0], v, CLOSE)
        for v in wants:
            if not any(fits(g, v) for g in got):
                self.out.fail(f'{what}: the key is missing {nice(v)}')
        for g in got:
            if not any(fits(g, v) for v in wants):
                self.out.fail(f'{what}: the key says {g[2]}, but it should be {", ".join(nice(v) for v in wants) or "none"}')

    # ---------------------------------------------------------------- an answer that fits a differential equation
    def fits_calculus(self, c, given, conditions):
        """The answer is a function: put it into equations like F'(x) = 2x, dy/dx = 2xy and y(0) = 3."""
        world, var = self.define(given), None
        for s in self.chosen(c):
            for xs, ops in statements(parse(s)):
                call = function_name(xs[0])
                if ops[:1] != ['='] or not (call or xs[0].tag == 'atom'):
                    continue
                body = rename(xs[-1], 'C', 'C_{key}')
                name = call[0] if call else xs[0].args[0]
                inside = letters(body) - set(world.values) - {'e', 'C_{key}'}
                var = c.get('for') or (call[1] if call else next(iter(sorted(inside)), 'x'))
                world.values['C_{key}'] = 1.7
                self.define_function(world, name, var, body)
                world.depends[name] = body
                general = 'C_{key}' in letters(body)
                if not general and re.search(r'\bgeneral\b', self.part['ask'] + (self.problem.get('lead') or ''), re.I):
                    self.out.fail('the general solution needs a constant C')
        if var is None:
            raise MathError('write the answer like $y = ...$ or $F(x) = ...$')
        self.use_varying(self.varying(world, var, []))
        for text in conditions:
            xs, ops = chain(parse(text))
            if not ops:
                raise MathError(f'"{text}" is not an equation')
            if not all(M.holds(xs, ops, w) for w in self.worlds):
                self.out.fail(f'the answer does not fit {text}')
        self.say(f'fits {len(conditions)} condition{"s" * (len(conditions) != 1)} at {len(self.worlds)} values of {var}')
        return self.source(*given, *conditions)

    # ---------------------------------------------------------------- related rates
    def check_rates(self, c):
        """Related rates: every letter's value at that moment, then every rate, from the equations between the letters."""
        equations, given = as_list(c['equations']), as_list(c['given'])
        world, rates, time = self.world(), {n: 0.0 for n in as_list(c.get('constant'))}, 't'
        if self.degrees and any(a in M.TRIG for t in equations for a in M.atoms(parse(t))):
            raise MathError('calculus with trig functions needs radians: set "angles" to "radians"')
        for text in given:
            xs, ops = chain(parse(text))
            if ops != ['=']:
                raise MathError(f'"{text}" should be like "x = 6" or "dx/dt = 2"')
            if xs[0].tag == 'frac' and M.is_differential(xs[0].args[0]):
                rates[xs[0].args[0].args[0][1:]] = M.real(M.evaluate(xs[1], world))
                time = xs[0].args[1].args[0][1:]
            else:
                world.values[show(xs[0])] = M.evaluate(xs[1], world)
        rows = [chain(parse(t)) for t in equations]
        if any(ops != ['='] for _, ops in rows):
            raise MathError('every one of the "equations" needs one equals sign')
        names = sorted(set().union(*(letters(x) for xs, _ in rows for x in xs)) - {'e'})

        def off(xs, w):
            return M.real(M.evaluate(xs[0], w)) - M.real(M.evaluate(xs[1], w))
        for _ in names:                                             # what is each letter at that moment?
            for (xs, _), text in zip(rows, equations):
                left = [n for n in names if n not in world.values and n in letters(xs[0]) | letters(xs[1])]
                if len(left) == 1:
                    found = [r for r in M.find_roots(lambda v: off(xs, world.copy(**{left[0]: v})), 0, 2000) if r > 1e-9]
                    if len(found) != 1:
                        raise MathError(f'{text} gives {len(found)} positive values for {left[0]}: add {left[0]} to "given"')
                    world.values[left[0]] = found[0]
        lost = [n for n in names if n not in world.values]
        if lost:
            raise MathError(f'there is no way to work out {lost[0]} at that moment: add it to "given"')
        for (xs, _), text in zip(rows, equations):
            if abs(off(xs, world)) > 1e-6 * max(1.0, abs(M.real(M.evaluate(xs[0], world)))):
                self.out.fail(f'the numbers in "given" do not fit {text}')
        unknown = [n for n in names if n not in rates]
        table = []                                                  # one linear equation between the rates for each equation
        for xs, _ in rows:
            slope = {n: numeric.derivative(lambda v: off(xs, world.copy(**{n: v})), M.real(world.values[n]), 1, False) for n in names}
            table.append([slope[n] for n in unknown] + [-sum(slope[n] * rates[n] for n in names if n in rates)])
        for n, v in zip(unknown, self.solve_table(table, len(unknown))):
            rates[n] = v
        world.free, world.tolerance = time, CLOSE
        world.values.update({'d' + n: v for n, v in rates.items()}, **{time: 0.0, 'd' + time: 1.0})
        for n in names:
            world.depends[n] = lambda w, n=n, v=M.real(world.values[n]): v + rates[n] * w.values[time]
        finds = as_list(c['find'])
        texts = self.chosen(c, len(finds))
        if len(texts) != len(finds):
            raise MathError(f'it looks for {len(finds)} answers, but the key has {len(texts)}')
        for what, s in zip(finds, texts):
            self.compare_answer(s, M.evaluate(parse(what), world), c.get('round'), world, f'{what}: ')
        self.use([world])
        self.say('at that moment ' + ', '.join(f'{n} = {nice(world.values[n])}' for n in names))
        return self.source(*equations, *given)

    @staticmethod
    def solve_table(rows, n):
        """Solves a few linear equations. Each row is the coefficients, then the right side."""
        rows, done = [r[:] for r in rows], 0
        for k in range(n):
            best = max(range(done, len(rows)), key=lambda j: abs(rows[j][k]), default=None)
            if best is None or abs(rows[best][k]) < 1e-9:
                raise MathError('there are not enough equations for the rates: add one, or list the letters that don\'t change in "constant"')
            rows[done], rows[best] = rows[best], rows[done]
            rows[done] = [v / rows[done][k] for v in rows[done]]
            for j, r in enumerate(rows):
                if j != done:
                    rows[j] = [a - r[k] * b for a, b in zip(r, rows[done])]
            done += 1
        if any(abs(r[n]) > 1e-6 for r in rows[done:]):
            raise MathError('the equations and the given rates don\'t agree')
        return [rows[k][n] for k in range(n)]

    # ---------------------------------------------------------------- the worked steps
    def varies(self, e):
        """Does the value of this change with x?"""
        changes = self.loose | set(self.worlds[0].depends)
        return any(n.rstrip("'") in changes or M.DIFFERENTIAL.fullmatch(n) and n[1:] in changes for n in letters(e))

    def has_derivative(self, e):
        """Is there an f'(x), dy/dx, d/dx(...), limit or integral in it?"""
        return M.has_calc(e)

    def true_in(self, op, p, q, w):
        """Is p = q true in this world? None when it is undefined there."""
        try:
            if op in '=≈' and (has_open_integral(p) or has_open_integral(q)):   # two antiderivatives can differ by a constant
                start = w.move(w.free, w.base[w.free])
                rise = [M.real(M.evaluate(x, w)) - M.real(M.evaluate(x, start)) for x in (p, q)]
                return close(*rise, CLOSE)
            return M.holds([p, q], [op], w)
        except M.UNDEFINED:
            return None

    def fact(self, op, p, q):
        """'true', 'false', 'equation' (true for some x only), or why it can't be checked."""
        first = self.worlds[0]
        has_c = 'C' in letters(p) | letters(q) and 'C' not in first.values
        seen = [self.true_in(op, p, q, w.copy(C=1.37) if has_c else w) for w in self.worlds]
        if False not in seen and True in seen:
            return 'true'
        if has_c and False in seen:
            return 'true' if op in '=≈' and self.find_constant(p, q) else 'false'
        vary = self.varies(p), self.varies(q)
        if not any(vary):
            return 'false' if False in seen or self.one_side_only(p, q) else 'undefined'
        whole = M.is_differential(p) and p.args[0][1:] in first.depends      # du = 2x dx is never an equation to solve
        firm = all(vary) and (self.joined or whole or self.has_derivative(p) != self.has_derivative(q))
        if firm and False in seen:
            return 'false'
        if self.others and not self.has_derivative(p) and not self.has_derivative(q) and all(self.true_in(op, p, q, w) for w in self.others):
            return 'true'
        fresh = self.at and self.at_row == (self.where, self.row)
        near = [] if all(vary) and not self.implicit else self.points + [self.set_to(v) for v in self.everywhere]
        if fresh:                                                   # f(x) = 2x + 1 has to fit more than an x that was named somewhere
            near = self.points + [self.set_to(v) for v in self.at]
        if any(self.true_in(op, p, q, w) for w in near) and not (self.others and all(vary)):
            return 'true'
        if op in '<>≤≥≠':
            return 'a condition, not a fact'
        if False not in seen:
            return 'undefined'
        return 'false' if fresh or self.implicit and self.has_derivative(Expr('binary', op, p, q)) else 'equation'

    def one_side_only(self, p, q):
        """One side has a value and the other has none, like a limit that doesn't exist. ln 0 = -∞ is left alone."""
        found = []
        for x in (p, q):
            try:
                found.append(M.real(M.evaluate(x, self.worlds[0])))
            except M.UNDEFINED:
                pass
        return len(found) == 1 and math.isfinite(found[0])

    def set_to(self, setting):
        name, v = setting
        return self.worlds[0].move(name, v)

    def find_constant(self, p, q):
        """ln|y| = x^{2} + C: is there one value of C that makes this true at every x?"""
        found = []
        moves = self.varies(p) or self.varies(q)
        for w in self.worlds if moves else self.worlds[:1]:
            def off(v):
                there = w.copy(C=v)
                return M.real(M.evaluate(p, there)) - M.real(M.evaluate(q, there))
            root = None
            for start in (1.0, -1.0, .2, 4.0, -4.0):
                v = start
                try:
                    for _ in range(80):
                        h = 1e-6 * max(1.0, abs(v))
                        slope = (off(v + h) - off(v - h)) / (2 * h)
                        step = off(v) / slope
                        v -= step
                        if abs(step) < 1e-12 * max(1.0, abs(v)):
                            root = v
                            break
                except M.UNDEFINED:
                    continue
                if root is not None:
                    break
            if root is None:
                return False
            found.append(root)
        if any(abs(v - found[0]) > 1e-5 * max(1.0, abs(v)) for v in found):
            return False
        if not moves and self.constants and not self.known_constant(found[0]):
            return False
        self.constants.append(found[0])
        return True

    def known_constant(self, v):
        return any(abs(v - u) <= 1e-5 * max(1.0, abs(u)) for u in self.constants)

    def calculus_line(self, xs, ops, text, where, skip, wait, work, soft):
        """One statement in a worked step, when x can be any number."""
        if '→' in ops or any(a in ('…', '?', '△', '∠') for e in xs for a in M.atoms(e)):
            return skip('can\'t be worked out')
        self.where = where
        if M.is_differential(xs[0]) and xs[0].args[0][1:] != self.free and not self.late:
            self.later.append((xs, ops, text, where, skip, work, soft))
            return None                                             # dv = e^{x} dx can come before "so v = e^{x}"
        worlds, name = self.worlds, show(xs[0]) if xs[0].tag in ('atom', 'sub') and letters(xs[0]) else None
        plain_name = name and not name.endswith("'") and not M.DIFFERENTIAL.fullmatch(name) and name not in 'ei'
        try:
            if plain_name and where == 'ask' and ops == ['='] and name in worlds[0].values and self.varies(xs[1]) and self.fact('=', *xs) != 'true':
                self.twins.setdefault(name, []).append(xs[1])       # y stays what it was
                return None
            if name in self.loose and ops[0] in '=≈' and not self.varies(xs[1]) and 'C' not in letters(xs[1]):
                self.put_in(name, xs, ops, where, work and not soft)
                xs, ops = xs[1:], ops[1:]
            elif plain_name and ops[0] == '=' and name == 'C':
                self.set_constant(xs[1], text, where, soft)
                xs, ops = xs[1:], ops[1:]
            elif plain_name and ops[0] == '=' and (name not in worlds[0].values or name in self.guessed):
                if name in self.guessed and self.fact('=', xs[0], xs[1]) == 'true':
                    self.out.true += 1
                elif any(show(xs[1]) == show(body) for body in self.twins.get(name, [])):
                    self.out.true += 1
                elif name in self.guessed and name in worlds[0].depends and not self.varies(xs[1]):
                    self.settle('=', xs[0], xs[1], text, where, skip, work, soft)
                else:                                               # a new letter, like u = x^{2} + 1 or m = 6
                    self.new_letter(name, xs[1])
                xs, ops = xs[1:], ops[1:]
            elif ops[0] == '=' and function_name(xs[0]) and function_name(xs[0])[0] not in worlds[0].functions:
                fn, var = function_name(xs[0])
                done = next((x for x in xs[1:] if not has_open_integral(x)), None)
                self.unfinished = (fn, var) if done is None else None               # h(t) = ∫ 2t dt = t^{2} + C: h is the last one, with its C
                for w in worlds:
                    self.define_function(w, fn, var, done or xs[1], note=False)
                if fn == 'F' and self.integrand is not None and var == self.free:
                    self.settle('=', Expr('join', Expr('atom', "F'"), xs[0].args[1]), self.integrand, f'F\'({var}) = {show(self.integrand)}',
                                where, skip, work, soft)
                xs, ops = xs[1:], ops[1:]
            if self.unfinished and self.joined and not has_open_integral(xs[-1]):
                for w in worlds:
                    self.define_function(w, *self.unfinished, xs[-1], note=False)
                self.unfinished = None
            both = [self.varies(x) for x in xs]
            for k, (op, p, q) in enumerate(zip(ops, xs, xs[1:])):
                old = self.joined
                self.joined = old and k == 0 or len(xs) > 2 and both[k] and both[k + 1] and k + 2 < len(xs)
                try:
                    self.settle(op, p, q, text, where, skip, work, soft)
                finally:
                    self.joined = False
        except Unknown as err:
            wait(f'no value for {err}')
        except M.UNDEFINED as err:
            skip(str(err) or 'undefined')

    def settle(self, op, p, q, text, where, skip, work, soft):
        found = self.fact(op, p, q)
        if found == 'true' or self.true_for_twin(op, p, q):
            self.out.true += 1
        elif found == 'false':
            if not soft:
                w = next((w for w in self.worlds if self.true_in(op, p, q, w.copy(C=1.37)) is False), self.worlds[0])
                self.out.fail(f'{where}: "{text}" is not true' + self.sides([p, q], [op], w))
        elif found == 'equation' and work and not soft:
            if self.solved:
                self.pending, self.solved = [], False
            self.equations.append({'where': where, 'row': (where, self.row), 'text': text, 'sides': (p, q), 'used': False,
                                 'both': self.varies(p) and self.varies(q), 'skip': skip})
            self.pending.append(self.equations[-1])
        elif found != 'equation':
            skip(found)
        elif where != 'ask':
            skip('true for some values only')

    def true_for_twin(self, op, p, q):
        """Is this line about the other curve in the problem, which is also called y?"""
        used = {n.rstrip("'") for n in letters(p) | letters(q)}
        for name, body in [(name, body) for name, bodies in self.twins.items() for body in bodies if {name, 'd' + name} & used]:
            old, guessed = self.worlds, dict(self.guessed)
            self.worlds = [w.copy() for w in old]
            for w in self.worlds:
                w.base = dict(w.base)
            try:
                self.new_letter(name, body)
                if self.fact(op, p, q) == 'true':
                    return True
            finally:
                self.worlds, self.guessed = old, guessed
        return False

    def new_letter(self, name, body):
        moves = self.varies(body)
        vals = [M.evaluate(body, w) for w in self.worlds]
        starts = [M.evaluate(body, w.move(w.free, w.base[w.free])) for w in self.worlds] if moves and self.worlds[0].base else None
        self.guessed[name] = self.guessed.get(name, 0) + 1
        for k, (w, v) in enumerate(zip(self.worlds, vals)):
            w.values[name] = v
            if moves:
                w.depends[name] = body
                if starts:
                    w.base[name] = starts[k]
            else:
                w.depends.pop(name, None)

    def set_constant(self, body, text, where, soft):
        """C = 3 has to agree with the lines before it."""
        v = M.real(M.evaluate(body, self.worlds[0]))
        if self.constants and not self.known_constant(v):
            if not soft:
                self.out.fail(f'{where}: "{text}" is not true (the lines before it make C = {nice(self.constants[-1])})')
        elif self.constants:
            self.out.true += 1
        for w in self.worlds:
            w.values['C'] = v

    def put_in(self, name, xs, ops, where, work):
        """x = 2: as a line of work it has to solve the equations before it. After it, lines about x are also tried with x = 2."""
        first = self.worlds[0]
        vals = [M.real(v) for v in M.every_value(xs[1], first)]
        room = M.rounding_room(xs[1], first) if ops[0] == '≈' else 0.0
        if self.at_row != (where, self.row):
            self.at, self.at_row = [], (where, self.row)
        known = lambda v, before=list(self.everywhere): any(close(v, u) for _, u in before)
        self.at += [(name, v) for v in vals]
        self.everywhere += [(name, v) for v in vals if (name, v) not in self.everywhere]
        ready = [e for e in self.pending if name in letters(e['sides'][0]) | letters(e['sides'][1])]
        if where.endswith(' words'):
            self.said.setdefault(where[:-6], []).extend((name, v, room) for v in vals)
        if not work or where == 'ask':
            return
        if not ready:
            for v in vals:
                if not known(v) and not self.is_printed(v):
                    self.out.unchecked.append((where, f'{name} = {nice(v)}', 'nothing before it gives this'))
            return
        solves = lambda e, v: self.solves(e, name, v, room)
        groups = [[e for e in ready if e['row'] == ready[0]['row']]]
        groups += [[e for e in ready if e['where'] == step] for step in dict.fromkeys(e['where'] for e in ready)]
        for v in vals:
            for group in groups:
                if not any(solves(e, v) for e in group):
                    self.out.fail(f'{where}: {name} = {nice(v)} does not solve "{group[0]["text"]}" from {group[0]["where"]}')
                    break
            else:
                self.out.true += 1
        for e in ready:
            e['used'] = True
        self.solved = True

    def solves(self, e, name, v, room):
        first = self.worlds[0]

        def off(t):
            w = first.move(name, t)
            return M.real(M.evaluate(e['sides'][0], w)) - M.real(M.evaluate(e['sides'][1], w))
        if room:
            return bool(M.find_roots(off, v - 2 * room, v + 2 * room, 40))
        try:
            w = first.move(name, v)
            return close(*(M.evaluate(x, w) for x in e['sides']), CLOSE)
        except M.UNDEFINED:
            return False

    def leftovers(self):
        """Equations with x on both sides that nothing solved were probably meant as facts, so they are mistakes."""
        for e in self.equations:
            if self.solved_for and any(self.solves(e, self.solved_for[0], v, 0.0) for v in self.solved_for[4]):
                stray = self.stray(list(e['sides']), ['='])         # 3(x - 3)(x + 2) = 0, when x = -2 is no solution
                if stray is not None:
                    self.out.fail(f'{e["where"]}: "{e["text"]}" is also true for {self.solved_for[0]} = {nice(stray)}, which is no solution of the problem '
                                  f'(if the key throws it out, add "rejected": "{nice(stray)}")')
                    continue
            if e['used']:
                continue
            said = self.said.get(e['where'], [])
            if said and all(self.solves(e, *x) for x in said):      # the reason under it gives the solutions
                self.out.true += 1
                continue
            if e['both'] or self.implicit:
                self.out.fail(f'{e["where"]}: "{e["text"]}" is not true for every {self.free}, and no line after it solves it')
            else:
                e['skip']('an equation that is not solved in the steps')

    def identities(self, xs, ops, text, where):
        """For an inequality about f'(x): a line like f'(x) = 2x - 6 must be true for every x, not just at the edges."""
        for op, p, q in zip(ops, xs, xs[1:]):
            both = [M.letters(x) & {self.region['var']} for x in (p, q)]
            if op == '=' and all(both) and self.has_derivative(p) != self.has_derivative(q):
                for w in self.tries:
                    if self.true_in(op, p, q, w) is False:
                        self.out.fail(f'{where}: "{text}" is not true' + self.sides([p, q], [op], w))
                        return
