"""Run with:  python3 -m unittest discover tests

Right answers have to pass and wrong ones have to be caught. The PDF tests are skipped when reportlab isn't installed.
"""
import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / 'skills' / 'retake'
sys.path.insert(0, str(SKILL / 'scripts'))
import check as C
from mathread import Expr, MathError, parse, unwrap, value

EXAMPLE = json.loads((ROOT / 'examples' / 'test.json').read_text(encoding='utf-8'))
try:
    import reportlab
except ImportError:
    reportlab = None


def run(part, **test):
    """Checks one part by itself."""
    part = copy.deepcopy(part)
    part.setdefault('steps', [{'note': 'No steps here.'}])
    report = C.check_test({'title': 'One part', 'problems': [{'parts': [part]}], **test})
    return report, report.parts[0]


def part(ask, answer, check, *steps):
    return {'ask': ask, 'answer': answer, 'check': check, 'steps': [s if isinstance(s, dict) else {'work': s} for s in steps] or [{'note': 'None.'}]}


GOOD = {
    'flip': part('Solve $-2x + 3 < 7$.', '$x > -2$', {'type': 'inequality', 'inequality': '-2x + 3 < 7'}, '-2x < 4', 'x > -2'),
    'quadratic inequality': part('Solve $x^{2} - 2x - 3 > 0$.', '$x < -1$ or $x > 3$',
                                 {'type': 'inequality', 'inequality': 'x^{2} - 2x - 3 > 0'},
                                 '(x - 3)(x + 1) > 0', '~$x = 3$ or $x = -1$', '~$x < -1$ or $x > 3$'),
    'absolute value inequality': part('Solve $|2x - 1| ≤ 5$.', '$-2 ≤ x ≤ 3$', {'type': 'inequality', 'inequality': '|2x - 1| ≤ 5'},
                                      '-5 ≤ 2x - 1 ≤ 5', '-4 ≤ 2x ≤ 6', '-2 ≤ x ≤ 3'),
    'fraction inequality': part('Solve $(x + 1)/(x - 2) ≤ 0$.', '$-1 ≤ x < 2$', {'type': 'inequality', 'inequality': '(x + 1)/(x - 2) ≤ 0'}),
    'always true': part('Solve $x^{2} + 4 > 0$.', 'All real numbers', {'type': 'inequality', 'inequality': 'x^{2} + 4 > 0'}),
    'no solution': part('Solve $√(x + 5) = -3$.', 'No solution',
                        {'type': 'solve', 'equation': '√(x + 5) = -3', 'no_solution': True, 'rejected': '4'}, 'x + 5 = 9'),
    'linear': part('Solve $2(x - 3) = 5x + 9$.', '$x = -5$', {'type': 'solve', 'equation': '2(x - 3) = 5x + 9'},
                   '2x - 6 = 5x + 9', '-15 = 3x', 'x = -5'),
    'square': part('Solve $x^{2} + 6x + 2 = 0$.', '$x = -3 ± √7$', {'type': 'solve', 'equation': 'x^{2} + 6x + 2 = 0'},
                   'x^{2} + 6x + 9 = 7', '(x + 3)^{2} = 7', 'x + 3 = ±√7', 'x = -3 ± √7'),
    'log': part('Solve $3^{x} = 20$ to the nearest hundredth.', '$x ≈ 2.73$', {'type': 'solve', 'equation': '3^{x} = 20', 'round': 2},
                'x = log 20/log 3', 'x ≈ 2.73'),
    'expand': part('Expand $(2x - 5)^{2}$.', '$4x^{2} - 20x + 25$', {'type': 'equal', 'expression': '(2x - 5)^{2}', 'form': 'expanded'},
                   '(2x - 5)(2x - 5) = 4x^{2} - 10x - 10x + 25'),
    'add fractions': part('Simplify $1/x + 1/(x + 1)$.', '$(2x + 1)/(x(x + 1))$', {'type': 'equal', 'expression': '1/x + 1/(x + 1)'}),
    'divide fractions': part('Simplify $1/2 ÷ 3/4$.', '$2/3$', {'type': 'value', 'expression': '1/2 ÷ 3/4', 'form': 'lowest_terms'},
                             '1/2 ÷ 3/4 = 1/2 · 4/3 = 4/6 = 2/3'),
    'line': part('Find the line with slope $-2$ through $(3, 1)$.', '$y = -2x + 7$',
                 {'type': 'fits', 'equations': ['y(3) = 1', 'y(4) - y(3) = -2']}, 'y - 1 = -2(x - 3)', 'y = -2x + 7'),
    'complex': part('Let $z = 3 - 4i$ and $w = 1 + 2i$. Find $zw$.', '$11 + 2i$', {'type': 'find', 'given': ['z = 3 - 4i', 'w = 1 + 2i'], 'find': 'zw'},
                    '(3 - 4i)(1 + 2i) = 3 + 6i - 4i - 8i^{2} = 11 + 2i'),
    'same point': part('Which are the same point as $(4, 30°)$? $(-4, 210°)$, $(4, -30°)$, $(4, 390°)$', '$(-4, 210°)$ and $(4, 390°)$',
                       {'type': 'point', 'given': '(4, 30°)', 'choices': True}),
    'recursive': part('Write a recursive rule for $3$, $6$, $12$, $24$, ...', '$t_{1} = 3$ and $t_{n+1} = 2t_{n}$',
                      {'type': 'sequence', 'given': {'terms': ['3', '6', '12', '24']}, 'find': 'rule'}),
    'sum': part('Find the sum of the first 10 terms of $t_{n} = 4n + 3$.', '$250$',
                {'type': 'sequence', 'given': {'formula': 't_{n} = 4n + 3'}, 'find': 'sum', 'which': 10}),
    'which term': part('Which is the first term of $t_{n} = 4n + 3$ over 100?', 'Term $25$',
                       {'type': 'sequence', 'given': {'formula': 't_{n} = 4n + 3'}, 'find': 'which', 'where': 't_{n} > 100'}),
    'kind': part('Arithmetic, geometric or neither? $2$, $6$, $18$, $54$', 'Geometric, $r = 3$',
                 {'type': 'sequence', 'given': {'terms': ['2', '6', '18', '54']}, 'find': 'kind'}),
    'perfect square': part('Factor $4x^{2} - 20x + 25$.', '$(2x - 5)^{2}$', {'type': 'equal', 'expression': '4x^{2} - 20x + 25', 'form': 'factored'},
                           '4x^{2} - 20x + 25 = (2x - 5)^{2}'),
    'formula, then which term': part('For $0$, $5$, $16$, $33$, $56$, ..., write a formula. Then find which term is $385$.', '$t_{n} = 3n^{2} - 4n + 1$, and $n = 12$',
                                     [{'type': 'sequence', 'given': {'terms': ['0', '5', '16', '33', '56']}, 'find': 'formula', 'answer': 1},
                                      {'type': 'sequence', 'given': {'terms': ['0', '5', '16', '33', '56']}, 'find': 'which', 'where': 't_{n} = 385', 'answer': 2}],
                                     't_{n} = 3n^{2} - 4n + 1', '3n^{2} - 4n - 384 = (n - 12)(3n + 32) = 0', 'n = 12'),
    'which listed term': part('$0$, $5$, $16$, $33$, $56$, ... Which term is $385$?', '$n = 12$',
                              {'type': 'sequence', 'given': {'terms': ['0', '5', '16', '33', '56']}, 'find': 'which', 'where': 't_{n} = 385'}),
    'two terms': part('An arithmetic sequence has $t_{4} = 11$ and $t_{9} = -14$. Find a formula.', '$t_{n} = 31 - 5n$', {'type': 'fits', 'equations': ['t_{4} = 11', 't_{9} = -14']},
                      'd = (-14 - 11)/(9 - 4) = -5', 't_{1} = 11 - 3(-5) = 26', 't_{n} = 26 - 5(n - 1) = 31 - 5n'),
    'two names': part('Write $(-4, 300°)$ with $r > 0$, then with $r < 0$ and a negative angle.', '$(4, 120°)$ and $(-4, -60°)$',
                      {'type': 'point', 'given': '(-4, 300°)', 'forms': [['r > 0'], ['r < 0', '-360° < θ < 0°']]}, '~$(-4, 300°) = (4, 120°)$', '~Keep $r = -4$: $300° - 360° = -60°$'),
    'rounded angle': part('Convert $(-3, -7)$ to polar, with $θ$ to the nearest degree.', '$r = √58$, $θ ≈ 247°$',
                          [{'type': 'value', 'compute': '√((-3)^{2} + (-7)^{2})', 'answer': 1}, {'type': 'value', 'compute': 'tan^{-1}((-7)/(-3)) + 180', 'round': 0, 'answer': 2}],
                          'tan^{-1}(7/3) ≈ 66.80°', '~$θ ≈ 180° + 66.80° = 246.80°$, so $247°$'),
    'fixed point': part('A loan grows 1.5% a month and \\$250 is paid each month. What balance stays the same?', 'About $16666.67$',
                        {'type': 'value', 'compute': '250/0.015', 'round': 2}, 'b = 1.015b - 250', '0.015b = 250', 'b = 250/0.015 ≈ 16666.67'),
    'ferris wheel': part('A ride lasts $24$ minutes. Your height is $h = 11 - 10 cos(30t)$ meters, where $30t$ is in degrees. When are you $16$ meters high?',
                         '$t = 4$, $t = 8$, $t = 16$ and $t = 20$ minutes',
                         {'type': 'solve', 'for': 't', 'given': 'h = 16', 'equation': 'h = 11 - 10 cos(30t)', 'interval': [0, 24]},
                         {'work': '11 - 10 cos(30t) = 16', 'why': 'The ride goes from $t = 0$ to $t = 24$.'}, 'cos(30t) = -1/2',
                         {'work': ['30t = 120', '30t = 240'], 'only': ['4', '8']}, {'work': ['30t = 480', '30t = 600'], 'only': ['16', '20']}),
    'ball': part('A ball is $-5t^{2} + 15t + 20$ meters high after $t$ seconds. When does it hit the ground?', '$t = 4$ seconds',
                 {'type': 'solve', 'for': 't', 'equation': '-5t^{2} + 15t + 20 = 0', 'interval': [0, 50], 'rejected': '-1'},
                 '-5(t - 4)(t + 1) = 0', {'work': '~$t = 4$ or $t = -1$', 'why': '$t - 4 = 0$ gives $4$, and $t + 1 = 0$ gives $-1$.'},
                 {'work': 't = 4', 'why': 'Time starts at $t = 0$.'}),
    'whole number': part('A shop makes 200 deliveries, and the part that is late is $0.7881$. About how many are late?', 'About $158$ deliveries',
                         {'type': 'value', 'compute': '200 · 0.7881', 'round': 0}, '200(0.7881) = 157.62 ≈ 158'),
    'lone sign': part('Solve $x^{2} = 9$.', '$x = 3$ and $x = -3$', {'type': 'solve', 'equation': 'x^{2} = 9'}, {'work': 'x = ±3', 'why': 'A square root needs a $±$.'}),
    'a or b': part('$P(A) = 0.35$, $P(B) = 0.45$ and $P(A ∩ B) = 0.15$. Find $P(A ∪ B)$.', '$0.65$',
                   {'type': 'probability', 'given': ['P(A) = 0.35', 'P(B) = 0.45', 'P(A ∩ B) = 0.15'], 'find': 'P(A ∪ B)'},
                   ['P(A ∪ B) = P(A) + P(B) - P(A ∩ B)', '= 0.35 + 0.45 - 0.15 = 0.65']),
    'backward': part('$P(A) = 0.5$, $P(B) = 0.4$ and $P(A ∪ B) = 0.7$. Find $P(A ∩ B)$ and $P(A | B)$.', '$P(A ∩ B) = 0.2$ and $P(A | B) = 1/2$',
                     {'type': 'probability', 'given': ['P(A) = 0.5', 'P(B) = 0.4', 'P(A ∪ B) = 0.7'], 'find': ['P(A ∩ B)', 'P(A | B)']},
                     'P(A ∩ B) = 0.5 + 0.4 - 0.7 = 0.2', 'P(A | B) = P(A ∩ B)/P(B) = 0.2/0.4 = 1/2'),
    'independent': part('$A$ and $B$ are independent, with $P(A) = 0.3$ and $P(B) = 0.2$. Find $P(A ∪ B)$.', '$0.44$',
                        {'type': 'probability', 'given': ['P(A) = 0.3', 'P(B) = 0.2'], 'independent': True, 'find': 'P(A ∪ B)'},
                        'P(A ∩ B) = 0.3(0.2) = 0.06', 'P(A ∪ B) = 0.3 + 0.2 - 0.06 = 0.44'),
    'neither': part('$P(Case) = 0.55$, $P(Charger) = 0.4$ and $P(Case ∩ Charger) = 0.25$. Find $P(not Case ∩ not Charger)$.', '$0.3$',
                    {'type': 'probability', 'given': ['P(Case) = 0.55', 'P(Charger) = 0.4', 'P(Case ∩ Charger) = 0.25'], 'find': 'P(not Case ∩ not Charger)'},
                    'P(Case ∪ Charger) = 0.55 + 0.4 - 0.25 = 0.7', '1 - 0.7 = 0.3'),
    'events in a sentence': part('$P(A) = 0.3$ and $P(B) = 0.5$, and they never happen together. Find $P(A ∪ B)$.', '$0.8$', {'type': 'value', 'compute': '0.3 + 0.5'},
                                 {'work': '0.3 + 0.5 = 0.8', 'why': '$A ∪ B$ means A or B or both, and $A ∩ B$ is empty here.'}),
    'a letter inside a function': part('$f(x) = x^{2} + kx$ and $f(2) = 10$. Find $k$.', '$k = 3$', {'type': 'solve', 'for': 'k', 'given': 'f(x) = x^{2} + kx', 'equation': 'f(2) = 10'},
                                       'f(2) = 4 + 2k', '4 + 2k = 10', 'k = 3'),
    'sum sign': part('Find the standard deviation of the sample 2, 5, 9, 12. Round to 2 decimal places.', '$s ≈ 4.40$',
                     {'type': 'stats', 'data': [2, 5, 9, 12], 'find': 'sample standard deviation', 'round': 2},
                     'x̄ = 28/4 = 7', 'Σ(x - x̄)^{2} = 25 + 4 + 4 + 25 = 58', 's = √((Σ(x - x̄)^{2})/(n - 1)) = √(58/3) ≈ 4.40'),
    'match': dict(part('Match each equation to its graph. (i) $r = 3 sin θ$ (ii) $r = 3$', '(i) B, (ii) A',
                       {'type': 'match', 'equations': {'i': 'r = 3 sin θ', 'ii': 'r = 3'}}),
                  figure={'type': 'row', 'figures': [{'type': 'polar', 'title': 'A', 'curves': ['r = 3']},
                                                     {'type': 'polar', 'title': 'B', 'curves': ['r = 3 sin θ']}]}),
}

# what a wrong key could say: (the good one, 'answer' or a step number, the wrong text)
BAD = [
    ('flip', 'answer', '$x < -2$'), ('flip', 'answer', '$x ≥ -2$'), ('flip', 2, 'x < -2'),
    ('quadratic inequality', 'answer', '$-1 < x < 3$'), ('quadratic inequality', 2, '~$x = 3$ or $x = 1$'),
    ('absolute value inequality', 'answer', '$-2 < x < 3$'), ('fraction inequality', 'answer', '$-1 ≤ x ≤ 2$'),
    ('always true', 'answer', 'No solution'), ('no solution', 'answer', '$x = 4$'), ('linear', 'answer', '$x = 5$'), ('linear', 1, '2x - 3 = 5x + 9'),
    ('square', 'answer', '$x = 3 ± √7$'), ('square', 'answer', '$x = -3 + √7$'), ('log', 'answer', '$x ≈ 2.72$'),
    ('expand', 'answer', '$4x^{2} + 25$'), ('add fractions', 'answer', '$2/(2x + 1)$'), ('divide fractions', 'answer', '$3/8$'),
    ('divide fractions', 'answer', '$4/6$'), ('line', 'answer', '$y = 2x - 5$'), ('line', 1, 'y + 1 = -2(x - 3)'),
    ('complex', 'answer', '$-5 + 2i$'), ('same point', 'answer', '$(-4, 210°)$'), ('same point', 'answer', '$(-4, 210°)$, $(4, -30°)$ and $(4, 390°)$'),
    ('recursive', 'answer', '$t_{1} = 3$ and $t_{n+1} = t_{n} + 3$'), ('sum', 'answer', '$43$'), ('which term', 'answer', 'Term $24$'),
    ('kind', 'answer', 'Arithmetic, $d = 4$'), ('kind', 'answer', 'Geometric, $r = 4$'), ('match', 'answer', '(i) A, (ii) B'),
    ('perfect square', 'answer', '$(2x + 5)^{2}$'), ('perfect square', 'answer', '$4x(x - 5) + 25$'), ('perfect square', 'answer', '$-(4x(5 - x) - 25)$'),
    ('formula, then which term', 'answer', '$t_{n} = 3n^{2} - 4n + 1$, and $n = 11$'), ('formula, then which term', 1, 't_{n} = 3n^{2} + 4n + 1'),
    ('formula, then which term', 2, '3n^{2} - 4n - 384 = (n - 12)(3n + 30) = 0'), ('formula, then which term', 3, 'n = 13'),
    ('which listed term', 'answer', '$n = 13$'), ('two terms', 'answer', '$t_{n} = 26 - 5n$'), ('two terms', 3, 't_{n} = 26 - 5(n - 1) = 21 - 5n'),
    ('two names', 'answer', '$(4, 120°)$ and $(-4, 60°)$'), ('two names', 2, '~Keep $r = -5$: $300° - 360° = -60°$'),
    ('fixed point', 1, 'b = 1.015b - 350'), ('fixed point', 2, '0.015b = 350'),
    ('rounded angle', 2, '~$θ ≈ 180° + 66.80° = 264.80°$, so $247°$'),
    ('ferris wheel', 'answer', '$t = 4$ and $t = 8$ minutes'), ('ferris wheel', 4, ['30t = 480', '30t = 660']), ('ferris wheel', 4, '30t = 480'),
    ('ball', 'answer', '$t = 4$ and $t = -1$ seconds'), ('ball', 2, '~$t = 4$ or $t = -2$'), ('ball', 3, 't = 5'),
    ('whole number', 'answer', 'About $157$ deliveries'), ('whole number', 'answer', 'About $42$ deliveries'), ('lone sign', 1, 'x = 3'),
    ('a or b', 'answer', '$0.8$'), ('a or b', 1, ['P(A ∪ B) = P(A) + P(B)', '= 0.35 + 0.45 = 0.8']),
    ('backward', 'answer', '$P(A ∩ B) = 0.9$ and $P(A | B) = 1/2$'), ('backward', 'answer', '$P(A ∩ B) = 0.2$ and $P(A | B) = 2/5$'),
    ('backward', 2, 'P(A | B) = P(A ∩ B)/P(A) = 0.2/0.5 = 2/5'),
    ('independent', 'answer', '$0.5$'), ('independent', 1, 'P(A ∩ B) = 0.3 + 0.2 = 0.5'), ('neither', 'answer', '$0.7$'), ('neither', 1, 'P(Case ∪ Charger) = 0.55 + 0.4 = 0.95'),
    ('events in a sentence', 'answer', '$0.65$'), ('a letter inside a function', 'answer', '$k = 5$'), ('a letter inside a function', 1, 'f(2) = 4 + k'),
    ('sum sign', 'answer', '$s ≈ 3.81$'), ('sum sign', 2, 'Σ(x - x̄)^{2} = 25 + 4 + 4 + 16 = 49'), ('sum sign', 3, 's = √((Σ(x - x̄)^{2})/n) = √(58/4) ≈ 3.81'),
]

# mistakes put into the example: (part, 'answer', 'work' or 'why', old text, new text)
PLANTED = [
    ('1a', 'answer', '(x + 7)(x - 4)', '(x - 7)(x + 4)'), ('1a', 'answer', '-2(x', '2(x'), ('1a', 'work', '+ 3x - 28', '- 3x + 28'),
    ('1b', 'answer', '(x - 2)(x + 2)', '(x^{2} - 4)'), ('1b', 'why', '= -4', '= 4'), ('1c', 'answer', '-(x', '(x'),
    ('2a', 'answer', '($x = -2$ is extraneous)', 'and $x = -2$'), ('2a', 'work', '(x - 5)(x + 2)', '(x + 5)(x - 2)'), ('2a', 'work', '√25 = 5', '√25 = -5'),
    ('2b', 'answer', '$x = 9$ ($x = 2$', '$x = 2$ ($x = 9$'), ('2b', 'work', '- 10x + 25', '+ 25'), ('2c', 'work', '- 40x', '- 20x'),
    ('2c', 'answer', '$x = 16$', '$x = 15$'), ('2d', 'work', '2^{4}', '2 · 4'), ('2d', 'answer', ' ($x = -2$ is extraneous)', ' and $x = -2$'),
    ('3a', 'answer', '4 + √10', '4 - √10'), ('3a', 'work', '= 16 - 10 = 6', '= 16 + 10 = 26'), ('3b', 'answer', '2 + √3', '4 + 2√3'),
    ('3b', 'work', '= 3 + 2√3 + 1', '= 3 + 1'), ('4a', 'answer', '135', '315'), ('4b', 'answer', '210', '30'), ('4b', 'answer', 'Magnitude $6$', 'Magnitude $36$'),
    ('4c', 'answer', '216.9', '36.9'), ('4c', 'answer', '216.9', '216.8'), ('4c', 'work', '⟨-4, -3⟩', '⟨-4, -7⟩'),
]


def example_part(name):
    return EXAMPLE['problems'][int(name[:-1]) - 1]['parts'][ord(name[-1]) - 97]


class Checker(unittest.TestCase):
    def test_example_is_right(self):
        report = C.check_test(EXAMPLE)
        self.assertTrue(report.ok, report.text())
        self.assertEqual({p.level for p in report.parts}, {C.FROM_PROBLEM})

    def test_good_answers_pass(self):
        for name, p in GOOD.items():
            with self.subTest(name):
                report, _ = run(p)
                self.assertTrue(report.ok, report.text())

    def test_bad_answers_are_caught(self):
        for name, where, text in BAD:
            with self.subTest(f'{name}: {text}'):
                p = copy.deepcopy(GOOD[name])
                if where == 'answer':
                    p['answer'] = text
                else:
                    p['steps'][where - 1]['work'] = text
                self.assertFalse(run(p)[0].ok)

    def test_planted_mistakes_are_caught(self):
        for name, where, old, new in PLANTED:
            with self.subTest(f'{name}: {old} -> {new}'):
                problem = EXAMPLE['problems'][int(name[:-1]) - 1]
                p = copy.deepcopy(example_part(name))
                p.pop('aims')
                before = json.dumps(p, ensure_ascii=False)
                if where == 'answer':
                    p['answer'] = p['answer'].replace(old, new, 1)
                else:
                    for step in p['steps']:
                        lines = step.get(where)
                        fixed = [x.replace(old, new) for x in lines] if isinstance(lines, list) else (lines or '').replace(old, new)
                        if lines and fixed != lines:
                            step[where] = fixed
                            break
                self.assertNotEqual(before, json.dumps(p, ensure_ascii=False), 'the mistake was not put in')
                self.assertFalse(C.check_test({'title': 'x', 'problems': [{**problem, 'parts': [p]}]}).ok)

    def test_wrong_reasons_are_caught(self):
        for name, step, why in [('ball', 2, '$t - 4 = 0$ gives $4$, and $t + 2 = 0$ gives $-2$.'), ('linear', 1, '$2(x - 3) = 2x - 3$ for every x.'),
                                ('quadratic roots', 2, 'Either $x - 3 = 0$ or $x - 1 = 0$.')]:
            with self.subTest(why):
                p = copy.deepcopy(GOOD.get(name) or part('Solve $x^{2} - x - 6 = 0$.', '$x = 3$ and $x = -2$', {'type': 'solve', 'equation': 'x^{2} - x - 6 = 0'},
                                                         '(x - 3)(x + 2) = 0', '~$x = 3$ or $x = -2$'))
                p['steps'][step - 1]['why'] = why
                self.assertFalse(run(p)[0].ok)

    def test_a_place_in_a_sentence_is_listed_and_not_wrong(self):
        p = copy.deepcopy(GOOD['linear'])
        p['steps'][0]['why'] = 'The two sides are not equal at $x = 1$.'
        report, one = run(p)
        self.assertTrue(report.ok, report.text())
        self.assertIn('x = 1', [math for _, math, _ in one.unchecked])

    def test_impossible_probabilities_are_caught(self):
        for given in (['P(A) = 0.6', 'P(B) = 0.5', 'P(A ∩ B) = 0.05'], ['P(A) = 0.6', 'P(B) = 0.5', 'P(A ∩ B) = 0.55']):
            text = ', '.join(f'${g}$' for g in given)
            self.assertFalse(run(part(f'{text}. Find $P(A ∪ B)$.', '$1.05$', {'type': 'probability', 'given': given, 'find': 'P(A ∪ B)'}))[0].ok)
        with self.subTest('not enough is given'):
            self.assertFalse(run(part('$P(A) = 0.6$ and $P(B) = 0.3$. Find $P(A ∪ B)$.', '$0.9$',
                                      {'type': 'probability', 'given': ['P(A) = 0.6', 'P(B) = 0.3'], 'find': 'P(A ∪ B)'}))[0].ok)

    def test_numbers_from_an_earlier_part_and_percents_count_as_printed(self):
        first = part('A store tests 3 phones. They last 8, 9 and 13 hours. Find the mean.', '$10$', {'type': 'stats', 'data': [8, 9, 13], 'find': 'mean'})
        second = part('Find the median.', '$9$', {'type': 'stats', 'data': [8, 9, 13], 'find': 'median'})
        third = part('55% buy a case, 40% a charger, and 25% both. What part buys a case or a charger?', '$0.7$', {'type': 'value', 'compute': '0.55 + 0.40 - 0.25'})
        report = C.check_test({'title': 'x', 'problems': [{'parts': [first, second, third]}]})
        self.assertTrue(report.ok, report.text())
        self.assertEqual([p.level for p in report.parts], [C.FROM_PROBLEM, C.FROM_PROBLEM, C.FROM_SETUP])
        self.assertNotIn('not in the problem', report.text())
        self.assertNotIn('not printed', report.text())

    def test_watch_may_show_a_wrong_answer(self):
        for name, text in [('linear', '$x = 32.5$ comes from a sign that got lost: $2x - 3 = 5x + 9$.'), ('flip', '$x < -2$ forgets to flip.'),
                           ('expand', '$(2x - 5)^{2} = 4x^{2} + 25$ has no middle term.')]:
            with self.subTest(name):
                report, _ = run(dict(GOOD[name], watch=text))
                self.assertTrue(report.ok, report.text())

    def test_reused_problem_is_caught(self):
        old = '$-2x^{2} - 6x + 56$'
        self.assertFalse(C.check_test(EXAMPLE, [old]).ok)

    def test_miss_that_is_never_practiced(self):
        report, _ = run(GOOD['flip'], misses=[{'id': 'sign', 'what': 'Not flipping the sign'}])
        self.assertFalse(report.ok)

    def test_contrast_parts_do_not_count_as_practice(self):
        misses = [{'id': 'sign', 'what': 'Not flipping the sign', 'source': 'Quiz 1', 'wrote': '$x < 2$', 'right': '$x > 2$'}]
        report, _ = run(dict(GOOD['flip'], contrast='sign'), misses=misses)
        self.assertFalse(report.ok)
        both = {'title': 'x', 'misses': misses, 'problems': [{'parts': [dict(GOOD['flip'], aims='sign'), dict(GOOD['linear'], contrast='sign')]}]}
        report = C.check_test(both)
        self.assertTrue(report.ok, report.text())
        self.assertIn('Not flipping the sign: 1a. 1b is there to compare', report.text())
        with self.assertRaises(C.BadTest):
            run(dict(GOOD['flip'], contrast='sign', aims='sign'), misses=misses)

    def test_the_right_answer_to_the_missed_problem_is_checked(self):
        miss = {'id': 'sign', 'what': 'Not flipping the sign', 'source': 'Quiz 1, problem 2', 'original': 'Solve $-3x < 12$.', 'wrote': '$x < -4$', 'right': '$x > -4$',
                'check': {'type': 'inequality', 'inequality': '-3x < 12'}}
        aimed = dict(GOOD['flip'], aims='sign')
        self.assertTrue(run(aimed, misses=[miss])[0].ok)
        self.assertFalse(run(aimed, misses=[dict(miss, right='$x < -4$')])[0].ok)
        self.assertFalse(run(aimed, misses=[{k: v for k, v in miss.items() if k not in ('right', 'check')}])[0].ok)
        explained = dict(miss, original='You guess on 10 questions with 4 choices each. Find the probability of exactly 2 right.', wrote='$0.0063$',
                         right='$45(0.25)^{2}(0.75)^{8} ≈ 0.2816$, because there are $C(10, 2) = 45$ orders', check={'type': 'probability', 'n': 10, 'p': 0.25, 'find': 'P(X = 2)', 'round': 4})
        self.assertTrue(run(aimed, misses=[explained])[0].ok, run(aimed, misses=[explained])[0].text())
        for wrong in ('$45(0.25)^{2}(0.75)^{8} ≈ 0.2516$', '$(0.25)^{2}(0.75)^{8} ≈ 0.0063$', '$0.2816$, because there are $C(10, 2) = 40$ orders'):
            self.assertFalse(run(aimed, misses=[dict(explained, right=wrong)])[0].ok, wrong)
        self.assertIn('was not checked', run(aimed, misses=[{k: v for k, v in miss.items() if k != 'check'}])[0].text())

    def test_a_table_can_have_words_in_it(self):
        lines = {'type': 'table', 'header': False, 'rows': [['Line 1', '$2x - 6 = 5x + 9$'], ['Line 2', '$x = 5$']]}
        for check in ({'type': 'solve', 'equation': '2(x - 3) = 5x + 9'}, {'type': 'value', 'compute': '-15/3'}):
            report, _ = run(dict(GOOD['linear'], check=check, figure=lines, ask='Leo did this. Fix his work.'))
            self.assertTrue(report.ok, report.text())
        minutes = {'type': 'table', 'rows': [['Day', 'Mon', 'Tue', 'Wed'], ['Minutes', '35', '50', '20']]}
        report, one = run(dict(part('What is the mean?', '$35$', {'type': 'value', 'compute': '(35 + 50 + 20)/3'}), figure=minutes))
        self.assertNotIn('35', ' '.join(one.how).split('; ')[-1] if 'not in' in ' '.join(one.how) else '')

    def test_steps_wait_for_a_check_that_can_not_run(self):
        p = dict(GOOD['linear'], check={'type': 'solve', 'equation': '2(x - m) = 5x + 9'})
        self.assertEqual(len(run(p)[1].wrong), 1)
        self.assertIn('the steps are checked once', run(p)[0].text())

    def test_a_step_without_a_reason_is_noted(self):
        self.assertIn('no "why" in 1 step 1', run(GOOD['expand'])[0].text())

    def test_words_in_an_answer_are_never_called_checked(self):
        p = dict(GOOD['linear'], answer='Line 2 is the first line that is wrong. The right answer is $x = -5$.')
        self.assertIn('Read by hand', run(p)[0].text())
        self.assertNotIn('Read by hand', run(GOOD['linear'])[0].text())

    def test_the_same_answer_twice_in_a_row_is_noted(self):
        two = lambda *names: C.check_test({'title': 'x', 'problems': [{'parts': [GOOD[n] for n in names]}]}).text()
        self.assertIn('1a and 1b have the same answer', two('linear', 'linear'))
        self.assertNotIn('same answer', two('linear', 'log', 'linear'))

    def test_text_that_can_not_be_printed_is_found_before_building(self):
        for where, text in [('note', 'A root gives $2 +$.'), ('lead', 'Solve for $x + $.'), ('note', 'It is $∫_{0}^{2$ here.')]:
            with self.subTest(where), self.assertRaisesRegex(C.BadTest, f'problem 1: .*{where}'):
                C.check_test({'title': 'x', 'problems': [{where: text, 'parts': [GOOD['linear']]}]})
        self.assertTrue(C.check_test({'title': 'x', 'problems': [{'note': 'A square root gives a $±$, and x̄ is a mean. With $∫_{0}^{2}$ there is no C.', 'parts': [GOOD['linear']]}]}).ok)

    def test_a_sketch_needs_a_drawing_in_the_key(self):
        p = part('Sketch $y = 2x$.', 'A line', {'type': 'none', 'why': 'asks for a sketch'})
        self.assertFalse(run(p)[0].ok)
        p['steps'].append({'figure': {'type': 'plane', 'x': [-3, 3], 'y': [-3, 3], 'curves': ['y = 2x']}})
        self.assertTrue(run(p)[0].ok)

    def test_instructions_and_empty_grids_need_a_drawing_too(self):
        done = {'figure': {'type': 'plane', 'x': [-3, 3], 'y': [-3, 3], 'curves': ['y = 2x']}}
        grid, table = {'type': 'plane', 'x': [-3, 3], 'y': [-3, 3]}, {'type': 'table', 'rows': [['', 'A'], ['$1$', '']]}
        full = {'figure': {'type': 'table', 'rows': [['', 'A'], ['$1$', '$2$']]}}
        for problem, own, key in (({'lead': 'Convert, and include a labeled sketch.'}, {}, done), ({'figure': grid}, {}, done), ({}, {'figure': grid}, done), ({}, {'figure': table}, full)):
            for steps, ok in (([], False), ([{'figure': grid}], False), ([key], True)):
                p = dict(copy.deepcopy(GOOD['linear']), **own)
                p['steps'] += steps
                with self.subTest(problem=problem, own=own, steps=steps):
                    self.assertEqual(C.check_test({'title': 'x', 'problems': [dict(problem, parts=[p])]}).ok, ok)
        for ask in ('You draw 2 cards from a deck.', 'Two red marbles are drawn.', 'You draw a red marble.', 'The plot shows a line.', 'The dot plot shows 5 scores.'):
            self.assertFalse(C.DRAW.search(ask), ask)
        for ask in ('Draw the graph.', 'Plot and label each point.', 'Draw a normal curve.', 'Sketch it.'):
            self.assertTrue(C.DRAW.search(ask), ask)
        self.assertFalse(C.blank(full['figure']) or C.blank(done['figure']))
        both = dict(copy.deepcopy(GOOD['linear']), figure={'type': 'row', 'figures': [table, grid]})       # a table and a grid side by side need one of each
        self.assertTrue(C.blank(both['figure']))
        for steps, left in (([], ['drawing', 'table']), ([done], ['table']), ([full], ['drawing']), ([full, done], [])):
            self.assertEqual(C.unfinished('', both['figure'], [dict(both, steps=both['steps'] + steps)]), left)

    def test_no_check_is_never_called_checked(self):
        _, p = run(part('Sketch $y = x^{2}$.', 'A parabola', {'type': 'none', 'why': 'asks for a sketch'}))
        self.assertEqual(p.level, C.NOT_CHECKED)

    def test_own_setup_is_never_called_worked_out_from_the_problem(self):
        _, p = run(part('A shirt costs \\$40 and is 15% off. What is the sale price?', '$34$', {'type': 'value', 'compute': '40 - 0.15(40)'}))
        self.assertEqual(p.level, C.FROM_SETUP)


class Docs(unittest.TestCase):
    def blocks(self, name, kind='json'):
        return re.findall(rf'```{kind}\n(.*?)\n```', (SKILL / 'references' / name).read_text(encoding='utf-8'), re.S)

    def test_every_check_example_passes(self):
        blocks = [(b, 'degrees') for b in self.blocks('checks.md')] + [(b, 'radians') for b in self.blocks('calculus-and-stats.md')]
        self.assertGreater(len(blocks), 25)
        for text, angles in blocks:
            with self.subTest(text[:70]):
                report, p = run(json.loads(text), angles=angles)
                self.assertTrue(report.ok, report.text())

    def test_full_example_passes(self):
        report = C.check_test(json.loads(self.blocks('test-format.md')[0]))
        self.assertTrue(report.ok, report.text())

    def test_every_check_and_form_is_explained(self):
        text = ''.join((SKILL / 'references' / n).read_text(encoding='utf-8') for n in ('checks.md', 'calculus-and-stats.md'))
        for name in C.CHECKS:
            self.assertIn(f'## {name}\n', text)
        for name in C.FORMS:
            self.assertIn(f'`{name}`', text)

    @unittest.skipUnless(reportlab, 'needs reportlab')
    def test_every_figure_example_draws(self):
        import build
        import figures
        lines = self.blocks('test-format.md', 'figures')[0].splitlines()
        with tempfile.TemporaryDirectory() as folder:
            build.write(Path(folder) / 'figures.pdf', 'Figures', [figures.make(json.loads(x), True) for x in lines], False)

    def test_skill_file(self):
        text = (SKILL / 'SKILL.md').read_text(encoding='utf-8')
        self.assertLess(len(text.splitlines()), 500)
        self.assertRegex(text, r'\A---\nname: retake\ndescription: .{50,1024}\n')
        for path in re.findall(r'`(references/[\w.-]+)`', text):
            self.assertTrue((SKILL / path).exists(), path)


class Reader(unittest.TestCase):
    def test_values(self):
        for text, want in [('2^{3} + √16', 12), ('-3^{2}', -9), ('sin 30°', .5), ('6/7 · 7/2', 3), ('1/2 ÷ 3/4', 2 / 3), ('log 100/log 10', 2),
                           ('27^{-2/3}', 1 / 9), ('|3 - 8|', 5), ('sin^{2} 30°', .25), ('tan^{-1}(1)', 45), ('2√9', 6)]:
            with self.subTest(text):
                self.assertAlmostEqual(value(text), want)

    def test_unclear_math_is_refused(self):
        for text in ['sin xy', '12 ÷ 3x', '1/sin 2x', '2 +', '(3', 'x = 3 or x = 5']:
            with self.subTest(text), self.assertRaises(MathError):
                value(text, C.World({'x': 1.0, 'y': 2.0}))

    def test_code_is_never_run(self):
        for text in ['__import__("os")', 'open("x")', 'x; y', 'lambda: 1', "exit()"]:
            with self.subTest(text), self.assertRaises(MathError):
                parse(text)


class Commands(unittest.TestCase):
    def call(self, script, test, *more):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'test.json'
            path.write_text(test if isinstance(test, str) else json.dumps(test), encoding='utf-8')
            done = subprocess.run([sys.executable, str(SKILL / 'scripts' / script), str(path), *more], capture_output=True, text=True, encoding='utf-8')
            return done, sorted(p.name for p in Path(folder).glob('*.pdf'))

    def wrong(self):
        test = {'title': 'Wrong', 'problems': [{'parts': [copy.deepcopy(GOOD['linear'])]}]}
        test['problems'][0]['parts'][0]['answer'] = '$x = 5$'
        return test

    def test_exit_codes(self):
        self.assertEqual(self.call('check.py', EXAMPLE)[0].returncode, 0)
        self.assertEqual(self.call('check.py', self.wrong())[0].returncode, 1)
        self.assertEqual(self.call('check.py', '{"title": ')[0].returncode, 2)

    @unittest.skipUnless(reportlab, 'needs reportlab')
    def test_pdfs(self):
        done, made = self.call('build.py', EXAMPLE)
        self.assertEqual((done.returncode, made), (0, ['Quiz 3 Practice - Answer Key.pdf', 'Quiz 3 Practice.pdf']), done.stdout + done.stderr)

    @unittest.skipUnless(reportlab, 'needs reportlab')
    def test_it_says_which_page_each_part_is_on(self):
        self.assertIn('2 has 4a, 4b and 4c', self.call('build.py', EXAMPLE)[0].stdout)
        parts = [dict(copy.deepcopy(GOOD['linear']), room=290), dict(copy.deepcopy(GOOD['log']), room=270), copy.deepcopy(GOOD['flip'])]
        said = self.call('build.py', {'title': 'x', 'problems': [{'note': ['Do the same to both sides.', '"Both" means both.'], 'parts': parts}]})[0].stdout
        self.assertIn('Page 2 is mostly empty', said)
        self.assertIn('Problem 1 is on pages 1 and 2', said)

    @unittest.skipUnless(reportlab, 'needs reportlab')
    def test_long_keys_and_labels_of_points(self):
        long = copy.deepcopy(GOOD['linear'])
        long['steps'] = [long['steps'][0] for _ in range(40)] + long['steps']
        made = self.call('build.py', {'title': 'x', 'problems': [{'parts': [copy.deepcopy(GOOD['log']), long]}]})
        self.assertEqual((made[0].returncode, len(made[1])), (0, 2), made[0].stdout + made[0].stderr)
        for side, good in (('left', True), ('below', True), ('west', False)):
            plane = {'type': 'plane', 'x': [-3, 3], 'y': [-3, 3], 'curves': ['y = 2x'], 'points': [{'at': [1, 2], 'label': '-2', 'side': side}]}
            done, _ = self.call('build.py', {'title': 'x', 'problems': [{'parts': [dict(copy.deepcopy(GOOD['linear']), figure=plane)]}]})
            self.assertEqual(done.returncode == 0, good, done.stdout + done.stderr)

    def test_points(self):
        test = {'title': 'x', 'problems': [{'parts': [dict(copy.deepcopy(GOOD['linear']), points=3), copy.deepcopy(GOOD['log'])]}]}
        C.validate(test)
        self.assertEqual((C.total(test), [C.worth(p) for p in test['problems'][0]['parts']]), (5, ['3 pts', '2 pts']))
        for bad in (0, -1, 2.5, '3', True, None):
            test['problems'][0]['parts'][0]['points'] = bad
            with self.subTest(bad), self.assertRaises(C.BadTest):
                C.validate(test)

    @unittest.skipUnless(reportlab, 'needs reportlab')
    def test_points_stay_on_one_line(self):
        import build
        text = build.T('Find the maximum. (4\xa0pts)', 'body')
        text.wrap(text.natural_width() - 5, 0)
        self.assertEqual([''.join(r for t in line for r, _ in t['runs']) for line, _, _ in text.lines], ['Find the maximum.', '(4 pts)'])

    def test_the_skill_works_in_any_agent(self):
        """The open format (agentskills.io) allows six fields, and the steps can't need one agent's own tools."""
        head, body = (SKILL / 'SKILL.md').read_text(encoding='utf-8').split('---\n', 2)[1:]
        fields = dict(line.split(': ', 1) for line in head.splitlines())
        self.assertLessEqual(set(fields), {'name', 'description', 'license', 'compatibility', 'metadata', 'allowed-tools'})
        self.assertEqual(fields['name'], SKILL.name)
        self.assertLessEqual(len(fields['description']), 1024)
        self.assertLessEqual(len(fields['compatibility']), 500)
        for path in (SKILL / 'references').glob('*.md'):
            body += path.read_text(encoding='utf-8')
        self.assertIsNone(re.search(r'claude|AskUserQuestion|\b(Read|Write|Edit|Bash) tool', body, re.I))
        for name in re.findall(r'`((?:references|scripts)/[\w.-]+)`', body) + re.findall(r'SKILL_DIR/([\w./-]+)', body):
            self.assertTrue((SKILL / name).exists(), name)

    def test_a_function_under_a_fraction_stays_whole(self):
        for text, same in (('f(x)/g(x)', '(f(x))/(g(x))'), ("1/g'(3) + 2", "1/(g'(3)) + 2"), ('5/h(t)', '5/(h(t))'), ('f(2)/g(2x) - 1', '(f(2))/(g(2x)) - 1'),
                           ('1/h(x + 1)', '(1/h)(x + 1)'), ('2/x(3)', '(2/x)(3)')):
            bare = lambda e: Expr(e.tag, *(bare(unwrap(x)) if isinstance(x, Expr) else x for x in e.args))
            self.assertEqual(repr(bare(unwrap(parse(text)))), repr(bare(unwrap(parse(same)))), text)

    def test_it_says_why_reportlab_does_not_work(self):
        """reportlab 5 installs on Python 3.9 and then refuses to run, which is not the same as missing."""
        for code, said in ((None, 'reportlab is missing'), ("raise ImportError('reportlab requires 3.10+')", 'this Python cannot use it: reportlab requires 3.10+')):
            with self.subTest(said), tempfile.TemporaryDirectory() as folder:
                if code:
                    Path(folder, 'reportlab').mkdir()
                    Path(folder, 'reportlab', '__init__.py').write_text(code)
                done = subprocess.run([sys.executable, '-S', str(ROOT / 'skills/retake/scripts/build.py'), 'x.json'], capture_output=True, text=True, env={'PYTHONPATH': folder})
                self.assertEqual(done.returncode, 1)
                self.assertIn(said, done.stdout)
                self.assertIn("'reportlab<5'", done.stderr)

    @unittest.skipUnless(reportlab, 'needs reportlab')
    def test_the_key_stays_short(self):
        said = self.call('build.py', EXAMPLE)[0].stdout
        self.assertIn('Answer Key.pdf (4 pages)', said)
        self.assertNotIn('is enough for this test', said)
        long = copy.deepcopy(GOOD['linear'])
        long['steps'] = long['steps'] * 150
        self.assertIn('is enough for this test', self.call('build.py', {'title': 'x', 'problems': [{'parts': [long]}]})[0].stdout)

    @unittest.skipUnless(reportlab, 'needs reportlab')
    def test_columns_lose_nothing(self):
        """Every piece of the key is drawn once and in order, and nothing goes past the bottom of its page."""
        import build
        from reportlab.platypus import Spacer
        for cols in (1, 2):
            for heights in ([30] * 90, [200, 20, 340, 60, 15] * 9, [670, 30, 670], [400, 400, 400, 400], [40]):
                pieces, left, drawn = [([Spacer(1, h)], k % 4 == 0) for k, h in enumerate(heights)], None, []
                left = build.Columns([Spacer(1, 50)], pieces, cols)
                for page in range(60):
                    if left.wrap(492, 692 if page else 300)[1] <= (692 if page else 300):
                        drawn += left.pieces
                        break
                    out = left.split(492, 692 if page else 300)
                    if out:
                        self.assertLessEqual(out[0].wrap(492, 692)[1], 692 if page else 300)
                        drawn += out[0].pieces
                        left = out[1]
                    else:
                        self.assertEqual(page, 0, 'stuck on a whole page')
                self.assertEqual([id(x) for x in drawn], [id(x) for x in pieces])

    @unittest.skipUnless(reportlab, 'needs reportlab')
    def test_a_first_part_may_use_both_columns(self):
        """A section starts on the page when its first part fits there in two columns, so no big gap is left."""
        import build
        from reportlab.platypus import Spacer
        pieces = [([Spacer(1, h)], new) for h, new in ((220, True), (180, False), (300, True))]
        out = build.Columns([Spacer(1, 50)], pieces, 2).split(492, 340)
        self.assertEqual(out[0].stops, [1, 2])
        self.assertEqual(build.Columns([Spacer(1, 50)], pieces, 2).split(492, 200), [])

    @unittest.skipUnless(reportlab, 'needs reportlab')
    def test_no_pdfs_from_a_wrong_key(self):
        done, made = self.call('build.py', self.wrong())
        self.assertEqual((done.returncode, made), (1, []))
        done, made = self.call('build.py', self.wrong(), '--draft')
        self.assertEqual((done.returncode, len(made)), (1, 2))


if __name__ == '__main__':
    unittest.main()
