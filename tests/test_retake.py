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
from mathread import MathError, parse, value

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
]

# mistakes put into the example: (part, 'answer', 'work' or 'why', old text, new text)
PLANTED = [
    ('1a', 'answer', '(x + 7)(x - 4)', '(x - 7)(x + 4)'), ('1a', 'answer', '-2(x', '2(x'), ('1a', 'work', '+ 3x - 28', '- 3x + 28'),
    ('1b', 'answer', '(x - 2)(x + 2)', '(x^{2} - 4)'), ('1b', 'why', '= -4', '= 4'), ('1c', 'answer', '-(x', '(x'),
    ('2a', 'answer', '($x = -2$ is extraneous)', 'and $x = -2$'), ('2a', 'work', '(x - 5)(x + 2)', '(x + 5)(x - 2)'), ('2a', 'work', '√25 = 5', '√25 = -5'),
    ('2b', 'answer', '$x = 9$ ($x = 2$', '$x = 2$ ($x = 9$'), ('2b', 'work', '- 10x + 25', '+ 25'), ('2c', 'work', '- 24x', '- 12x'),
    ('2c', 'answer', '$x = 9$', '$x = 8$'), ('2d', 'work', '3^{2}', '2^{3}'), ('2d', 'answer', ' ($x = -1$ is extraneous)', ' and $x = -1$'),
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
        misses = [{'id': 'sign', 'what': 'Not flipping the sign', 'source': 'Quiz 1', 'wrote': '$x < 2$'}]
        report, _ = run(dict(GOOD['flip'], contrast='sign'), misses=misses)
        self.assertFalse(report.ok)
        both = {'title': 'x', 'misses': misses, 'problems': [{'parts': [dict(GOOD['flip'], aims='sign'), dict(GOOD['linear'], contrast='sign')]}]}
        report = C.check_test(both)
        self.assertTrue(report.ok, report.text())
        self.assertIn('Not flipping the sign: 1a (and 1b, where the trap is not there)', report.text())
        with self.assertRaises(C.BadTest):
            run(dict(GOOD['flip'], contrast='sign', aims='sign'), misses=misses)

    def test_a_sketch_needs_a_drawing_in_the_key(self):
        p = part('Sketch $y = 2x$.', 'A line', {'type': 'none', 'why': 'asks for a sketch'})
        self.assertFalse(run(p)[0].ok)
        p['steps'].append({'figure': {'type': 'plane', 'x': [-3, 3], 'y': [-3, 3], 'curves': ['y = 2x']}})
        self.assertTrue(run(p)[0].ok)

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
    def test_no_pdfs_from_a_wrong_key(self):
        done, made = self.call('build.py', self.wrong())
        self.assertEqual((done.returncode, made), (1, []))
        done, made = self.call('build.py', self.wrong(), '--draft')
        self.assertEqual((done.returncode, len(made)), (1, 2))


if __name__ == '__main__':
    unittest.main()
