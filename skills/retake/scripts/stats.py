"""The statistics part of the checker: numbers that describe data, and probabilities from a normal or binomial distribution."""
import itertools
import math
import re
from fractions import Fraction

import mathread as M
import numeric
from calculus import as_list
from mathread import MathError, nice, parse, show

LETTERS = {'mean': ('x\u0304', 'μ'), 'median': ('M', 'Q_{2}'), 'count': ('n',), 'sample standard deviation': ('s',), 'population standard deviation': ('σ',),
           'Q1': ('Q_{1}',), 'Q3': ('Q_{3}',), 'IQR': ('IQR',)}


class Events:
    """P(A), P(A ∩ B), P(A | B) and so on. Each one that is given is an equation about the pieces of the Venn diagram."""

    def __init__(self, names):
        self.names = sorted({n for name in names for n in self.parts(name)[1]})
        if not self.names or len(self.names) > 4:
            raise MathError('this check needs one to four events, like P(A) and P(B)')
        self.pieces = list(itertools.product((True, False), repeat=len(self.names)))
        self.rows = [[Fraction(1)] * len(self.pieces) + [Fraction(1)]]                # all the pieces together make 1

    @staticmethod
    def parts(name):
        """'P(not A ∩ B | C)' -> its words, the events in it, and what stands after the bar."""
        inside = re.sub(r"(\w+)'", r'not \1', name[2:-1])
        words = re.findall(r'∩|∪|\||\bnot\b|\band\b|\bor\b|\bgiven\b|(?:(?!\b(?:and|or|given|not)\b)\w+ ?)+', inside)
        words = [{'and': '∩', 'or': '∪', 'given': '|'}.get(w.strip(), w.strip()) for w in words]
        return words, [w for w in words if w not in ('∩', '∪', '|', 'not')]

    def where(self, words):
        """Which pieces are in this event?"""
        if '∩' in words and '∪' in words:
            raise MathError('use only ∩ or only ∪ in one probability')
        sides, no = [], False
        for w in words:
            if w == 'not':
                no = True
            elif w not in ('∩', '∪'):
                k = self.names.index(w)
                sides.append([p[k] != no for p in self.pieces])
                no = False
        return [(any if '∪' in words else all)(s) for s in zip(*sides)]

    def split(self, name):
        words = self.parts(name)[0]
        at = words.index('|') if '|' in words else len(words)
        event, given = self.where(words[:at]), self.where(words[at + 1:]) if at < len(words) else [True] * len(self.pieces)
        return [a and b for a, b in zip(event, given)], given

    def add(self, name, v):
        both, given = self.split(name)
        if '|' in name:                                             # P(A | B) = v says P(A ∩ B) - v · P(B) = 0
            self.rows.append([Fraction(a) - v * b for a, b in zip(both, given)] + [Fraction(0)])
        else:
            self.rows.append([Fraction(a) for a in both] + [v])

    def total(self, wanted):
        """The sum of these pieces, when the equations settle it, else None."""
        rows, row = [list(r) for r in self.rows], [Fraction(x) for x in wanted] + [Fraction(0)]
        for col in range(len(self.pieces)):
            pivot = next((r for r in rows if r[col]), None)
            if pivot is None:
                continue
            rows.remove(pivot)
            clear = lambda r: [x - r[col] / pivot[col] * y for x, y in zip(r, pivot)]
            rows, row = [clear(r) for r in rows], clear(row)
        if any(r[-1] for r in rows):
            raise MathError('the probabilities that are given don\'t fit together')
        return None if any(row[:-1]) else -row[-1]

    def value(self, name):
        both, given = self.split(name)
        top, bottom = self.total(both), self.total(given)
        return top / bottom if top is not None and bottom else None

    def independent(self):
        """P(A ∩ B) = P(A) · P(B), as soon as one of the two is known."""
        for a, b in itertools.combinations(self.names, 2):
            for one, two in ((a, b), (b, a)):
                v = self.value(f'P({one})')
                if v is not None:
                    both, other = self.where([one, '∩', two]), self.where([two])
                    self.rows.append([Fraction(x) - v * y for x, y in zip(both, other)] + [Fraction(0)])
                    break


class Stats:
    """Used by PartCheck in check.py."""

    def printed_numbers(self, math=True):
        """Every number in the problem: in its words, its math and its tables."""
        texts = [self.part['ask'], self.problem.get('lead') or ''] + [p['ask'] for p in self.earlier()]
        if not math:
            texts = [re.sub(r'\$[^$]*\$', ' ', t.replace('\\$', ' ')) for t in texts]
        texts += [str(cell) for f in self.figures for row in f.get('rows', []) for cell in row]
        out = []
        for t in texts:
            t = t.replace('−', '-').replace('$', ' ')
            out += [float(n.replace(',', '')) for n in re.findall(r'(?<![\d)])-?(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)', t)]
        return out

    def compare_found(self, finds, truth, digits, world, c):
        """Match each thing in "find" with an answer. truth gives a list of values, because there can be two modes."""
        texts = self.chosen(c) if self.answers else []
        if len(finds) == 1:
            groups = [texts]
        elif len(finds) == len(texts):
            groups = [[t] for t in texts]
        else:
            raise MathError(f'it looks for {len(finds)} answers, but the key has {len(texts)}: use "answer" to pick')
        for what, group in zip(finds, groups):
            true = truth(what)
            if len(true) == 1:
                for s in group:
                    self.compare_answer(s, true[0], digits, world, f'{what}: ')
                if not group:
                    self.out.fail(f'{what}: the answer has no math in it, and it should be {nice(true[0])}')
            elif not true:
                if group or not re.search(r'\b(no|none)\b', self.part['answer'], re.I):
                    self.out.fail(f'{what}: there is none, so the answer should say "none"')
            else:
                self.compare_list(group, true, digits, world, what)

    def check_stats(self, c):
        """Work out the mean, the standard deviation, the line of best fit and so on from the data."""
        world, finds = self.world(), as_list(c['find'])
        read = lambda key: [M.real(M.value(str(v), world)) for v in c[key]]
        if c.get('data') is not None:
            xs = read('data')
            used, truth = list(xs), lambda what: numeric.describe(xs, what)
            world.data = [{'x': v} for v in xs]
            for what, names in LETTERS.items():
                try:
                    world.values.update({n: truth(what)[0] for n in names})
                except ValueError:
                    pass
            self.say(f'{len(xs)} numbers')
        else:
            xs, ys = read('x'), read('y')
            used, truth = xs + ys, lambda what: numeric.line_of_best_fit(xs, ys, what)
            world.values.update({'x\u0304': math.fsum(xs) / len(xs), 'y\u0304': math.fsum(ys) / len(ys), 'n': float(len(xs)), 'r': truth('correlation')[0]})
            world.data = [{'x': v, 'y': u} for v, u in zip(xs, ys)]
            self.say(f'{len(xs)} pairs')
        if set(finds) == {'slope', 'intercept'} and len(self.chosen(c)) == 1:
            self.compare_fit(self.chosen(c)[0], *(truth(what)[0] for what in ('slope', 'intercept')), c.get('round'), world)
        else:
            self.compare_found(finds, truth, c.get('round'), world, c)
        self.use([world])
        words = ' '.join([self.part['ask'], self.problem.get('lead') or ''] + [p['ask'] for p in self.earlier()])
        for which in ('sample', 'population'):
            if any(what.startswith(which) for what in finds) and not re.search(rf'\b{which}', words, re.I):
                self.say(f'the problem doesn\'t say "{which}"')
                return self.from_setup()
        there = self.printed_numbers()
        for v in used:
            if v not in there:
                self.say(f'{nice(v)} is not printed in the problem')
                return self.from_setup()
            there.remove(v)
        return self.from_problem()

    def compare_fit(self, text, slope, intercept, digits, world):
        """The answer is the whole line, like ŷ = 2.9x + 0.3."""
        xs, _ = M.chain(parse(text))
        if 'x' not in M.letters(xs[-1]):
            raise MathError('write the line like $ŷ = 2x + 1$, or give the slope and the intercept as two answers')
        at = lambda x: M.real(M.evaluate(xs[-1], world.copy(x=x)))
        room = 1e-7 if digits is None else .5 * 10 ** -digits + 1e-9
        if abs(at(0.0) - intercept) > room or abs(at(1.0) - at(0.0) - slope) > room:
            show = nice if digits is None else lambda v: f'{v:.{digits}f}'
            self.out.fail(f'the key says {text}, but the slope should be {show(slope)} and the intercept {show(intercept)}')

    def check_events(self, c):
        """Work out things like P(A ∪ B) from the probabilities that the problem gives."""
        world, given, finds = self.world(), [], as_list(c['find'])
        for text in as_list(c['given']):
            xs, ops = M.chain(parse(text))
            if ops != ['='] or not show(xs[0]).startswith('P('):
                raise MathError(f'"{text}" should be like "P(A) = 0.4"')
            v = M.exact(xs[1])
            given.append((show(xs[0]), Fraction(M.real(M.evaluate(xs[1], world))).limit_denominator(10 ** 9) if v is None else v))
        events = Events([name for name, _ in given] + finds)
        for name, v in given:
            events.add(name, v)
        if c.get('independent'):
            events.independent()
        for k in range(len(events.pieces)):
            v = events.total([k == j for j in range(len(events.pieces))])
            if v is not None and not 0 <= v <= 1:
                raise MathError('no events can have the probabilities that are given: change the numbers in the problem')

        def truth(what):
            v = events.value(show(parse(what)))
            if v is None:
                raise MathError(f'what is given is not enough to find {what}')
            return [float(v)]
        self.compare_found(finds, truth, c.get('round'), world, c)
        texts = self.answers + [t for s in self.part['steps'] for k in ('work', 'why', 'note') for t in as_list(s.get(k))]
        for name in set(re.findall(M.EVENT, ' '.join(texts))) | {name for name, _ in given}:
            try:
                name = show(parse(name))
                v = events.value(name) if set(events.parts(name)[1]) <= set(events.names) else None
            except MathError:
                continue
            if v is not None:
                world.values[name] = float(v)
        self.use([world])
        self.say('found ' + ', '.join(finds))
        words = self.part['ask'] + (self.problem.get('lead') or '')
        if c.get('independent') and not re.search(r'\bindependent', words, re.I):
            self.say('the problem doesn\'t say that the events are independent')
            return self.from_setup()
        return self.source(*as_list(c['given']))

    def check_probability(self, c):
        """Work out things like P(X < 85) for a normal distribution, or P(X = 3) for a binomial one."""
        if c.get('given'):
            return self.check_events(c)
        world = self.world()
        if c.get('n') is not None:
            n, p = (M.real(M.value(str(c[k]), world)) for k in ('n', 'p'))
            d, setup = numeric.Binomial(n, p), f'binomial with n = {nice(n)} and p = {nice(p)}'
            world.values.update(n=n, p=p, μ=n * p, σ=math.sqrt(n * p * (1 - p)))
            numbers = [n, p]
        else:
            mean, sd = (M.real(M.value(str(c[k]), world)) for k in ('mean', 'sd'))
            d, setup = numeric.Normal(mean, sd), f'normal with mean {nice(mean)} and standard deviation {nice(sd)}'
            world.values.update(μ=mean, σ=sd)
            numbers = [mean, sd]
        world.chance = d
        if c.get('where'):                                          # which x has P(X < x) = 0.9?
            var = c.get('for', 'x')
            xs, ops = M.chain(parse(c['where']))
            if ops not in (['='], ['≈']) or d.whole:
                raise MathError('"where" should be like "P(X < x) = 0.9", for a normal distribution')

            def off(v):
                w = world.copy(**{var: v})
                return M.real(M.evaluate(xs[0], w)) - M.real(M.evaluate(xs[1], w))
            roots = M.find_roots(off, d.mean - 8 * d.sd, d.mean + 8 * d.sd, 800)
            if len(roots) != 1:
                raise MathError(f'{len(roots)} values of {var} have {c["where"]}')
            for s in self.chosen(c, 1):
                self.compare_answer(s, roots[0], c.get('round'), world, f'{var}: ')
            world.values.update({var: roots[0], 'z': (roots[0] - d.mean) / d.sd})
        else:
            self.compare_found(as_list(c['find']), lambda what: [M.evaluate(parse(what), world)], c.get('round'), world, c)
        world.tolerance = 1e-6
        self.use([world])
        there = self.printed_numbers() + [v / 100 for v in self.printed_numbers()]
        new = [nice(v) for v in numbers if not any(M.close(v, u) for u in there)]
        if not new and c.get('find') and all(self.in_problem(t) for t in as_list(c['find'])):
            self.say(setup)
            return self.from_problem()
        self.say(f'setup: {setup}' + (f'; {", ".join(new)} not in the problem' if new else ''))
        return self.from_setup()
