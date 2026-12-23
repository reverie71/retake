"""Calculus and statistics. Run with: python3 tests/test_calculus.py"""
import copy
import multiprocessing
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'skills' / 'retake' / 'scripts'))
import check as C


def part(ask, answer, check, *steps, **more):
    return {'ask': ask, 'answer': answer, 'check': check, 'steps': [{'work': s} if isinstance(s, (str, list)) else s for s in steps], **more}


def D(of, **more):
    return {'type': 'derivative', 'of': of, **more}


def I(text, **more):
    return {'type': 'integral', 'integral': text, **more}


def V(text, **more):
    return {'type': 'value', 'expression': text, **more}


# Right answers with the steps a good key would have. Every one has to pass.
GOOD = {
    'power rule': part('Find $f\'(x)$ if $f(x) = 4x^{3} - 5x + 2$.', '$f\'(x) = 12x^{2} - 5$', D('f(x) = 4x^{3} - 5x + 2'),
                       ["f'(x) = 4 · 3x^{2} - 5 · 1 + 0", '= 12x^{2} - 5']),
    'product rule': part('Differentiate $y = x^{3} sin x$.', '$dy/dx = 3x^{2} sin x + x^{3} cos x$', D('y = x^{3} sin x'),
                         ['u = x^{3}, v = sin x', "u' = 3x^{2}, v' = cos x"], "y' = u'v + uv'", '= 3x^{2} · sin x + x^{3} · cos x'),
    'product rule, named': part('Differentiate $y = x^{2}e^{x}$.', "$y' = xe^{x}(x + 2)$", D('y = x^{2}e^{x}'),
                                {'work': ["(uv)' = u'v + uv'"], 'why': 'With $u = x^{2}$ and $v = e^{x}$.'}, "y' = 2xe^{x} + x^{2}e^{x} = xe^{x}(2 + x)"),
    'quotient rule': part('Find $g\'(x)$ for $g(x) = (2x + 1)/(x^{2} + 3)$.', "$g'(x) = (-2x^{2} - 2x + 6)/(x^{2} + 3)^{2}$", D('g(x) = (2x + 1)/(x^{2} + 3)'),
                          "g'(x) = (2(x^{2} + 3) - (2x + 1)(2x))/(x^{2} + 3)^{2}", '= (2x^{2} + 6 - 4x^{2} - 2x)/(x^{2} + 3)^{2}', '= (-2x^{2} - 2x + 6)/(x^{2} + 3)^{2}'),
    'chain rule': part('Find $dy/dx$ if $y = (3x^{2} + 1)^{5}$.', '$dy/dx = 30x(3x^{2} + 1)^{4}$', D('y = (3x^{2} + 1)^{5}'),
                       ['u = 3x^{2} + 1', 'du/dx = 6x'], 'dy/dx = 5u^{4} · du/dx', '= 5(3x^{2} + 1)^{4} · 6x', '= 30x(3x^{2} + 1)^{4}'),
    'log and root': part('Find $f\'(x)$ if $f(x) = ln(x^{2} + 1) + √x$.', "$f'(x) = 2x/(x^{2} + 1) + 1/(2√x)$", D('f(x) = ln(x^{2} + 1) + √x'),
                         "d/dx(ln(x^{2} + 1)) = 1/(x^{2} + 1) · 2x", 'd/dx(√x) = (1/2)x^{-1/2} = 1/(2√x)'),
    'slope at a point': part('Find the slope of $f(x) = x^{3} - 12x$ at $x = 3$.', '$f\'(3) = 15$', D('f(x) = x^{3} - 12x', at='x = 3'),
                             "f'(x) = 3x^{2} - 12", "f'(3) = 3(3)^{2} - 12 = 27 - 12 = 15"),
    'second derivative': part('Find $f\'\'(x)$ if $f(x) = x^{4} - 2x^{3}$.', "$f''(x) = 12x^{2} - 12x$", D('f(x) = x^{4} - 2x^{3}', order=2),
                              "f'(x) = 4x^{3} - 6x^{2}", "f''(x) = 12x^{2} - 12x"),
    'tangent line': part('Find the tangent line to $y = x^{2} - 4x$ at $x = 3$.', '$y = 2x - 9$', D('y = x^{2} - 4x', at=3, tangent=True),
                         ['x = 3', 'y = 3^{2} - 4(3) = -3'], "y' = 2x - 4", 'm = 2(3) - 4 = 2', 'y - (-3) = 2(x - 3)', 'y = 2x - 6 - 3', 'y = 2x - 9'),
    'normal line': part('Find the normal line to $y = √x$ at $x = 4$.', '$y = -4x + 18$', D('y = √x', at=4, normal=True),
                        "y' = 1/(2√x)", {'work': "y' = 1/(2√4) = 1/4", 'why': 'Put in $x = 4$.'}, 'm = -1/(1/4) = -4', 'y - 2 = -4(x - 4)'),
    'implicit': part('Find $dy/dx$ if $x^{2} + y^{2} = 25$.', '$dy/dx = -x/y$', D('x^{2} + y^{2} = 25'),
                     'd/dx(x^{2}) + d/dx(y^{2}) = d/dx(25)', '2x + 2y dy/dx = 0', '2y dy/dx = -2x', 'dy/dx = -2x/(2y) = -x/y'),
    'implicit at a point': part('Find the slope of $x^{2} + xy + y^{2} = 7$ at $(1, 2)$.', '$dy/dx = -4/5$', D('x^{2} + xy + y^{2} = 7', at='(1, 2)'),
                                '2x + y + x dy/dx + 2y dy/dx = 0', '(x + 2y) dy/dx = -2x - y', 'dy/dx = (-2x - y)/(x + 2y)', 'dy/dx = (-2(1) - 2)/(1 + 2(2)) = -4/5'),
    'implicit tangent': part('Find the tangent line to $x^{2} + y^{2} = 25$ at $(3, 4)$.', '$y = -(3/4)x + 25/4$', D('x^{2} + y^{2} = 25', at='(3, 4)', tangent=True),
                             '2x + 2y dy/dx = 0', 'dy/dx = -x/y = -3/4', 'y - 4 = -(3/4)(x - 3)'),
    'critical numbers': part('Find the critical numbers of $f(x) = x^{3} - 3x^{2} - 9x + 1$.', '$x = -1$ and $x = 3$',
                             {'type': 'solve', 'given': 'f(x) = x^{3} - 3x^{2} - 9x + 1', 'equation': "f'(x) = 0"},
                             "f'(x) = 3x^{2} - 6x - 9", '3x^{2} - 6x - 9 = 0', '3(x^{2} - 2x - 3) = 0', '3(x - 3)(x + 1) = 0', '$x = 3$ or $x = -1$'),
    'increasing': part('Where is $f(x) = x^{3} - 12x$ increasing?', '$x < -2$ or $x > 2$', {'type': 'inequality', 'given': 'f(x) = x^{3} - 12x', 'inequality': "f'(x) > 0"},
                       "f'(x) = 3x^{2} - 12", "$f'(x) = 0$", '3(x - 2)(x + 2) > 0', '$x < -2$ or $x > 2$'),
    'absolute maximum': part('Find the maximum and minimum of $f(x) = x^{3} - 3x$ on $0 ≤ x ≤ 3$.', 'Maximum $18$, minimum $-2$',
                             {'type': 'find', 'given': 'f(x) = x^{3} - 3x', 'find': ['maximum of f from 0 to 3', 'minimum of f from 0 to 3']},
                             "f'(x) = 3x^{2} - 3", '3x^{2} - 3 = 0', 'x^{2} = 1', 'x = ±1', ['f(0) = 0', 'f(1) = 1 - 3 = -2', 'f(3) = 27 - 9 = 18'], '~The biggest is $18$, at $x = 3$'),
    'local extremes': part('Where does $f(x) = x^{3} - 12x$ have a local maximum, and what is it?', 'At $x = -2$, and it is $16$',
                           {'type': 'find', 'given': 'f(x) = x^{3} - 12x', 'find': ['where f has a local maximum', 'local maximum of f']},
                           "f'(x) = 3x^{2} - 12", '3x^{2} = 12', '$x = 2$ or $x = -2$', "f''(x) = 6x", "f''(-2) = -12", 'f(-2) = -8 + 24 = 16'),
    'inflection': part('Find the inflection point of $f(x) = x^{3} - 6x^{2} + 5$.', 'At $x = 2$', {'type': 'find', 'given': 'f(x) = x^{3} - 6x^{2} + 5', 'find': 'where f has an inflection point'},
                       "f'(x) = 3x^{2} - 12x", "f''(x) = 6x - 12", '6x - 12 = 0', 'x = 2'),
    'optimization': part('A farmer has $100$ m of fence for three sides of a rectangle. What is the biggest area?', '$1250$ square meters',
                         {'type': 'find', 'given': 'A(x) = x(100 - 2x)', 'find': 'maximum of A from 0 to 50'},
                         'A(x) = x(100 - 2x) = 100x - 2x^{2}', "A'(x) = 100 - 4x", '100 - 4x = 0', 'x = 25', 'A(25) = 25(100 - 50) = 1250'),
    'mean value theorem': part('Find $c$ for the Mean Value Theorem with $f(x) = x^{2} - 2x$ on $1 ≤ x ≤ 5$.', '$c = 3$',
                               {'type': 'solve', 'for': 'c', 'given': 'f(x) = x^{2} - 2x', 'equation': "f'(c) = (f(5) - f(1))/(5 - 1)", 'interval': [1, 5]},
                               '(f(5) - f(1))/(5 - 1) = (15 - (-1))/4 = 4', "f'(x) = 2x - 2", '2c - 2 = 4', 'c = 3'),
    'limit': part('Find $lim_{x→3} (x^{2} - 9)/(x - 3)$.', '$6$', V('lim_{x→3} (x^{2} - 9)/(x - 3)'),
                  '(x^{2} - 9)/(x - 3) = (x - 3)(x + 3)/(x - 3) = x + 3', 'lim_{x→3} (x + 3) = 3 + 3 = 6'),
    'limit at infinity': part('Find $lim_{x→∞} (3x^{2} + 1)/(2x^{2} - x)$.', '$3/2$', V('lim_{x→∞} (3x^{2} + 1)/(2x^{2} - x)'),
                              '(3x^{2} + 1)/(2x^{2} - x) = (3 + 1/x^{2})/(2 - 1/x)', '= (3 + 0)/(2 - 0) = 3/2'),
    'limit that is not there': part('Find $lim_{x→0} |x|/x$.', 'It does not exist', V('lim_{x→0} |x|/x', does_not_exist=True),
                                    ['lim_{x→0^{+}} |x|/x = 1', 'lim_{x→0^{-}} |x|/x = -1']),
    'infinite limit': part('Find $lim_{x→2^{+}} 1/(x - 2)$.', '$∞$', V('lim_{x→2^{+}} 1/(x - 2)'), {'work': 'lim_{x→2^{+}} 1/(x - 2) = ∞', 'why': 'As $x → 2$ from the right, the bottom is tiny.'}),
    'hospital': part('Find $lim_{x→0} (e^{x} - 1)/sin x$.', '$1$', V('lim_{x→0} (e^{x} - 1)/sin x'), 'lim_{x→0} (e^{x} - 1)/sin x = lim_{x→0} e^{x}/cos x', '= 1/1 = 1'),
    'power integral': part('Find $∫ (6x^{2} - 4x + 5) dx$.', '$2x^{3} - 2x^{2} + 5x + C$', I('∫ (6x^{2} - 4x + 5) dx'),
                           '∫ (6x^{2} - 4x + 5) dx = 6 · x^{3}/3 - 4 · x^{2}/2 + 5x + C', '= 2x^{3} - 2x^{2} + 5x + C'),
    'substitution': part('Find $∫ 2x cos(x^{2}) dx$.', '$sin(x^{2}) + C$', I('∫ 2x cos(x^{2}) dx'),
                         ['u = x^{2}', 'du = 2x dx'], '∫ 2x cos(x^{2}) dx = ∫ cos u du', '= sin u + C', '= sin(x^{2}) + C'),
    'log integral': part('Find $∫ x/(x^{2} - 4) dx$.', '$(1/2)ln|x^{2} - 4| + C$', I('∫ x/(x^{2} - 4) dx'),
                         ['u = x^{2} - 4', 'du = 2x dx', '(1/2)du = x dx'], '∫ x/(x^{2} - 4) dx = (1/2) ∫ 1/u du', '= (1/2)ln|u| + C'),
    'by parts': part('Find $∫ xe^{x} dx$.', '$xe^{x} - e^{x} + C$', I('∫ xe^{x} dx'),
                     ['$u = x$, $dv = e^{x} dx$', '$du = dx$, $v = e^{x}$'], '∫ u dv = uv - ∫ v du', '∫ xe^{x} dx = xe^{x} - ∫ e^{x} dx', '= xe^{x} - e^{x} + C'),
    'definite': part('Find $∫_{0}^{2} (3x^{2} + 2x) dx$.', '$12$', I('∫_{0}^{2} (3x^{2} + 2x) dx'),
                     '∫_{0}^{2} (3x^{2} + 2x) dx = [x^{3} + x^{2}]_{0}^{2}', '= (2^{3} + 2^{2}) - (0^{3} + 0^{2})', '= 12'),
    'definite with F': part('Find $∫_{1}^{e} 1/x dx$.', '$1$', I('∫_{1}^{e} 1/x dx'), 'F(x) = ln x', 'F(e) - F(1) = ln e - ln 1 = 1 - 0 = 1'),
    'changing the ends': part('Find $∫_{0}^{1} 2x(x^{2} + 1)^{3} dx$.', '$15/4$', I('∫_{0}^{1} 2x(x^{2} + 1)^{3} dx'),
                              ['u = x^{2} + 1', 'du = 2x dx'], ['x = 0 ⇒ u = 1', 'x = 1 ⇒ u = 2'], '∫_{0}^{1} 2x(x^{2} + 1)^{3} dx = ∫_{1}^{2} u^{3} du', '= [u^{4}/4]_{1}^{2}', '= 16/4 - 1/4 = 15/4'),
    'area between curves': part('Find the area between $y = 4x - x^{2}$ and $y = x$.', '$9/2$', {'type': 'value', 'compute': '∫_{0}^{3} (4x - x^{2} - x) dx'},
                                '4x - x^{2} = x', '3x - x^{2} = 0', 'x(3 - x) = 0', '$x = 0$ or $x = 3$', 'A = ∫_{0}^{3} (3x - x^{2}) dx', '= [3x^{2}/2 - x^{3}/3]_{0}^{3}', '= 27/2 - 9 = 9/2'),
    'volume': part('$y = √x$ from $x = 0$ to $x = 4$ is turned around the x-axis. Find the volume.', '$8π$', {'type': 'value', 'compute': 'π∫_{0}^{4} (√x)^{2} dx'},
                   'V = π∫_{0}^{4} (√x)^{2} dx = π∫_{0}^{4} x dx', '= π[x^{2}/2]_{0}^{4}', '= π(16/2) = 8π'),
    'diverging': part('Find $∫_{1}^{∞} 1/x dx$, or say that it diverges.', 'It diverges', I('∫_{1}^{∞} 1/x dx', does_not_exist=True), 'lim_{b→∞} ln b = ∞'),
    'improper': part('Find $∫_{1}^{∞} 1/x^{2} dx$.', '$1$', I('∫_{1}^{∞} 1/x^{2} dx'), '∫_{1}^{∞} 1/x^{2} dx = lim_{b→∞} [-1/x]_{1}^{b}', '= lim_{b→∞} (-1/b + 1) = 1'),
    'initial value': part('Find $F(x)$ if $F\'(x) = 6x^{2} - 2$ and $F(1) = 5$.', '$F(x) = 2x^{3} - 2x + 5$', {'type': 'fits', 'equations': ["F'(x) = 6x^{2} - 2", 'F(1) = 5']},
                          'F(x) = 2x^{3} - 2x + C', '2(1)^{3} - 2(1) + C = 5', 'C = 5'),
    'height from a rate': part("A drone's height changes at $h'(t) = 6t - 4$ meters per second. At $t = 1$ it is $5$ meters high. How high is it at $t = 3$?", '$21$ meters',
                               {'type': 'value', 'compute': '5 + ∫_{1}^{3} (6t - 4) dt'},
                               {'work': 'h(t) = ∫ (6t - 4) dt = 3t^{2} - 4t + C', 'why': 'At $t = 1$ the height is 5.'}, ['h(1) = 3(1)^{2} - 4(1) + C = 5', '-1 + C = 5', 'C = 6'],
                               'h(t) = 3t^{2} - 4t + 6', 'h(3) = 3(3)^{2} - 4(3) + 6 = 27 - 12 + 6 = 21'),
    'height, on two lines': part("A drone's height changes at $h'(t) = 6t - 4$ meters per second. At $t = 1$ it is $5$ meters high. How high is it at $t = 3$?", '$21$ meters',
                                 {'type': 'value', 'compute': '5 + ∫_{1}^{3} (6t - 4) dt'},
                                 ['h(t) = ∫ (6t - 4) dt', '= 3t^{2} - 4t + C'], ['3(1)^{2} - 4(1) + C = 5', 'C = 6'], 'h(3) = 3(3)^{2} - 4(3) + 6 = 21'),
    'y at a number': part('Find the tangent line to $y = (x^{2} - 3)^{4}$ at $x = 2$.', '$y = 16x - 31$', D('y = (x^{2} - 3)^{4}', at='x = 2', tangent=True),
                          'y(2) = (2^{2} - 3)^{4} = 1', 'dy/dx = 4(x^{2} - 3)^{3} · 2x', 'y - 1 = 16(x - 2)', 'y = 16x - 31'),
    'one case or the other': part('Find the maximum and minimum of $f(x) = (x^{2} - 4)^{3}$ on $-1 ≤ x ≤ 3$.', 'Maximum $125$, minimum $-64$',
                                  {'type': 'find', 'given': 'f(x) = (x^{2} - 4)^{3}', 'find': ['maximum of f from -1 to 3', 'minimum of f from -1 to 3']},
                                  "f'(x) = 6x(x^{2} - 4)^{2}", {'work': ['6x(x^{2} - 4)^{2} = 0', '~$x = 0$, $x = 2$ or $x = -2$'], 'why': 'Either $6x = 0$ or $x^{2} - 4 = 0$. Leave out $x = -2$.'},
                                  ['f(0) = -64', 'f(2) = 0', 'f(-1) = -27', 'f(3) = 125']),
    'a place in a reason': part('$lim_{x→4} (x^{2} + kx - 12)/(x - 4)$ is a number. Find $k$.', '$k = -1$',
                                {'type': 'solve', 'for': 'k', 'equation': '4^{2} + 4k - 12 = 0'}, {'work': '4^{2} + 4k - 12 = 0', 'why': 'The bottom goes to 0 at $x = 4$.'}, 'k = -1'),
    'separable': part('Solve $dy/dx = 2xy$ with $y(0) = 3$.', '$y = 3e^{x^{2}}$', {'type': 'fits', 'equations': ['dy/dx = 2xy', 'y(0) = 3']},
                      '(1/y) dy = 2x dx', '∫ 1/y dy = ∫ 2x dx', 'ln|y| = x^{2} + C', 'y = Ce^{x^{2}}', '3 = Ce^{0}', 'C = 3'),
    'general solution': part('Find the general solution of $dy/dx = 3x^{2}$.', '$y = x^{3} + C$', {'type': 'fits', 'equations': 'dy/dx = 3x^{2}'}, 'dy = 3x^{2} dx', '∫ dy = ∫ 3x^{2} dx', 'y = x^{3} + C'),
    'ladder': part('A $10$ ft ladder leans on a wall. The bottom slides away at $2$ ft/s. How fast is the top falling when the bottom is $6$ ft from the wall?', 'It falls at $3/2$ ft/s: $dy/dt = -3/2$',
                   {'type': 'rates', 'equations': 'x^{2} + y^{2} = 100', 'given': ['x = 6', 'dx/dt = 2'], 'find': ['|dy/dt|', 'dy/dt']},
                   ['x^{2} + y^{2} = 10^{2}', 'y = √(100 - 36) = 8'], '2x dx/dt + 2y dy/dt = 0', '2(6)(2) + 2(8) dy/dt = 0', 'dy/dt = -24/16 = -3/2'),
    'cone': part('Water fills a cone at $2$ cubic meters per minute. The radius is always half the height. How fast does the water rise when it is $4$ m deep?', '$dh/dt = 1/(2π) ≈ 0.16$ m/min',
                 {'type': 'rates', 'equations': ['V = (1/3)πr^{2}h', 'r = h/2'], 'given': ['h = 4', 'dV/dt = 2'], 'find': 'dh/dt', 'round': 2},
                 'V = (1/3)π(h/2)^{2}h = πh^{3}/12', 'dV/dt = (π/12) · 3h^{2} · dh/dt = (πh^{2}/4) dh/dt', '2 = (π(4)^{2}/4) dh/dt', 'dh/dt = 2/(4π) = 1/(2π)'),
    'particle': part('A particle is at $s(t) = t^{3} - 6t^{2} + 9t$. When is it at rest?', '$t = 1$ and $t = 3$', {'type': 'solve', 'for': 't', 'given': 's(t) = t^{3} - 6t^{2} + 9t', 'equation': "s'(t) = 0"},
                     "v(t) = s'(t) = 3t^{2} - 12t + 9", '3(t^{2} - 4t + 3) = 0', '3(t - 1)(t - 3) = 0', '$t = 1$ or $t = 3$'),
    'average value': part('Find the average value of $f(x) = x^{2}$ from $x = 0$ to $x = 3$.', '$3$', {'type': 'value', 'compute': '(1/3) ∫_{0}^{3} x^{2} dx'}, '(1/(3 - 0)) ∫_{0}^{3} x^{2} dx = (1/3)[x^{3}/3]_{0}^{3}', '= (1/3)(9) = 3'),
    # statistics
    'mean and median': part('Find the mean and median of $4$, $8$, $15$, $16$, $23$, $42$.', 'Mean $18$, median $15.5$', {'type': 'stats', 'data': [4, 8, 15, 16, 23, 42], 'find': ['mean', 'median']},
                            'x̄ = (4 + 8 + 15 + 16 + 23 + 42)/6 = 108/6 = 18', '(15 + 16)/2 = 15.5'),
    'standard deviation': part('Find the sample standard deviation of 2, 4, 9.', '$s ≈ 3.61$', {'type': 'stats', 'data': [2, 4, 9], 'find': 'sample standard deviation', 'round': 2},
                               'x̄ = 15/3 = 5', '(2 - 5)^{2} + (4 - 5)^{2} + (9 - 5)^{2} = 9 + 1 + 16 = 26', 's = √(26/(3 - 1)) = √13 ≈ 3.61'),
    'quartiles': part('Find Q1, Q3 and the IQR of 1, 3, 4, 6, 7, 8, 10.', '$Q_{1} = 3$, $Q_{3} = 8$, $IQR = 5$', {'type': 'stats', 'data': [1, 3, 4, 6, 7, 8, 10], 'find': ['Q1', 'Q3', 'IQR']}, 'IQR = Q_{3} - Q_{1} = 8 - 3 = 5'),
    'two modes': part('Find the mode of 2, 2, 5, 7, 7, 9.', '$2$ and $7$', {'type': 'stats', 'data': [2, 2, 5, 7, 7, 9], 'find': 'mode'}, {'work': '~Both $2$ and $7$ are there twice.'}),
    'no outliers': part('Are there outliers in 1, 3, 4, 6, 7, 8, 10?', 'No, there are none', {'type': 'stats', 'data': [1, 3, 4, 6, 7, 8, 10], 'find': 'outliers'}, ['3 - 1.5(5) = -4.5', '8 + 1.5(5) = 15.5']),
    'best fit': part('Find the line of best fit for $(1, 2)$, $(2, 3)$, $(3, 5)$, $(4, 6)$.', 'Slope $1.4$, intercept $0.5$', {'type': 'stats', 'x': [1, 2, 3, 4], 'y': [2, 3, 5, 6], 'find': ['slope', 'intercept']},
                     ['x̄ = 2.5', 'ȳ = 4'], '4 - 1.4(2.5) = 0.5'),
    'normal': part('Scores are normal with mean $75$ and standard deviation $8$. What part is below $87$?', '$0.9332$, or $93.32%$', {'type': 'probability', 'mean': 75, 'sd': 8, 'find': 'P(X < 87)', 'round': 4},
                   'z = (87 - 75)/8 = 1.5', 'P(X < 87) = P(z < 1.5) ≈ 0.9332'),
    'normal between': part('Heights are normal with mean $64$ and standard deviation $4$. Find $P(60 < X < 70)$.', '$0.7745$', {'type': 'probability', 'mean': 64, 'sd': 4, 'find': 'P(60 < X < 70)', 'round': 4},
                           ['z = (60 - 64)/4 = -1', 'z = (70 - 64)/4 = 1.5'], 'P(-1 < z < 1.5) ≈ 0.9332 - 0.1587 = 0.7745'),
    'inverse normal, from the table': part('Scores are normal with mean 500 and standard deviation 100. What score is at the 90th percentile?', '$x ≈ 628$', {'type': 'probability', 'mean': 500, 'sd': 100, 'where': 'P(X < x) = 0.9', 'round': 0},
                           'z ≈ 1.28', 'x ≈ 500 + 1.28(100) = 628'),
    'inverse normal': part('Scores are normal with mean 500 and standard deviation 100. What score is at the 90th percentile?', '$x ≈ 628$', {'type': 'probability', 'mean': 500, 'sd': 100, 'where': 'P(X < x) = 0.9', 'round': 0},
                           'P(z < 1.28) ≈ 0.90', 'x ≈ 500 + 1.28(100) = 628'),
    'binomial': part('A coin is flipped $5$ times, and $P(heads) = 0.5$.'.replace('$P(heads) = 0.5$', 'heads has probability $0.5$') + ' Find the probability of exactly $3$ heads.', '$5/16 = 0.3125$',
                     {'type': 'probability', 'n': 5, 'p': 0.5, 'find': 'P(X = 3)'}, 'P(X = 3) = C(5, 3)(0.5)^{3}(0.5)^{2}', '= 10(0.5)^{5} = 0.3125'),
    'conditional': part('$P(A) = 0.5$, $P(B) = 0.4$ and $P(A ∩ B) = 0.1$. Find $P(A | B)$ and $P(A ∪ B)$.', '$P(A | B) = 0.25$, $P(A ∪ B) = 0.8$',
                        [{'type': 'value', 'compute': '0.1/0.4', 'answer': 1}, {'type': 'value', 'compute': '0.5 + 0.4 - 0.1', 'answer': 2}],
                        'P(A | B) = P(A ∩ B)/P(B) = 0.1/0.4 = 0.25', 'P(A ∪ B) = P(A) + P(B) - P(A ∩ B) = 0.5 + 0.4 - 0.1 = 0.8'),
    'confidence interval': part('A sample of $36$ has mean $75$ and standard deviation $6$. Find a 95% confidence interval.', '$(73.04, 76.96)$', {'type': 'value', 'compute': '(75 - 1.96 · 6/√36, 75 + 1.96 · 6/√36)', 'round': 2},
                                'E = 1.96 · 6/√36 = 1.96', '75 ± 1.96'),
    'inverse sine': part('Find $dy/dx$ if $y = x sin^{-1}(4x)$.', '$dy/dx = sin^{-1}(4x) + (4x)/(√(1 - 16x^{2}))$', D('y = x sin^{-1}(4x)'),
                         ['dy/dx = 1 · sin^{-1}(4x) + x · 4/(√(1 - (4x)^{2}))', '= sin^{-1}(4x) + (4x)/(√(1 - 16x^{2}))']),
    'volume between curves': part('The region between $y = 2x$ and $y = x^{2}$ is turned around the x-axis. Find the volume.', '$64π/15$',
                                  V('π∫_{0}^{2} ((2x)^{2} - (x^{2})^{2}) dx'), {'work': 'x^{2} = 2x', 'why': 'The curves meet at $x = 0$ and $x = 2$.'},
                                  'π∫_{0}^{2} (4x^{2} - x^{4}) dx = π[4x^{3}/3 - x^{5}/5]_{0}^{2} = 64π/15'),
    'separate, y squared': part('Solve $dy/dx = 2xy^{2}$ with $y(0) = 1/3$.', '$y = 1/(3 - x^{2})$', {'type': 'fits', 'equations': ['dy/dx = 2xy^{2}', 'y(0) = 1/3']},
                                '~$dy/y^{2} = 2x dx$', '~$-1/y = x^{2} + C$', 'C = -3', 'y = 1/(3 - x^{2})'),
    'by parts twice': part('Find $∫ x^{2} cos 2x dx$.', '$(x^{2}/2) sin 2x + (x/2) cos 2x - (1/4) sin 2x + C$', I('∫ x^{2} cos 2x dx'),
                           {'work': '~$u = x^{2}$ and $dv = cos 2x dx$', 'why': 'So $du = 2x dx$ and $v = (1/2) sin 2x$.'}, '∫ x^{2} cos 2x dx = (x^{2}/2) sin 2x - ∫ x sin 2x dx',
                           {'work': '~For $∫ x sin 2x dx$ use $u = x$ and $dv = sin 2x dx$', 'why': 'So $v = -(1/2) cos 2x$.'},
                           '∫ x sin 2x dx = -(x/2) cos 2x + (1/4) sin 2x + C'),
    'trig substitution of u': part('Find $∫ (sin x)/((2 + cos x)^{2}) dx$.', '$1/(2 + cos x) + C$', I('∫ (sin x)/((2 + cos x)^{2}) dx'),
                                   'u = 2 + cos x', 'du = -sin x dx', '∫ (sin x)/((2 + cos x)^{2}) dx = -∫ u^{-2} du', '-∫ u^{-2} du = u^{-1} + C'),
    'substitution, turned around': part('Find $∫ 2x(x^{2} + 1)^{3} dx$.', '$(x^{2} + 1)^{4}/4 + C$', I('∫ 2x(x^{2} + 1)^{3} dx'), {'work': 'x^{2} + 1 = u', 'why': 'So $du = 2x dx$.'},
                                        '∫ 2x(x^{2} + 1)^{3} dx = ∫ u^{3} du = u^{4}/4 + C = (x^{2} + 1)^{4}/4 + C'),
    'parallel tangent': part('Where is the tangent line to $y = x^{2}$ parallel to $y = 4x + 1$?', '$(2, 4)$', {'type': 'find', 'given': 'f(x) = x^{2}', 'find': '(2, f(2))'},
                             {'work': 'dy/dx = 2x', 'why': 'The slope of $y = 4x + 1$ is $4$.'}, ['2x = 4', 'x = 2'], 'y = 2^{2} = 4'),
    'area, formula first': part('Find the area under $f(x) = x^{2}$ from $x = 0$ to $x = 3$.', '$9$', I('∫_{0}^{3} x^{2} dx'),
                                'A = ∫_{a}^{b} f(x) dx = ∫_{0}^{3} x^{2} dx = [x^{3}/3]_{0}^{3} = 9'),
    'events in words': part('Of $70$ seniors, $46$ drive. Find the probability that a senior drives.', '$23/35 ≈ 0.657$', {'type': 'value', 'compute': '46/70'},
                            'P(Drives | Senior) = 46/70 = 23/35', 'P(not Drives) = 1 - 23/35 = 12/35'),
    'expected value': part('A game pays $0$, $1$ or $5$ dollars with probability $0.5$, $0.3$ and $0.2$. Find $E(X)$.', '$E(X) = 1.3$', {'type': 'value', 'compute': '0(0.5) + 1(0.3) + 5(0.2)'},
                           'E(X) = 0(0.5) + 1(0.3) + 5(0.2) = 1.3'),
    'p-value': part('Bags have mean $500$ g and standard deviation $15$ g. A sample of $36$ has mean $495$ g. Find $z$ and the two-tailed p-value.', '$z = -2$, p-value $≈ 0.0455$',
                    [{'type': 'value', 'compute': '(495 - 500)/(15/√36)', 'answer': 1}, {'type': 'value', 'compute': '2(0.02275)', 'round': 4, 'answer': 2}],
                    'z = (495 - 500)/(15/√36) = -5/2.5 = -2', 'P(z < -2) ≈ 0.02275', {'note': 'Both tails count: p-value $= 2(0.02275) ≈ 0.0455$.'}),
    'interval with z*': part('A sample of $64$ has mean $72$ and standard deviation $12$. Find a 95% confidence interval ($z* = 1.96$).', '$(69.06, 74.94)$',
                             {'type': 'value', 'compute': '(72 - 1.96 · 12/√64, 72 + 1.96 · 12/√64)'}, 'SE = 12/√64 = 1.5', 'E = z* · SE = 1.96 · 1.5 = 2.94'),
    'best fit, whole line': part('Find the line of best fit for $(1, 3)$, $(2, 7)$, $(3, 8)$, $(4, 12)$, $(5, 15)$.', '$ŷ = 2.9x + 0.3$',
                                 {'type': 'stats', 'x': [1, 2, 3, 4, 5], 'y': [3, 7, 8, 12, 15], 'find': ['slope', 'intercept']}, 'm = 29/10 = 2.9', 'b = 9 - 2.9(3) = 0.3'),
}


# Mistakes students and answer keys really make, put into the keys above: (which key, what to change, what to change it to).
# Every one has to be caught.
PLANTED = [
    ('power rule', '$f\'(x) = 12x^{2} - 5$', '$f\'(x) = 12x^{2} - 3$'),
    ('power rule', '= 12x^{2} - 5', '= 12x^{3} - 5'),
    ('product rule', 'dy/dx = 3x^{2} sin x + x^{3} cos x', 'dy/dx = 3x^{2} cos x'),
    ('product rule', "v' = cos x", "v' = -cos x"),
    ('product rule', "y' = u'v + uv'", "y' = u'v'"),
    ('product rule, named', "(uv)' = u'v + uv'", "(uv)' = u'v - uv'"),
    ('quotient rule', '-2x^{2} - 2x + 6)/(x^{2} + 3)^{2}$', '2x^{2} + 2x - 6)/(x^{2} + 3)^{2}$'),
    ('quotient rule', '(2x^{2} + 6 - 4x^{2} - 2x)', '(2x^{2} + 6 - 4x^{2} + 2x)'),
    ('chain rule', '$dy/dx = 30x(3x^{2} + 1)^{4}$', '$dy/dx = 5(3x^{2} + 1)^{4}$'),
    ('chain rule', 'du/dx = 6x', 'du/dx = 3x'),
    ('chain rule', '= 5(3x^{2} + 1)^{4} · 6x', '= 5(3x^{2} + 1)^{4} · 6'),
    ('log and root', '+ 1/(2√x)$', '+ 1/√x$'),
    ('log and root', '= 1/(x^{2} + 1) · 2x', '= 1/(2x)'),
    ('slope at a point', "$f'(3) = 15$", '$-9$'),
    ('slope at a point', "f'(x) = 3x^{2} - 12", "f'(x) = 3x^{2} - 12x"),
    ('second derivative', "$f''(x) = 12x^{2} - 12x$", '$4x^{3} - 6x^{2}$'),
    ('second derivative', "f'(x) = 4x^{3} - 6x^{2}", "f'(x) = 4x^{3} - 6x"),
    ('tangent line', '$y = 2x - 9$', '$y = 2x - 3$'),
    ('tangent line', 'y = 3^{2} - 4(3) = -3', 'y = 3^{2} - 4(3) = 3'),
    ('tangent line', 'y = 2x - 6 - 3', 'y = 2x - 6 + 3'),
    ('tangent line', 'm = 2(3) - 4 = 2', 'm = 2(3) - 4 = 3'),
    ('normal line', '$y = -4x + 18$', '$y = (1/4)x + 1$'),
    ('normal line', 'y - 2 = -4(x - 4)', 'y - 2 = 4(x - 4)'),
    ('implicit', '$dy/dx = -x/y$', '$dy/dx = -y/x$'),
    ('implicit', '2x + 2y dy/dx = 0', '2x + 2y = 0'),
    ('implicit', '2y dy/dx = -2x', '2y dy/dx = 2x'),
    ('implicit at a point', '$dy/dx = -4/5$', '$dy/dx = -5/4$'),
    ('implicit at a point', '2x + y + x dy/dx + 2y dy/dx = 0', '2x + x dy/dx + 2y dy/dx = 0'),
    ('implicit tangent', '+ 25/4$', '+ 7/4$'),
    ('critical numbers', '$x = -1$ and $x = 3$', '$x = 1$ and $x = -3$'),
    ('critical numbers', '$x = -1$ and $x = 3$', '$x = 3$'),
    ('critical numbers', "f'(x) = 3x^{2} - 6x - 9", "f'(x) = 3x^{2} - 6x - 8"),
    ('critical numbers', '3(x - 3)(x + 1) = 0', '3(x + 3)(x - 1) = 0'),
    ('critical numbers', '3(x - 3)(x + 1) = 0', '3(x - 3)(x + 1)(x - 5) = 0'),
    ('critical numbers', '$x = 3$ or $x = -1$', '$x = 3$ or $x = 1$'),
    ('increasing', '$x < -2$ or $x > 2$', '$-2 < x < 2$'),
    ('increasing', "f'(x) = 3x^{2} - 12", "f'(x) = 6x^{2} - 24"),
    ('absolute maximum', 'Maximum $18$', 'Maximum $2$'),
    ('absolute maximum', 'minimum $-2$', 'minimum $0$'),
    ('absolute maximum', 'f(1) = 1 - 3 = -2', 'f(1) = 1 - 3 = 2'),
    ('absolute maximum', 'x = ±1', 'x = ±3'),
    ('local extremes', 'At $x = -2$', 'At $x = 2$'),
    ('local extremes', "f''(-2) = -12", "f''(-2) = 12"),
    ('inflection', 'At $x = 2$', 'At $x = 0$'),
    ('inflection', "f''(x) = 6x - 12", "f''(x) = 6x + 12"),
    ('optimization', '$1250$', '$2500$'),
    ('optimization', "A'(x) = 100 - 4x", "A'(x) = 100 - 2x"),
    ('mean value theorem', '$c = 3$', '$c = 2$'),
    ('mean value theorem', '2c - 2 = 4', '2c + 2 = 4'),
    ('limit', '$6$', '$0$'),
    ('limit', '= x + 3', '= x - 3'),
    ('limit at infinity', '$3/2$', '$∞$'),
    ('limit at infinity', '(3 + 0)/(2 - 0) = 3/2', '(3 + 0)/(2 - 0) = 2/3'),
    ('limit that is not there', 'It does not exist', '$1$'),
    ('limit that is not there', 'lim_{x→0^{-}} |x|/x = -1', 'lim_{x→0^{-}} |x|/x = 1'),
    ('infinite limit', '$∞$', '$-∞$'),
    ('hospital', '= lim_{x→0} e^{x}/cos x', '= lim_{x→0} e^{x}/sin x'),
    ('power integral', '$2x^{3} - 2x^{2} + 5x + C$', '$2x^{3} - 2x^{2} + 5x$'),
    ('power integral', '$2x^{3} - 2x^{2} + 5x + C$', '$12x - 4 + C$'),
    ('power integral', '4 · x^{2}/2', '4 · x^{2}'),
    ('substitution', '$sin(x^{2}) + C$', '$-sin(x^{2}) + C$'),
    ('substitution', '$sin(x^{2}) + C$', '$x^{2} sin(x^{2}) + C$'),
    ('substitution', 'du = 2x dx', 'du = 2 dx'),
    ('substitution', '= ∫ cos u du', '= 2 ∫ cos u du'),
    ('log integral', '$(1/2)ln|x^{2} - 4| + C$', '$(1/2)ln(x^{2} - 4) + C$'),
    ('log integral', '$(1/2)ln|x^{2} - 4| + C$', '$ln|x^{2} - 4| + C$'),
    ('by parts', '$xe^{x} - e^{x} + C$', '$xe^{x} + e^{x} + C$'),
    ('by parts', '∫ u dv = uv - ∫ v du', '∫ u dv = uv + ∫ v du'),
    ('by parts', '= xe^{x} - ∫ e^{x} dx', '= xe^{x} - ∫ xe^{x} dx'),
    ('definite', '$12$', '$8$'),
    ('definite', '[x^{3} + x^{2}]', '[x^{3} + 2x^{2}]'),
    ('definite with F', 'F(x) = ln x', 'F(x) = -1/x^{2}'),
    ('changing the ends', '$15/4$', '$1/4$'),
    ('changing the ends', 'x = 1 ⇒ u = 2', 'x = 1 ⇒ u = 1'),
    ('changing the ends', '= ∫_{1}^{2} u^{3} du', '= ∫_{0}^{1} u^{3} du'),
    ('area between curves', '$9/2$', '$-9/2$'),
    ('area between curves', '$x = 0$ or $x = 3$', '$x = 0$ or $x = 4$'),
    ('volume', '$8π$', '$16π/3$'),
    ('volume', '= π[x^{2}/2]_{0}^{4}', '= π[x^{3}/3]_{0}^{4}'),
    ('diverging', 'It diverges', '$1$'),
    ('improper', '[-1/x]_{1}^{b}', '[1/x]_{1}^{b}'),
    ('initial value', '$F(x) = 2x^{3} - 2x + 5$', '$F(x) = 2x^{3} - 2x + 3$'),
    ('initial value', '$F(x) = 2x^{3} - 2x + 5$', '$F(x) = 2x^{3} - 2x + C$'),
    ('initial value', 'C = 5', 'C = 1'),
    ('height from a rate', '$21$', '$15$'),
    ('height from a rate', '= 3t^{2} - 4t + C', '= 6t^{2} - 4t + C'),
    ('height from a rate', '^C = 6', '^C = 4'),
    ('height from a rate', '^h(t) = 3t^{2} - 4t + 6', '^h(t) = 3t^{2} - 4t + 5'),
    ('height from a rate', '^h(t) = 3t^{2} - 4t + 6', '^h(t) = 3t^{3} - 4t + 6'),
    ('height, on two lines', '^= 3t^{2} - 4t + C', '^= 3t^{2} + 4t + C'),
    ('height, on two lines', '^C = 6', '^C = 5'),
    ('y at a number', 'y(2) = (2^{2} - 3)^{4} = 1', 'y(2) = (2^{2} - 3)^{4} = 4'),
    ('y at a number', '$y = 16x - 31$', '$y = 4x - 7$'),
    ('one case or the other', '^Either $6x = 0$ or $x^{2} - 4 = 0$. Leave out $x = -2$.', '^Either $6x = 6$ or $x^{2} - 4 = 0$. Leave out $x = -2$.'),
    ('one case or the other', 'minimum $-64$', 'minimum $-27$'),
    ('a place in a reason', '^k = -1', '^k = 1'),
    ('separable', '$y = 3e^{x^{2}}$', '$y = e^{x^{2}} + 2$'),
    ('separable', '(1/y) dy = 2x dx', 'y dy = 2x dx'),
    ('separable', 'ln|y| = x^{2} + C', 'ln|y| = 2x^{2} + C'),
    ('separable', '^C = 3', '^C = 1'),
    ('general solution', '$y = x^{3} + C$', '$y = x^{3}$'),
    ('ladder', '$dy/dt = -3/2$', '$dy/dt = 3/2$'),
    ('ladder', '$3/2$ ft/s', '$2/3$ ft/s'),
    ('ladder', '2(6)(2) + 2(8) dy/dt = 0', '2(6)(2) + 2(6) dy/dt = 0'),
    ('cone', '≈ 0.16$', '≈ 0.04$'),
    ('cone', '= πh^{3}/12', '= πh^{3}/6'),
    ('particle', '$t = 1$ and $t = 3$', '$t = 0$ and $t = 3$'),
    ('average value', '$3$', '$9$'),
    ('mean and median', 'Mean $18$', 'Mean $18.5$'),
    ('mean and median', 'median $15.5$', 'median $15$'),
    ('mean and median', '108/6 = 18', '108/6 = 17'),
    ('standard deviation', '$s ≈ 3.61$', '$s ≈ 2.94$'),
    ('standard deviation', '= 9 + 1 + 16 = 26', '= 9 + 1 + 16 = 25'),
    ('quartiles', '$Q_{1} = 3$', '$Q_{1} = 3.5$'),
    ('two modes', '$2$ and $7$', '$2$'),
    ('no outliers', 'No, there are none', 'Yes: $10$'),
    ('best fit', 'Slope $1.4$', 'Slope $1.5$'),
    ('best fit', 'x̄ = 2.5', 'x̄ = 3'),
    ('normal', '$0.9332$', '$0.0668$'),
    ('normal', '$93.32%$', '$0.9332%$'),
    ('normal', 'z = (87 - 75)/8 = 1.5', 'z = (75 - 87)/8 = 1.5'),
    ('normal between', '$0.7745$', '$0.6826$'),
    ('inverse normal', '$x ≈ 628$', '$x ≈ 372$'),
    ('inverse normal, from the table', 'z ≈ 1.28', 'z ≈ -1.28'),
    ('binomial', '$5/16 = 0.3125$', '$1/32$'),
    ('binomial', '= C(5, 3)(0.5)^{3}', '= C(5, 2)(0.5)^{2}'),
    ('conditional', 'P(A | B) = 0.25', 'P(A | B) = 0.2'),
    ('confidence interval', '(73.04, 76.96)', '(63.24, 86.76)'),
    ('confidence interval', '(73.04, 76.96)', '(73.05, 76.96)'),
    ('inverse sine', '+ (4x)/(√(1 - 16x^{2}))$', '+ (4x)/(√(1 - 4x^{2}))$'),
    ('inverse sine', 'x · 4/(√(1 - (4x)^{2}))', 'x · 1/(√(1 - (4x)^{2}))'),
    ('volume between curves', '$64π/15$', '$16π/15$'),
    ('volume between curves', 'x = 2$.', 'x = 3$.'),
    ('volume between curves', '(4x^{2} - x^{4})', '(2x - x^{2})^{2}'),
    ('separate, y squared', '$y = 1/(3 - x^{2})$', '$y = -1/x^{2} + 1/3$'),
    ('separate, y squared', '$dy/y^{2} = 2x dx$', '$dy/y = 2x dx$'),
    ('separate, y squared', 'C = -3', 'C = 3'),
    ('by parts twice', '- (1/4) sin 2x + C$', '+ (1/4) sin 2x + C$'),
    ('by parts twice', 'dv = cos 2x dx', 'dv = cos x dx'),
    ('by parts twice', 'dv = sin 2x dx', 'dv = cos 2x dx'),
    ('by parts twice', 'v = (1/2) sin 2x', 'v = 2 sin 2x'),
    ('trig substitution of u', 'du = -sin x dx', 'du = sin x dx'),
    ('trig substitution of u', '= -∫ u^{-2} du', '= ∫ u^{-2} du'),
    ('substitution, turned around', 'x^{2} + 1 = u', 'x^{2} - 1 = u'),
    ('substitution, turned around', '= u^{4}/4 + C', '= u^{4}/3 + C'),
    ('parallel tangent', '$(2, 4)$', '$(4, 2)$'),
    ('parallel tangent', 'dy/dx = 2x', 'dy/dx = 3x'),
    ('parallel tangent', '^x = 2', '^x = 3'),
    ('parallel tangent', 'y = 2^{2} = 4', 'y = 2^{2} = 5'),
    ('area, formula first', '[x^{3}/3]', '[x^{3}/2]'),
    ('events in words', '$23/35 ≈ 0.657$', '$23/35 ≈ 0.667$'),
    ('events in words', '= 46/70 = 23/35', '= 46/70 = 23/36'),
    ('expected value', '$E(X) = 1.3$', '$E(X) = 2$'),
    ('expected value', '= 0(0.5) + 1(0.3) + 5(0.2) = 1.3', '= 0(0.5) + 1(0.3) + 5(0.2) = 1.5'),
    ('p-value', '$≈ 0.0455$', '$≈ 0.0228$'),
    ('p-value', '= 2(0.02275) ≈ 0.0455', '= 2(0.02275) ≈ 0.0544'),
    ('interval with z*', '= 1.96 · 1.5 = 2.94', '= 1.96 · 1.5 = 2.49'),
    ('best fit, whole line', '2.9x + 0.3', '0.3x + 2.9'),
    ('best fit, whole line', '2.9x + 0.3', '3x'),
]


def change(p, old, new):
    """The same problem with one piece of its answer or steps changed. ^ means the whole line has to be this."""
    p, old, whole = copy.deepcopy(p), old.lstrip('^'), old.startswith('^')
    new = new.lstrip('^')

    def fix(text):
        return new if whole and text == old else text.replace(old, new) if not whole else text
    before = copy.deepcopy(p)
    if not whole:
        p['answer'] = fix(p['answer'])
    if p == before:
        for s, key in [(s, key) for s in p['steps'] for key in ('work', 'why', 'note') if key in s]:
            s[key] = [fix(t) for t in s[key]] if isinstance(s[key], list) else fix(s[key])
            if p != before:
                break
    assert p != before, f'{old} is not in the key'
    return p


def check(p, **test):
    test = {'title': 'One part', 'angles': 'radians', 'problems': [{'parts': [copy.deepcopy(p)]}], **test}
    report = C.check_test(test)
    return report, report.parts[0]


def report_on(job):
    """One line about one key, for "show"."""
    started = time.time()
    if len(job) == 1:
        report, one = check(GOOD[job[0]])
        out = f'{"ok" if report.ok else "BAD"}  {job[0]} | {one.level} | {"; ".join(one.how)} | true {one.true} | not checked {one.unchecked}'
    else:
        one = check(change(GOOD[job[0]], *job[1:]))[1]
        out = f'{"caught" if one.wrong else "MISSED"}  {job[0]}: {job[1]}  ->  {job[2]}'
    return f'{time.time() - started:5.1f}s  ' + '\n          -> '.join([out] + one.wrong)


class Calculus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        jobs = [(name,) for name in GOOD] + PLANTED
        with multiprocessing.Pool(min(6, multiprocessing.cpu_count())) as pool:
            cls.lines = pool.map(report_on, jobs)

    def test_right_keys_pass(self):
        for line in self.lines[:len(GOOD)]:
            with self.subTest(line):
                self.assertIn('s  ok  ', line)

    def test_a_number_from_nowhere_is_listed(self):
        self.assertEqual(check(GOOD['tangent line'])[1].unchecked, [])
        self.assertIn(('step 1', 'x = 4', 'nothing before it gives this'), check(change(GOOD['tangent line'], 'x = 3', 'x = 4'))[1].unchecked)

    def test_planted_mistakes_are_caught(self):
        for line in self.lines[len(GOOD):]:
            with self.subTest(line):
                self.assertIn('s  caught  ', line)


if __name__ == '__main__':
    if sys.argv[1:] == ['show']:                                    # everything the checker says about each key, a few at a time
        with multiprocessing.Pool(6) as pool:
            for line in pool.imap(report_on, [(name,) for name in GOOD] + PLANTED):
                print(line, flush=True)
    else:
        unittest.main()
