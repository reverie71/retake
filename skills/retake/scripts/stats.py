"""The statistics part of the checker: numbers that describe data, and probabilities from a normal or binomial distribution."""
import math

import mathread as M
import numeric
from calculus import as_list
from mathread import MathError, nice, parse

LETTERS = {'mean': ('x\u0304', 'μ'), 'median': ('M',), 'count': ('n',), 'sample standard deviation': ('s',), 'population standard deviation': ('σ',),
           'Q1': ('Q_{1}',), 'Q3': ('Q_{3}',), 'IQR': ('IQR',)}


class Stats:
    """Used by PartCheck in check.py."""

    def printed_numbers(self):
        """Every number in the problem: in its words, its math and its tables."""
        texts = [self.part['ask'], self.problem.get('lead') or '']
        texts += [str(cell) for f in self.figures for row in f.get('rows', []) for cell in row]
        out = []
        for t in texts:
            t = t.replace('−', '-').replace('$', ' ')
            out += [float(n.replace(',', '')) for n in M.re.findall(r'(?<![\d)])-?(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)', t)]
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
                if group or not M.re.search(r'\b(no|none)\b', self.part['answer'], M.re.I):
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
            self.say(f'{len(xs)} pairs')
        if set(finds) == {'slope', 'intercept'} and len(self.chosen(c)) == 1:
            self.compare_fit(self.chosen(c)[0], *(truth(what)[0] for what in ('slope', 'intercept')), c.get('round'), world)
        else:
            self.compare_found(finds, truth, c.get('round'), world, c)
        self.use([world])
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

    def check_probability(self, c):
        """Work out things like P(X < 85) for a normal distribution, or P(X = 3) for a binomial one."""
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
