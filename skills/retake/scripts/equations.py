"""Do two equations say the same? For "solve for h", "write in center-radius form" and matching graphs. Standard library only.

An equation here is what mathread.chain gives: (['x', '3'] as trees, ['=']).
"""
import math

import mathread as M
from mathread import MathError, Unknown, letters, show

POLAR, FLAT = {'r', 'θ'}, {'x', 'y'}


def alphabets(one, two, world, graph=False):
    """The letters that each equation is about, and True when points have to go from r and θ to x and y to compare them."""
    used = [{n for x in xs for n in letters(x)} - {*world.values, 'e', 'i'} for xs, _ in (one, two)]
    every = used[0] | used[1]
    apart = all(used) and (used[0] <= POLAR and used[1] <= FLAT or used[0] <= FLAT and used[1] <= POLAR)
    if apart or every <= POLAR and ('θ' in every or graph):         # r = 5 is a circle, so it is about θ too
        return [POLAR if u <= POLAR else FLAT for u in used], True
    return ([FLAT, FLAT] if graph and every <= FLAT else [every, every]), False


def holds(eq, place, world):
    """Is the equation true here? Either sign of a ± will do."""
    w = world.copy(**place)
    w.kind, w.tolerance = 'place', 1e-7
    try:
        return M.holds(*eq, w)
    except (Unknown, *M.UNDEFINED):
        return False


def places(eq, names, world, rng, positive=False, count=12):
    """Places where an equation is true. Each one starts at random numbers and slides onto the curve: Newton's method, in all the letters at once."""
    names, full, out, w = sorted(names), world.from_radians(2 * math.pi), [], world.copy()
    left, right = eq[0][:2]

    def off(v):
        w.values.update(zip(names, v))
        return M.real(M.evaluate(left, w)) - M.real(M.evaluate(right, w))
    for k in range(240):
        size, w.sign = (2, 8, 40)[k % 3], rng.choice(M.signs(left, right))
        v = [rng.uniform(0, full) if n == 'θ' else rng.uniform(.1 if positive else -size, size) for n in names]
        try:
            for _ in range(60):
                miss, slopes = off(v), []
                for j, u in enumerate(v):
                    h = 1e-6 * max(1.0, abs(u))
                    slopes.append((off(v[:j] + [u + h] + v[j + 1:]) - off(v[:j] + [u - h] + v[j + 1:])) / (2 * h))
                step = [miss * s / sum(s * s for s in slopes) for s in slopes]
                v = [u - d for u, d in zip(v, step)]
                if max(map(abs, step)) < 1e-11 * (1 + max(map(abs, v))):
                    place = dict(zip(names, v))
                    if holds(eq, place, world) and (not positive or min(v) > 0):
                        out.append(place)
                    break
        except M.UNDEFINED:
            continue
        if len(out) == count:
            return out
    if len(out) < 4:
        raise MathError(f'no numbers were found that make {" = ".join(map(show, eq[0]))} true')
    return out


def names_of(p, world):
    """A point with all of x, y, r and θ. The first one has the r and θ that it came with, and the others are the other ways to write the same point."""
    full = world.from_radians(2 * math.pi)
    if 'r' in p:
        r, a = p['r'], p['θ']
        x, y = r * math.cos(world.to_radians(a)), r * math.sin(world.to_radians(a))
    else:
        x, y = p['x'], p['y']
        r, a = math.hypot(x, y), world.from_radians(math.atan2(y, x)) % full
    return [{'x': x, 'y': y, 'r': s * r, 'θ': a + turn * full / 2 + k * full} for k in (0, -1, 1) for s, turn in ((1, 0), (-1, 1))]


def differ(one, two, world, rng, positive=False, graph=False):
    """(a place where only one of two equations is true, 0 or 1 for which one), or None when they say the same."""
    names, polar = alphabets(one, two, world, graph)
    for k, (this, other) in enumerate(((one, two), (two, one))):
        for p in places(this, names[k], world, rng, positive):
            if not any(holds(other, q, world) for q in (names_of(p, world) if polar else [p])):
                return p, k
    return None


def all_roots(p, name, roots):
    """Are these all the roots of a polynomial? It is divided by x - r for each one, as often as that works, and then nothing should be left."""
    degree = max(k for m in p for _, k in m)
    left = [p.get(((name, k),) if k else (), 0) for k in range(degree, -1, -1)]
    for r in roots:
        while len(left) > 1:
            out = [left[0]]
            for v in left[1:]:
                out.append(v + r * out[-1])
            if abs(out[-1]) > 1e-6 * max(1.0, *(abs(v) for v in left)):
                break
            left = out[:-1]
    return len(left) == 1
