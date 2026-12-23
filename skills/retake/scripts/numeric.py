"""Derivatives, integrals, limits and probabilities worked out with numbers. Standard library only.

Each one works from the function's values alone, so it does not depend on the rules used in the answer key. When the numbers
don't settle on one value, it raises an error instead of guessing.
"""
import math


class Unsettled(ValueError):
    """The numbers don't settle on one value: a limit that doesn't exist, or an integral that diverges."""


BAD = (ValueError, ZeroDivisionError, OverflowError)
STENCIL = ((1, 4 / 5), (2, -1 / 5), (3, 4 / 105), (4, -1 / 280))       # first derivative
STENCIL_2 = ((1, 8 / 5), (2, -1 / 5), (3, 8 / 315), (4, -1 / 560))     # second derivative


# ---------------------------------------------------------------- derivatives
def derivative(f, x, order=1, corner=True):
    if order > 2:
        return derivative(lambda t: derivative(f, t, order - 2, False), x, 2, False)
    best, off, before = None, math.inf, None
    h = (.02 if order == 1 else .06) * max(1.0, abs(x))
    for _ in range(9):
        try:
            if order == 1:
                d = sum(c * (f(x + k * h) - f(x - k * h)) for k, c in STENCIL) / h
            else:
                d = (sum(c * (f(x + k * h) + f(x - k * h)) for k, c in STENCIL_2) - 205 / 72 * f(x)) / h ** 2
        except BAD:
            d = None
        if d is not None and before is not None:
            change = abs(d - before)
            if change < off:
                best, off = d, change
            if change <= (1e-11 if order == 1 else 1e-9) * max(1.0, abs(d)):
                break
        before = d
        h /= 3
    if best is None or off > (1e-5 if order == 1 else 1e-4) * max(1.0, abs(best)):
        raise Unsettled(f'there is no derivative at {x:.6g}')
    if corner and order == 1:                                       # |x| at 0: the slopes on the two sides differ
        bend = lambda k: abs(f(x + k) + f(x - k) - 2 * f(x)) / k
        wide, thin = bend(1e-3), bend(1e-5)
        if thin > .3 * wide and thin > 1e-3 * max(1.0, abs(best)):
            raise Unsettled(f'there is no derivative at {x:.6g}: the graph has a corner there')
    return best


# ---------------------------------------------------------------- integrals
def _gauss(n):
    """The nodes and weights of Gauss's rule on -1 to 1."""
    out = []
    for k in range(1, n + 1):
        x = math.cos(math.pi * (k - .25) / (n + .5))
        for _ in range(100):
            p, q = 1.0, 0.0
            for j in range(n):
                p, q = ((2 * j + 1) * x * p - j * q) / (j + 1), p
            slope = n * (x * p - q) / (x * x - 1)
            step = p / slope
            x -= step
            if abs(step) < 1e-15:
                break
        out.append((x, 2 / ((1 - x * x) * slope * slope)))
    return out


GAUSS = _gauss(10)


def panel(f, a, b):
    m, h = (a + b) / 2, (b - a) / 2
    return h * sum(w * f(m + h * x) for x, w in GAUSS)


def integral(f, a, b):
    if a == b:
        return 0.0
    if a > b:
        return -integral(f, b, a)
    if math.isinf(a) and math.isinf(b):
        return integral(f, a, 0.0) + integral(f, 0.0, b)
    if math.isinf(b):
        return integral(lambda t: f(a + t / (1 - t)) / (1 - t) ** 2, 0.0, 1.0)
    if math.isinf(a):
        return integral(lambda t: f(b - t / (1 - t)) / (1 - t) ** 2, 0.0, 1.0)
    split = a + .382 * (b - a)                                      # off center, so 1/x from -1 to 1 can't cancel itself out
    total, todo, count = 0.0, [(a, split, None, 0), (split, b, None, 0)], 0
    size = 1.0
    while todo:
        lo, hi, whole, depth = todo.pop()
        count += 1
        if count > 6000:
            raise Unsettled('this integral does not settle on a number: it may diverge')
        try:
            whole = panel(f, lo, hi) if whole is None else whole
            mid = (lo + hi) / 2
            left, right = panel(f, lo, mid), panel(f, mid, hi)
        except ZeroDivisionError:
            if whole is not None and abs(whole) < 1e-4 and hi - lo < 1e-9 * max(1.0, abs(lo)):
                total += whole                                      # a sliver next to a spike, too thin to split
                continue
            raise Unsettled('this integral does not settle on a number: it may diverge')
        if not math.isfinite(left + right):
            raise Unsettled('this integral does not settle on a number: it may diverge')
        size = max(size, abs(total))
        if abs(left + right - whole) <= 1e-12 * size:
            total += left + right
        elif depth >= 90 or hi - lo <= 1e-14 * max(1.0, abs(lo)):
            if abs(left + right) > 1e-6 * size:
                raise Unsettled('this integral does not settle on a number: it may diverge')
            total += left + right
        else:
            todo += [(mid, hi, right, depth + 1), (lo, mid, left, depth + 1)]
    return total


# ---------------------------------------------------------------- limits
def limit(f, a, side=0):
    """The limit as x goes to a. side: 1 from the right, -1 from the left, 0 from both."""
    if math.isinf(a):
        return _one_sided(lambda h: f(math.copysign(1 / h, a)))
    if side:
        return _one_sided(lambda h: f(a + side * h))
    left, right = _one_sided(lambda h: f(a - h)), _one_sided(lambda h: f(a + h))
    if left != right and (math.isinf(left) or math.isinf(right) or abs(left - right) > 1e-6 * max(1.0, abs(left))):
        raise Unsettled(f'the limit does not exist: {left:.6g} from the left and {right:.6g} from the right')
    return right


def _one_sided(g):
    """The limit of g(h) as h goes down to 0."""
    def at(h):
        try:
            v = g(h)
            return v if math.isfinite(v) else None
        except OverflowError:
            too_big.append(h)
            return None
        except (ValueError, ZeroDivisionError):
            return None
    too_big = []
    far = [at(10.0 ** -k) for k in (2, 3, 4, 5, 6, 7)]
    seen = [v for v in far if v is not None]
    if not seen:
        raise Unsettled('the limit could not be worked out: nothing is defined next to that point')
    steps = [q - p for p, q in zip(seen, seen[1:])]
    if too_big and far[-1] is None and abs(seen[-1]) > 1e9:
        return math.copysign(math.inf, seen[-1])                    # it grew too big to hold
    if len(steps) == 5 and (all(s > 0 for s in steps) or all(s < 0 for s in steps)):
        if all(abs(q) >= .9 * abs(p) for p, q in zip(steps, steps[1:])) and abs(steps[-1]) > 1e-3:
            return math.copysign(math.inf, steps[-1])
    hs = [.1 / 2 ** k for k in range(11)]
    ys = [at(h) for h in hs]
    while ys and ys[0] is None:
        hs, ys = hs[1:], ys[1:]
    if len(ys) >= 5 and None not in ys:                             # a smooth function: carry the pattern on to h = 0
        row, best, off = ys[:], ys[-1], math.inf
        for j in range(1, len(ys)):
            new = [(hs[k] * row[k + 1] - hs[k + j] * row[k]) / (hs[k] - hs[k + j]) for k in range(len(row) - 1)]
            for p, q in zip(new, new[1:]):
                if abs(p - q) < off:
                    best, off = q, abs(p - q)
            row = new
        if off <= 1e-10 * max(1.0, abs(best)):
            return best
    tail = [at(10.0 ** -k) for k in range(2, 17)]
    pairs = [(abs(p - q), q) for p, q in zip(tail, tail[1:]) if p is not None and q is not None]
    if pairs:
        change, v = min(pairs[-9:], key=lambda t: t[0])
        if change <= 2e-7 * max(1.0, abs(v)):
            return v
    raise Unsettled('the limit does not exist, or the numbers do not settle on one value')


# ---------------------------------------------------------------- the biggest and smallest values
def extreme(f, a, b, sign):
    """(x, f(x)) where f is largest (sign 1) or smallest (sign -1) from a to b."""
    n = 1200
    xs = [a + (b - a) * k / n for k in range(n + 1)]
    ys = []
    for x in xs:
        try:
            ys.append(sign * f(x))
        except BAD:
            ys.append(-math.inf)
    k = max(range(n + 1), key=lambda j: ys[j])
    lo, hi = xs[max(0, k - 1)], xs[min(n, k + 1)]
    ends = [x for x in (a, b) if lo <= x <= hi]
    p, q = lo, hi
    for _ in range(90):
        u, v = p + (q - p) / 3, q - (q - p) / 3
        if sign * f(u) < sign * f(v):
            p = u
        else:
            q = v
    x = (p + q) / 2
    try:                                                            # the slope is 0 there, which pins x down better
        d0, d1 = derivative(f, max(lo, x - 1e-3), corner=False), derivative(f, min(hi, x + 1e-3), corner=False)
        if d0 * d1 < 0:
            p, q = max(lo, x - 1e-3), min(hi, x + 1e-3)
            for _ in range(50):
                m = (p + q) / 2
                dm = derivative(f, m, corner=False)
                if d0 * dm <= 0:
                    q = m
                else:
                    p, d0 = m, dm
            x = (p + q) / 2
    except BAD:
        pass
    for whole in (round(x), round(x * 12) / 12):
        if abs(x - whole) < 1e-7 * max(1.0, abs(x)) and a <= whole <= b:
            x = float(whole)
            break
    x = max([x] + ends, key=lambda t: (sign * f(t) > sign * f(x) + 1e-12, 0) if t != x else (False, 1))
    return x, f(x)


# ---------------------------------------------------------------- probability and data
class Normal:
    whole = False

    def __init__(self, mean=0.0, sd=1.0):
        if sd <= 0:
            raise ValueError('a standard deviation is more than 0')
        self.mean, self.sd = mean, sd

    def below(self, x, include=True):
        return .5 * math.erfc(-(x - self.mean) / self.sd / math.sqrt(2)) if math.isfinite(x) else float(x > 0)

    def exactly(self, x):
        return 0.0


class Binomial:
    whole = True

    def __init__(self, n, p):
        if n != int(n) or not 1 <= n <= 5000 or not 0 <= p <= 1:
            raise ValueError('a binomial needs a whole number n and a p from 0 to 1')
        self.n, self.p = int(n), p

    def exactly(self, x):
        k = int(round(x))
        if abs(x - k) > 1e-9 or not 0 <= k <= self.n:
            return 0.0
        n, p = self.n, self.p
        if n > 1000 and 0 < p < 1:                                  # the number of ways is too big to hold
            return math.exp(math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * math.log(p) + (n - k) * math.log(1 - p))
        return math.comb(n, k) * p ** k * (1 - p) ** (n - k)

    def below(self, x, include=True):
        if x == math.inf:
            return 1.0
        return sum(self.exactly(k) for k in range(self.n + 1) if k < x - 1e-9 or include and k <= x + 1e-9)


def describe(data, what):
    """mean, median, mode, range, sum, count, min, max, Q1, Q3, IQR, and the variance and standard deviation of a sample or population."""
    xs = sorted(data)
    n = len(xs)
    middle = lambda v: (v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2
    mean = math.fsum(xs) / n
    squares = math.fsum((x - mean) ** 2 for x in xs)
    if what == 'mode':
        most = max(xs.count(x) for x in xs)
        return [x for x in sorted(set(xs)) if xs.count(x) == most] if most > 1 else []
    if what in ('Q1', 'Q3', 'IQR', 'outliers') and n < 4 or what.startswith('sample') and n < 2:
        raise ValueError(f'there are too few numbers for the {what}')
    q1, q3 = (middle(xs[:n // 2]), middle(xs[(n + 1) // 2:])) if n > 1 else (mean, mean)
    if what == 'outliers':
        return [x for x in sorted(set(xs)) if not q1 - 1.5 * (q3 - q1) <= x <= q3 + 1.5 * (q3 - q1)]
    table = {'mean': mean, 'median': middle(xs), 'range': xs[-1] - xs[0], 'sum': math.fsum(xs), 'count': float(n), 'min': xs[0], 'max': xs[-1],
             'Q1': q1, 'Q3': q3, 'IQR': q3 - q1, 'population variance': squares / n, 'population standard deviation': math.sqrt(squares / n)}
    if n > 1:
        table.update({'sample variance': squares / (n - 1), 'sample standard deviation': math.sqrt(squares / (n - 1))})
    if what not in table:
        raise ValueError(f'"{what}" is not one of: mode, outliers, {", ".join(sorted(table))}')
    return [table[what]]


def line_of_best_fit(xs, ys, what):
    """slope, intercept or correlation"""
    n = len(xs)
    if n != len(ys) or n < 3:
        raise ValueError('x and y need the same number of values, at least 3')
    mx, my = math.fsum(xs) / n, math.fsum(ys) / n
    sxx, syy = math.fsum((x - mx) ** 2 for x in xs), math.fsum((y - my) ** 2 for y in ys)
    sxy = math.fsum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    table = {'slope': slope, 'intercept': my - slope * mx, 'correlation': sxy / math.sqrt(sxx * syy) if syy else 0.0}
    if what not in table:
        raise ValueError('for x and y data, "find" is slope, intercept or correlation')
    return [table[what]]
