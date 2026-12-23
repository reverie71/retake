#!/usr/bin/env python3
"""Checks a practice test and its answer key.

    python3 check.py test.json [--avoid older-test.json ...] [--json report.json]

It works out each answer from the problem itself and compares it with the key, then checks every equation in the worked
steps. Anything it could not check is listed. It exits with 1 if something is wrong. Standard library only.
How to write test.json: references/test-format.md and references/checks.md.
"""
import argparse
import itertools
import json
import math
import random
import re
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import equations
import mathread as M
from calculus import Calculus, as_list, function_name, uses_calculus
from mathread import MathError, Unknown, Vec, World, chain, close, letters, nice, parse, show, statements
from stats import Stats

FROM_PROBLEM, FROM_SETUP, WORKS, NOT_CHECKED = 'solved', 'setup', 'works', 'none'
LEVELS = {
    FROM_PROBLEM: 'worked out from the problem',
    FROM_SETUP: 'math checked, but a person should read the setup',
    WORKS: 'the answer works, but others were not ruled out',
    NOT_CHECKED: 'not checked by the script',
}
CHECKS = {                                                          # every kind of check, and what can be written in it
    'solve': 'equation for given rejected interval include_end no_solution round',
    'inequality': 'inequality for given',
    'equal': 'expression given assume form',
    'value': 'expression compute given round form does_not_exist',
    'find': 'given find round',
    'fits': 'equations given for',
    'point': 'given choices forms round',
    'sequence': 'given find which where round',
    'match': 'equations',
    'derivative': 'of for given order at tangent normal round form',
    'integral': 'integral given round form does_not_exist',
    'rates': 'equations given constant find round',
    'stats': 'data x y find round',
    'probability': 'mean sd n p given independent find where for round',
    'none': 'why',
}
FORMS = {'factored', 'expanded', 'no_variable_in_denominator', 'no_radical_in_denominator', 'no_negative_exponents',
         'simple_radicals', 'single_log', 'lowest_terms'}
ASKED = [(r'(?:^|[.:;,]|\bthen|\band)\s*(?:completely )?factor\b(?! out)|in factored form', 'factored'), (r'\bexpand\b|\bmultiply out\b|in expanded form', 'expanded'),
         (r'(?:one|a single) log', 'single_log'), (r'\blowest terms\b', 'lowest_terms'), (r'(?:positive|no negative) exponents', 'no_negative_exponents'),
         (r'no (?:square )?(?:root|radical)s? in the (?:denominator|bottom)|\brationali[sz]e\b(?! the (?:numerator|top))', 'no_radical_in_denominator')]      # words in a problem -> the form its answer needs
LINES = {'note', 'work', 'avoid', 'aims', 'contrast'}               # text, or a list of texts
OTHER = {'misses': list, 'problems': list, 'parts': list, 'steps': list, 'columns': int, 'room': (int, float), 'points': object, 'figure': dict,
         'check': (dict, list), 'let': (dict, list), 'only': object}                  # everything else is text
SHAPES = {list: 'a list with [ ]', int: 'a whole number', (int, float): 'a number', dict: 'an object with { }', (dict, list): 'an object with { }'}
DRAWN = {                                                           # every kind of figure, and what can be written in it
    'plane': 'x y cell size grid axes numbers names complex curves points arrows title',
    'polar': 'size rings unit labels curves points title',
    'normal': 'mean sd shade area size title',
    'venn': 'names only both neither shade size',
    'table': 'rows header',
    'row': 'figures per_line gap',
}
KEYS = {
    'test': {'title', 'angles', 'misses', 'avoid', 'problems', 'subtitle'},
    'miss': {'id', 'what', 'source', 'original', 'wrote', 'right', 'check'},
    'problem': {'title', 'lead', 'note', 'columns', 'figure', 'parts'},
    'part': {'ask', 'room', 'figure', 'points', 'aims', 'contrast', 'answer', 'steps', 'watch', 'check', 'let'},
    'step': {'work', 'why', 'heading', 'note', 'figure', 'text', 'only'},
}


THINGS = 'cards?|marbles?|balls?|names?|tickets?|chips?|tiles?|socks?|coins?|numbers?|samples?'
DRAW = re.compile(rf'\b(sketch|draw(?!( [\w-]+){{0,3}} ({THINGS})\b)|(?<!the )(?<!this )(?<!dot )(?<!box )(?<!scatter )plot)\b', re.I)     # not "draw 2 cards" or "the plot shows"
FRAME = {'type', 'title', 'x', 'y', 'cell', 'size', 'grid', 'axes', 'numbers', 'names', 'complex', 'rings', 'unit', 'labels'}


def each(f):
    """The figures in a figure: a row has several."""
    return [] if not f else [x for y in f['figures'] for x in each(y)] if f['type'] == 'row' else [f]


def empty(f):
    """Is this one figure an empty grid, or a table with cells to fill in?"""
    if f['type'] == 'table':
        return any(not str(x).strip() for i, row in enumerate(f['rows']) for j, x in enumerate(row) if i or j)
    return f['type'] in ('plane', 'polar') and not set(f) - FRAME


def kind(f):
    return 'table' if f['type'] == 'table' else 'drawing'


def blank(f):
    """Is there nothing here but empty grids and tables to fill in?"""
    return bool(f) and all(empty(x) for x in each(f))


def unfinished(words, figure, parts):
    """What a problem asks the student to draw or fill in, and no step of these parts shows finished."""
    done = {kind(x) for part in parts for s in part['steps'] for x in each(s.get('figure')) if not empty(x)}
    out = {kind(x) for x in each(figure) if empty(x)} - done
    return sorted(out or ({'drawing'} if DRAW.search(words or '') and not done else ()))


class BadTest(Exception):
    """The test file itself is not written the right way."""


# ---------------------------------------------------------------- text helpers
def spans(text):
    """The math in a piece of text: everything between $ and $. A price is written \\$5."""
    return re.findall(r'\$([^$]*)\$', (text or '').replace('\\$', '¤'))


def plain(text):
    return ' '.join(M.tokenize(text))


PLACE = re.compile(r'\b(at|when|where|if|from|to|until|till|between|before|after|near|with|for|put(ting)?( in)?)(\s+\w+)?\s*$', re.I)
SIGN = re.compile(r'\s*(?:[-+·÷/=<>≤≥≠≈±∓⇒→]|∫(?:_\{[^{}]*\}\^\{[^{}]*\})?)\s*')                       # "a square root gives a $±$"


def sentence_math(text):
    """The math in a sentence, as (math, is it only a place, its group). "at $x = 4$" is a place. "$x = 0$ or $x = 2$" is one group."""
    pieces = re.split(r'\$([^$]*)\$', (text or '').replace('\\$', '¤'))
    words, out, group = pieces[::2], [], 0                          # a list with commas is a group only when it has an "or" in it
    for k, math_text in enumerate(pieces[1::2]):
        group += not (k and re.fullmatch(r'\s*,?\s*(or)?\s*', words[k]))
        out.append((math_text, bool(PLACE.search(words[k])), group))
    joined = {g for (_, _, g), after in zip(out, words[1:]) if re.fullmatch(r'\s*,?\s*or\s*', after)}
    return [(m, place, g if g in joined else -k) for k, (m, place, g) in enumerate(out) if not SIGN.fullmatch(m)]


def work_lines(step):
    """The math lines of a step: (math, True when it is a line of work rather than math inside a sentence)."""
    out = []
    for line in as_list(step.get('work')):
        if line.startswith('~') or '$' in line.replace('\\$', ''):
            found = spans(line)                                     # "$x = 3$ or $x = 5$" is work too, just on one line
            rest = re.sub(r'\$[^$]*\$|\bor\b|\band\b|[~,.\s]', '', line)
            out += [(s, not rest and all(re.search('[=<>≤≥≈]', x) for x in found)) for s in found]
        else:
            out.append((line, True))
    return out


def cells(cell):
    """The math in one cell of a table: all of it, or what stands between $ and $. "Line 1" has none."""
    out = []
    for s in spans(str(cell)) or [str(cell)]:
        try:
            out.append(plain(s))
        except MathError:
            pass
    return out


def label(p, k, count):
    """1 for a problem with one part, else 1a, 1b, ..."""
    return str(p) if count == 1 else f'{p}{"abcdefghijklmnopqrstuvwxyz"[k]}'


def figures_of(*holders):
    """Every figure in these problems or parts, with rows opened up."""
    todo = [h['figure'] for h in holders if h.get('figure')]
    out = []
    while todo:
        f = todo.pop(0)
        todo += f.get('figures', [])
        out.append(f)
    return out


# ---------------------------------------------------------------- the result
def points(part):
    return part.get('points', 2)


def worth(part):
    """1 pt, 3 pts"""
    return f'{points(part)} pt{"s" * (points(part) != 1)}'


def total(test):
    return sum(points(part) for p in test['problems'] for part in p['parts'])


class Part:
    """What the check found for one part."""

    def __init__(self, name):
        self.name, self.level, self.how = name, NOT_CHECKED, []
        self.wrong, self.true, self.unchecked = [], 0, []
        self.words = False                                          # does the answer say something in words, too?

    def fail(self, message):
        if message not in self.wrong:
            self.wrong.append(message)


class Report:
    def __init__(self, title):
        self.title, self.parts, self.wrong, self.notes, self.misses = title, [], [], [], []

    @property
    def ok(self):
        return not self.wrong and not any(p.wrong for p in self.parts)

    def count(self, *levels):
        return sum(p.level in levels for p in self.parts)

    def as_dict(self):
        return {'title': self.title, 'ok': self.ok, 'wrong': self.wrong, 'notes': self.notes,
                'misses': self.misses,
                'parts': [{'part': p.name, 'level': p.level, 'how': p.how, 'wrong': p.wrong, 'equations_true': p.true,
                           'equations_not_checked': p.unchecked} for p in self.parts]}

    def text(self):
        out = [f'Checking "{self.title}"', '']
        width = max([len(p.name) for p in self.parts] + [4])
        for p in self.parts:
            mark = 'WRONG' if p.wrong else 'ok' if p.level != NOT_CHECKED else '--'
            out.append(f'  {p.name:<{width}}  {mark:<5}  {LEVELS[p.level]}' + (f' ({"; ".join(p.how)})' if p.how else ''))
            out += [f'  {"":<{width}}         -> {w}' for w in p.wrong]
        if self.misses:
            out += ['', 'What was missed, and where it is practiced:']
            out += [f'  {m["what"]}: {practiced(m) or "nowhere"}' for m in self.misses]
        out += ['', f'Answers: {self.count(FROM_PROBLEM)} worked out from the problem, {self.count(FROM_SETUP)} checked from a '
                    f'setup, {self.count(WORKS)} tried in the problem, {self.count(NOT_CHECKED)} not checked']
        if any(p.words for p in self.parts):
            out.append(f'Read by hand: the words in the answer of {named([p.name for p in self.parts if p.words])}. Only the math in them was checked')
        skipped = [(p.name, *u) for p in self.parts for u in p.unchecked]
        out.append(f'Equations in the key: {sum(p.true for p in self.parts)} true, {len(skipped)} not checked')
        out += [f'  {name} {where}: {math}   ({why})' for name, where, math, why in skipped]
        out += [f'Note: {n}' for n in self.notes]
        wrong = len(self.wrong) + sum(len(p.wrong) for p in self.parts)
        out += [f'WRONG: {w}' for w in self.wrong]
        out += ['', 'RESULT: everything that was checked is right' if self.ok else f'RESULT: {wrong} thing{"s" * (wrong != 1)} to fix']
        return '\n'.join(out)


def practiced(miss):
    """1a and 2b. In 2c this mistake changes nothing: it is there to compare."""
    if not miss['parts']:
        return ''
    out = named(miss['parts'])
    if miss['contrast']:
        many = miss['contrast'][1:]
        out += f'. {named(miss["contrast"])} {"are" if many else "is"} there to compare: this mistake does no harm there. Can you say why?'
    return out


def named(parts):
    """1a, 2b and 3"""
    return ', '.join(parts[:-1]) + (' and ' if parts[1:] else '') + parts[-1]


# ---------------------------------------------------------------- is the file written the right way?
def validate(test):
    def known(thing, kind, where):
        if not isinstance(thing, dict):
            raise BadTest(f'{where} should be an object with {{ }}')
        extra = sorted(set(thing) - KEYS[kind])
        if extra:
            raise BadTest(f'{where}: "{extra[0]}" is not something a {kind} can have (allowed: {", ".join(sorted(KEYS[kind]))})')
        for key, v in thing.items():
            want = OTHER.get(key, str)
            many = key in LINES and kind + key != 'stepnote' and isinstance(v, list) and all(isinstance(x, str) for x in v)
            if not (many or isinstance(v, want) and not isinstance(v, bool)) and want is not object and not (v is None and want is str):
                raise BadTest(f'{where}: "{key}" should be {SHAPES.get(want, "text in quotes")}, not {json.dumps(v, ensure_ascii=False)[:60]}')
        if thing.get('figure'):
            known_figure(thing['figure'], where)

    known(test, 'test', 'the test')
    if not test.get('title') or not test.get('problems'):
        raise BadTest('the test needs a "title" and "problems"')
    if test.get('angles', 'degrees') not in ('degrees', 'radians'):
        raise BadTest('"angles" is either "degrees" or "radians"')
    ids = set()
    for m in test.get('misses', []):
        known(m, 'miss', 'a miss')
        if not m.get('id') or not m.get('what'):
            raise BadTest('every miss needs an "id" and a "what"')
        ids.add(m['id'])
    for n, p in enumerate(test['problems'], 1):
        known(p, 'problem', f'problem {n}')
        if not p.get('parts'):
            raise BadTest(f'problem {n} has no parts')
        if len(p['parts']) > 26:
            raise BadTest(f'problem {n} has more than 26 parts: split it up')
        if not 1 <= p.get('columns', 1) <= 6:
            raise BadTest(f'problem {n}: "columns" goes from 1 to 6')
        for k, part in enumerate(p['parts']):
            name = label(n, k, len(p['parts']))
            known(part, 'part', name)
            for need in ('ask', 'answer', 'steps', 'check'):
                if not part.get(need):
                    raise BadTest(f'{name} has no "{need}"' + (': use {"type": "none", "why": "..."} if it can\'t be checked'
                                                               if need == 'check' else ''))
            if type(points(part)) is not int or not 1 <= points(part) <= 100:
                raise BadTest(f'{name}: "points" is a whole number, 1 or more')
            if not 0 <= part.get('room', 60) <= 600:
                raise BadTest(f'{name}: "room" goes from 0 to 600, and a page holds about 680')
            for i, s in enumerate(part['steps'], 1):
                known(s, 'step', f'{name}, step {i}')
                for key, needs in (('why', 'work'), ('text', 'figure')):
                    if s.get(key) and not s.get(needs):
                        raise BadTest(f'{name}, step {i}: a "{key}" is only printed under a "{needs}". Use "note" for a sentence by itself')
                if 'work' in s and not all(line.strip('~ ') for line in as_list(s['work']) or ['']):
                    raise BadTest(f'{name}, step {i} has an empty line of "work"')
            known_check(part['check'], name)
            for key in ('aims', 'contrast'):
                for a in as_list(part.get(key)):
                    if a not in ids:
                        raise BadTest(f'{name} has "{a}" in "{key}", which is not the id of a miss')
            if set(as_list(part.get('aims'))) & set(as_list(part.get('contrast'))):
                raise BadTest(f'{name}: the same miss is in "aims" and in "contrast". It is "aims" when the mistake gives a wrong answer here')
            for where in ('ask', 'answer', 'watch'):
                readable(part.get(where), name, where)
        for where in ('lead', 'note'):
            for text in as_list(p.get(where)):
                readable(text, f'problem {n}', where)
    for m in test.get('misses', []):
        for where in ('what', 'original', 'wrote', 'right'):
            readable(m.get(where), f'the miss "{m["id"]}"', where)
        if m.get('check') and not m.get('right'):
            raise BadTest(f'the miss "{m["id"]}" has a check, but no "right" for it to look at')
        known_check(m.get('check'), f'the miss "{m["id"]}"')


def known_figure(f, where):
    kind = f.get('type') if isinstance(f, dict) else None
    if not isinstance(kind, str) or kind not in DRAWN:
        raise BadTest(f'{where}: a figure needs a "type" that is one of {", ".join(DRAWN)}')
    extra = sorted(set(f) - {'type'} - set(DRAWN[kind].split()))
    if extra:
        raise BadTest(f'{where}: "{extra[0]}" is not something a {kind} figure can have (allowed: {", ".join(DRAWN[kind].split())})')
    if kind == 'row':
        if not isinstance(f.get('figures'), list) or not f['figures']:
            raise BadTest(f'{where}: a row figure needs "figures", a list of figures')
        for x in f['figures']:
            known_figure(x, where)
    if kind == 'table' and not (isinstance(f.get('rows'), list) and f['rows'] and all(isinstance(r, list) and len(r) == len(f['rows'][0]) > 0 for r in f['rows'])):
        raise BadTest(f'{where}: a table needs "rows", a list of rows that are all equally long')
    for key in ('curves', 'points', 'arrows'):
        need = {'curves': 'of', 'points': 'at', 'arrows': 'vec'}[key]
        for x in f.get(key, []) if isinstance(f.get(key, []), list) else [None]:
            if not (isinstance(x, dict) and x.get(need) or key == 'curves' and isinstance(x, str)):
                raise BadTest(f'{where}: "{key}" is a list, and each one needs "{need}"')


def known_check(check, name):
    for c in as_list(check):
        if not isinstance(c, dict) or str(c.get('type')) not in CHECKS:
            raise BadTest(f'{name}: the check type should be one of {", ".join(sorted(CHECKS))}')
        allowed = CHECKS[c['type']].split() + ['type', 'answer']
        extra = sorted(set(c) - set(allowed))
        if extra:
            raise BadTest(f'{name}: "{extra[0]}" is not something a {c["type"]} check can have (allowed: {", ".join(allowed)})')
        bad = {str(x) for x in as_list(c.get('form'))} - FORMS
        if bad:
            raise BadTest(f'{name}: "{sorted(bad)[0]}" is not a form (allowed: {", ".join(sorted(FORMS))})')


def readable(text, name, where):
    """Can the math in this text be read? It has to be, to print it."""
    if (text or '').replace('\\$', '').count('$') % 2:
        raise BadTest(f'{name}: a $ is not closed in the {where} (a price is written \\\\$5 in the file)')
    for s, _, _ in sentence_math(text):
        try:
            parse(s.strip().lstrip('=≈<>≤≥'))
        except MathError as err:
            raise BadTest(f'{name}: can\'t read "${s}$" in the {where}: {err}')


# ---------------------------------------------------------------- one part
class PartCheck(Calculus, Stats):
    def __init__(self, name, part, problem, degrees):
        self.name, self.part, self.problem, self.degrees = name, part, problem, degrees
        self.explains = False                                       # may the answer have more math after it, that says why?
        self.out = Part(name)
        self.random = random.Random('retake ' + name)
        self.given_text = [s.strip().lstrip('=≈') for s in spans(part['ask']) + spans(problem.get('lead'))]
        self.figures = figures_of(part, problem)
        self.answers = ['ξ ' + s if s.strip()[:1] in ('=', '≈') else s for s in spans(part['answer'])]     # "p-value $≈ 0.05$"
        self.worlds = [self.world()]
        self.levels = []
        self.outside = None                                         # with an interval: finds a solution outside it that makes a line true
        self.guessed = {}                                           # letters given a value by a line in the key
        self.later = []                                             # lines to try again once more letters have values
        self.region = None                                          # for an inequality: where it is true
        self.has_value = None                                       # for "x ≠ 2" in a simplify problem: does the problem have a value there?
        self.options = []                                           # a point with two names: a line about r or θ can be about either
        self.terms = []                                             # "which term is 385?": the sequence at other n's
        self.late = False                                           # are the lines in self.later being tried again?
        self.bodies = {}                                            # the functions that were given: {'f': ('x', tree)}
        self.looked_at = set()                                      # which of the answers a check is about
        self.solved_for = None                                      # (letter, world, from, to, solutions, a test for others): what a line in the key may say
        self.unknowns = set()                                       # the letters of an answer with several solutions, like x = 1, y = 2 or x = 2, y = 1
        self.curve = None                                           # the y of a line or parabola that the answer gives
        self.thrown = []                                            # what the answer throws out, like "x = -2 is extraneous"
        self.reached = set()                                        # the worlds that some line of the steps is true in
        checks = [v for c in as_list(part['check']) for v in c.values()]
        self.calc = uses_calculus(self.given_text + self.answers + [t for s in part['steps'] for t, _ in work_lines(s)] +
                                  [t for v in checks for t in as_list(v) if isinstance(t, str)])
        self.set_up_calculus()

    def world(self, **values):
        return World(values, degrees=self.degrees)

    def use(self, worlds):
        """The worlds the worked steps are checked in. With several checks on one part, what they know is put together."""
        old = self.worlds
        many, one = (old, worlds) if len(old) > 1 or old[0].kind else (worlds, old)
        for w in many:
            for mine, extra in ((w.values, one[0].values), (w.sequences, one[0].sequences), (w.functions, one[0].functions)):
                for k, v in extra.items():
                    if len(one) == 1:
                        mine.setdefault(k, v)
        self.worlds = many

    # ---- running
    def run(self):
        try:
            for text in self.given_text + self.answers:
                parse(text)
        except MathError as err:
            self.out.fail(str(err))
            return self.out
        for c in as_list(self.part['check']):
            try:
                self.levels.append(getattr(self, 'check_' + c['type'])(c))
            except KeyError as err:
                self.out.fail(f'the {c["type"]} check needs {err}')
            except Unknown as err:
                self.out.fail(f'the {c["type"]} check has no value for {err}')
            except M.UNDEFINED as err:
                self.out.fail(f'the {c["type"]} check could not run: {err or "it divides by zero or leaves the real numbers"}')
            except (TypeError, AttributeError) as err:
                self.out.fail(f'the {c["type"]} check could not run, because a value in it has the wrong form ({err}). See its example in checks.md')
        self.out.words = len(re.findall(r"[A-Za-z']{2,}", re.sub(r'\$[^$]*\$', ' ', self.part['answer']))) > 5      # "Line 2 is the first wrong line"
        order = [NOT_CHECKED, FROM_SETUP, WORKS, FROM_PROBLEM]
        self.out.level = min(self.levels, key=order.index) if self.levels else NOT_CHECKED
        if any(x != NOT_CHECKED for x in self.levels) and NOT_CHECKED in self.levels:
            self.say('only part of the answer was checked')
        if len(self.levels) < len(as_list(self.part['check'])):
            self.say('the steps are checked once this check runs')
            return self.out
        self.add_let()
        self.check_steps()
        return self.out

    def say(self, how):
        if how not in self.out.how:
            self.out.how.append(how)

    def earlier(self):
        """The parts of this problem that come before this one: part b may use the numbers of part a."""
        return list(itertools.takewhile(lambda p: p is not self.part, self.problem.get('parts', [])))

    # ---- helpers for the checks
    def in_problem(self, text):
        """Is this math printed in the problem (or drawn in its figure)?"""
        want = f' {plain(text)} '
        if any(want in f' {plain(s)} ' for s in self.given_text):
            return True
        for f in self.figures:
            if f.get('type') == 'table' and any(want == f' {cell} ' for r in f.get('rows', []) for c in r for cell in cells(c)):
                return True
            if any(want == f' {plain(c if isinstance(c, str) else c["of"])} ' for c in f.get('curves', [])):
                return True
            xs, ops = chain(parse(text))
            if len(xs) == 2 and ops == ['='] and xs[0].tag == 'atom':
                drawn = [(a.get('label'), Vec(*a['vec'])) for a in f.get('arrows', [])]
                drawn += [(p.get('label'), complex(*p['at'])) for p in f.get('points', []) if f.get('type') == 'plane']
                if any(n == xs[0].args[0] and close(M.evaluate(xs[1], self.world()), v) for n, v in drawn):
                    return True
        return False

    def source(self, *texts):
        """FROM_PROBLEM when everything the check starts from is printed in the problem."""
        proven = [plain(a) for a in self.answers] if self.levels and not self.out.wrong and set(self.levels) == {FROM_PROBLEM} else []
        missing = [t for t in texts if not self.in_problem(t) and plain(t) not in proven]
        if missing:
            self.say(f'"{missing[0]}" is not printed in the problem')
        return FROM_SETUP if missing else FROM_PROBLEM

    @staticmethod
    def from_problem():
        return FROM_PROBLEM

    @staticmethod
    def from_setup():
        return FROM_SETUP

    def chosen(self, c, count=None):
        """The answers this check is about, as text: all of them, or the ones numbered in "answer"."""
        if not self.answers:
            raise MathError('the answer has no math in it: put the math between $ and $')
        picked = as_list(c.get('answer')) or list(range(1, len(self.answers) + 1))[:count]
        for k in picked:
            if type(k) is not int or not 1 <= k <= len(self.answers):
                raise MathError(f'there is no answer number {k}')
        self.looked_at.update(picked)
        return [self.answers[k - 1] for k in picked]

    def compare_answer(self, text, true, digits=None, world=None, what=''):
        """Does every value written in this answer equal the true value? 'x = 2/3 ≈ 0.67' has two of them."""
        w = world or self.world()
        ok = seen = False
        for xs, ops in statements(parse(text)):
            for k, x in enumerate(xs):
                if x.tag == 'atom' and x.args[0] not in w.values and letters(x) and x.args[0] not in 'ei' or x.tag == 'sub':
                    continue
                try:
                    vals = M.every_value(x, w)
                except Unknown:
                    continue
                seen = True
                whole = digits == 0 and M.unwrap(x).tag == 'atom' and M.is_number(M.unwrap(x))      # 158 deliveries, with "round": 0
                rounded = digits is not None and '.' in show(x) or whole or (k and ops[k - 1] == '≈')
                if rounded and not whole and M.unwrap(x).tag not in ('atom', 'unary', 'percent', 'deg') and all(close(v, true, w.tolerance) for v in vals):
                    ok = True                                       # 45(0.25)^{2}(0.75)^{8} is exact, not a rounded number
                    continue
                if rounded:
                    good = all(M.rounds_to(x, v, true, w) for v in vals)
                    if good and digits is not None and not any(y.tag == 'percent' for y in M.walk(x)):
                        shown = [len(t.split('.')[1]) if '.' in t else 0 for t in M.atoms(x) if M.NUMBER.fullmatch(t)]
                        if shown and max(shown) != digits:
                            self.out.fail(f'{what}{show(x)} should have {digits} decimal place{"s" * (digits != 1)}')
                else:
                    good = all(close(v, true, w.tolerance) for v in vals)
                ok = ok or good
                if not good:
                    hint = ''
                    if not rounded and all(M.rounds_to(x, v, true, w) for v in vals) and M.atoms(x):
                        hint = ' (if it is rounded, add "round" to the check, or write ≈ in front of it)'
                    self.out.fail(f'{what}the key says {show(x)}, but it should be {nice(true)}{hint}')
        if not seen:
            raise MathError(f'no value found in the answer "{text}"')
        return ok

    def define(self, given):
        """Worlds from lines like 'u = ⟨3, 4⟩', 'f(x) = 2x + 1' and 'c = 5'."""
        w = self.world()
        for text in as_list(given):
            xs, ops = chain(parse(text))
            if ops != ['=']:
                raise MathError(f'"{text}" should be like "u = ⟨3, 4⟩" or "f(x) = 2x + 1"')
            name, body = xs
            if name.tag == 'join' and name.args[0].tag == 'atom' and name.args[1].tag == 'group':
                if not function_name(name):
                    raise MathError(f'can\'t read the function in "{text}"')
                self.define_function(w, *function_name(name), body)
            else:
                w.values[show(name)] = M.evaluate(body, w)
        if self.calc:
            w.tolerance = 1e-6
        return w

    def define_function(self, w, name, var, body, note=True):
        w.functions[name] = M.Body(var, body, w)
        if note:
            self.bodies[name] = (var, body)

    # ---- the checks
    def check_none(self, c):
        self.looked_at.update(as_list(c.get('answer')) or range(1, len(self.answers) + 1))
        self.say(c.get('why') or 'no reason given')
        return NOT_CHECKED

    def check_solve(self, c):
        """Solve the equation from scratch, then compare with every solution in the key."""
        var, text = c.get('for', 'x'), c['equation']
        xs, ops = chain(parse(text))
        if ops != ['=']:
            raise MathError('"equation" should have one equals sign')
        world = self.define(c.get('given'))
        inside = world.copy()

        def f(x):
            inside.values[var] = x
            return M.real(M._add(M.evaluate(xs[0], inside), M.evaluate(xs[1], inside), -1))

        def solves(x):
            try:
                inside.values[var] = x
                return close(M.evaluate(xs[0], inside), M.evaluate(xs[1], inside), 1e-8)
            except M.UNDEFINED:
                return False

        printed, rounded = [], []
        rejected = [M.value(str(r), world) for r in as_list(c.get('rejected'))]
        listed_out = list(rejected)
        thrown_out = self.thrown_out()
        texts = [] if c.get('no_solution') and not self.answers else self.chosen(c)
        if 'i' not in world.values and any('i' in M.atoms(parse(s)) for s in texts):        # x = -2 ± 3i
            return self.check_fits({'equations': text, **{k: c[k] for k in ('given', 'answer') if k in c}}, every=True)
        bare = not any(self._answers_for(s, var) for s in texts)
        for s in texts:
            for st, st_ops in self._answers_for(s, var, bare):
                for k, x in enumerate(st):
                    try:
                        vals = M.every_value(x, world)
                    except Unknown:
                        continue
                    if st_ops[k] == '≈' or (c.get('round') is not None and '.' in show(x)) or c.get('round') == 0 and not letters(x):
                        rounded += [(v, M.rounding_room(x, world), show(x)) for v in vals]
                    elif st_ops[k] == '=':
                        printed += [v for v in vals if not any(close(v, u) for u in printed)]
                        if s in thrown_out:
                            self.thrown += vals
                            for v in vals:
                                if listed_out and not any(close(v, r) for r in listed_out):
                                    self.out.fail(f'the answer throws out {var} = {nice(v)}, but "rejected" in the check has {", ".join(map(nice, listed_out))}')
                            rejected += [v for v in vals if not any(close(v, r) for r in rejected)]
                        else:
                            for v in vals:
                                if any(close(v, r) for r in rejected):
                                    self.out.fail(f'the answer lists {var} = {nice(v)} like a solution, but it is thrown out: '
                                                  'say that it is extraneous')
        listed = [v for v in printed if not any(close(v, r) for r in rejected)]
        size = max([abs(M.real(v)) for v in printed + rejected] + [v for v, _, _ in rounded] + [10])
        interval = c.get('interval')
        if interval:
            lo, hi = (M.real(M.value(str(x), world)) for x in interval)
        else:
            hi = min(max(50, 1.5 * size), 1e6)
            lo = -hi
        for r in rejected:
            if solves(r) and (not interval or lo <= r <= hi):
                self.out.fail(f'{var} = {nice(r)} is rejected in the key, but it does solve the equation (if the situation rules it out, '
                              'like a time before 0, keep "rejected" and add an "interval")')
        roots = M.find_roots(f, lo, hi, 1200 if self.calc else 4000)
        if interval and not c.get('include_end'):
            roots = [r for r in roots if not close(r, hi)]
        for v in listed:
            if not solves(v):
                self.out.fail(f'{var} = {nice(v)} does not solve {text}')
            elif interval and not lo - 1e-9 <= v <= hi + 1e-9:
                self.out.fail(f'{var} = {nice(v)} is outside the interval')
        for v, room, shown in rounded:
            if not any(abs(M.real(v) - r) <= room for r in roots):
                near = min(roots, key=lambda r: abs(r - v), default=None)
                self.out.fail(f'{var} = {shown} is not a rounded solution' + (f' (the closest is {nice(near)})' if near is not None else ''))
        for r in roots:
            if not any(close(r, v, 1e-6) for v in listed) and not any(abs(M.real(v) - r) <= room for v, room, _ in rounded):
                self.out.fail(f'the key is missing the solution {var} = {nice(r)}')
        if c.get('no_solution'):
            if listed or rounded:
                self.out.fail('the check says there is no solution, but the key gives one')
        elif not listed and not rounded:
            self.out.fail(f'no solution is written in the answer: write it as ${var} = ...$')
        self.say(f'{"no solutions" if not roots else str(len(roots)) + " solution" + "s" * (len(roots) != 1)} '
                            f'from {nice(lo)} to {nice(hi)}')
        if interval:
            self.outside = lambda xs, ops: next((v for v in M.find_roots(f, lo - 50, hi + 50, 4000)
                                                 if not lo <= v <= hi and self.true_chain(xs, ops, world.copy(**{var: v}))), None)
        ends, wide = [], max(50, hi - lo)                           # the ends of the interval that leave a solution out
        for end, a, b in ((lo, lo - wide, lo), (hi, hi, hi + wide)) if interval else ():
            if any(not close(r, end) for r in M.find_roots(f, a, b, 300 if self.calc else 1000)):
                ends.append(end)
        true = [v for v in listed if solves(v)]
        true += [r for r in roots if not any(close(r, v, 1e-6) for v in true)]
        if true or rejected:                                        # -5(t - 4)(t + 2) = 0 is wrong at t = -2, also when time starts at 0
            repeats = any(a in M.TRIG for t in [text, *as_list(c.get('given'))] for a in M.atoms(parse(t)))
            more = wide if interval and not repeats else 0 if not interval or c.get('include_end') else -1e-6 * max(1, abs(hi))
            self.solved_for = var, world, lo - max(more, 0), hi + more, true + rejected, solves
        if self.calc:
            self.use_varying(self.varying(world, var, []))
            return self.printed_setup(c, text, ends)
        tries = []
        for kind, vals in (('true', true), ('rejected', rejected)):
            for v in vals:
                w = world.copy(**{var: v})
                w.kind = kind
                tries.append(w)
        self.use(tries or [world])
        return self.printed_setup(c, text, ends)

    def printed_setup(self, c, text, ends=()):
        """FROM_PROBLEM when the problem prints the equation, the values of other letters, and the interval."""
        missing = [nice(v) for v in ends if not self.is_printed(v)]
        level = self.source(text, *as_list(c.get('given')))
        if missing:
            self.say(f'the interval leaves out a solution past {" and ".join(missing)}, which the problem doesn\'t print')
        return FROM_SETUP if missing else level

    def is_printed(self, v):
        """Is this number in the problem by itself? The 3 in x = 3, 0 ≤ x ≤ 3, (3, 4), f(3), ∫_{0}^{3} or "3 seconds" is, and the one in 3x isn't."""
        spots = [x for s in self.given_text for xs, _ in statements(parse(s)) for x in xs]
        spots += [y for e in list(spots) for x in M.walk(e) if x.tag in ('group', 'list', 'int', 'lim', 'between') for y in x.args if isinstance(y, M.Expr)]
        for x in spots:
            try:
                if close(M.real(M.evaluate(x, self.world())), v):
                    return True
            except (Unknown, *M.UNDEFINED):
                pass
        return v in self.printed_numbers(math=False)

    def stray(self, xs, ops):
        """A number that solves this line but not the problem, like the -3 in (x - 5)(x + 3) = 0. None if there is none."""
        if not self.solved_for or any(op != '=' for op in ops) or any(M.has_calc(x) for x in xs):
            return None
        var, world, lo, hi, known, solves = self.solved_for
        w = world.copy()
        w.kind, w.tolerance = 'true', 1e-9
        if sum(self.true_chain(xs, ops, w.copy(**{var: lo + (hi - lo) * part})) for part in (.137, .291, .458, .613, .829)) > 2:
            return None                                             # (x + 1)^{2} = x^{2} + 2x + 1 is true for every x
        for sign in M.signs(*xs):
            for p, q in zip(xs, xs[1:]):
                def off(x):
                    w.values[var], w.sign = x, sign
                    return M.real(M.evaluate(p, w)) - M.real(M.evaluate(q, w))
                try:
                    found = M.find_roots(off, lo, hi, 1000)
                except Unknown:                                     # a letter that only the steps give a value
                    return None
                for r in found:
                    if not any(close(r, v, 1e-6) for v in known) and not solves(r) and self.true_chain(xs, ops, w.copy(**{var: r})):
                        return r
        return None

    def thrown_out(self):
        """The answers that the key says are no good: '$x = 5$ ($x = -2$ is extraneous)' -> ['x = -2']"""
        pieces = re.split(r'\$([^$]*)\$', self.part['answer'].replace('\\$', '¤'))
        texts, maths = pieces[::2], pieces[1::2]
        bad = [False] * len(maths)
        for k, words in enumerate(texts):
            if k < len(maths) and re.search(r'\b(not|reject|rejected|reject that|throw out)\s*$', words, re.I):
                bad[k] = True                                       # "$x = 5$, not $x = -2$"
            elif k and re.search(r"extraneous|reject|thrown|invalid|\b(do|does|is|are) not\b|n't", words, re.I):
                bad[k - 1] = True
                j = k - 1
                while j and re.fullmatch(r'[\s,]*(and|or)?\s*', texts[j]) and re.search(r"\b(are|do)\b|don't|aren't", words, re.I):
                    j -= 1                                          # "$x = 1$ and $x = 2$ are extraneous"
                    bad[j] = True
        return [m for m, b in zip(maths, bad) if b]

    @staticmethod
    def _answers_for(text, var, bare=False):
        """The values given to var: 'x = 1/2 ≈ 0.5' -> [([1/2, 0.5], ['=', '≈'])]. 'x = 3, 5' gives both. "$5$ hours" is bare: it doesn't name the letter."""
        out, last = [], False
        for xs, ops in statements(parse(text)):
            if bare and not letters(xs[0]):
                out.append((xs, ['='] + ops))
            elif xs[0].tag == 'atom' and xs[0].args[0] in (var, 'ξ') and ops:
                out.append((xs[1:], ops))
                last = True
            elif last and not ops:
                out.append((xs, ['=']))
            else:
                last = False
        return out

    def check_inequality(self, c):
        """The answer is true for the same numbers as the inequality: tried on both sides of every edge, and at the edges."""
        var, text = c.get('for', 'x'), c['inequality']
        xs, ops = chain(parse(text))
        if not ops or any(op not in '<>≤≥≠' for op in ops):
            raise MathError('"inequality" should have <, >, ≤, ≥ or ≠')
        world = self.define(c.get('given'))
        said, edges, left_out, words = [], [], [], self.part['answer'].lower()
        everything = 'all real' in words
        but = everything and re.search(r'\b(except|but|other than)\b', words)
        for s in self.chosen(c) if self.answers else []:
            for st, st_ops in statements(parse(s)):
                if but and st_ops in ([], ['=']):                   # "All real numbers except $x = 4$"
                    left_out += [M.real(v) for v in M.every_value(st[-1], world)]
                elif st_ops and any(var in letters(x) for x in st):
                    said.append((st, st_ops))
                    edges += [M.real(v) for x in st if var not in letters(x) for v in M.every_value(x, world)]
        edges += left_out
        apart = bool(said) and all(ops == ['≠'] for _, ops in said)                        # "$x ≠ 3$ and $x ≠ -3$" is true where both are
        if len(said) > 1 and re.search(r'\band\b', words) and not apart:
            raise MathError(f'write the answer as one line, like $-1 < {var} < 3$, or with "or" between two parts')
        if not said and not everything and 'no solution' not in words:
            raise MathError(f'write the answer like ${var} > 3$, "All real numbers" or "No solution"')
        size = min(max([50] + [1.5 * abs(v) for v in edges]), 1e6)
        inside = world.copy()

        def between(p, q):
            def f(x):
                inside.values[var] = x
                return M.real(M.evaluate(p, inside)) - M.real(M.evaluate(q, inside))
            return f
        for p, q in zip(xs, xs[1:]):
            edges += M.find_roots(between(p, q), -size, size, 1200 if self.calc else 4000)
        edges = sorted(set(edges))
        tries = edges + [v + d for v in edges for d in (-.001, .001)] + [(a + b) / 2 for a, b in zip(edges, edges[1:])]
        tries += [-size + 2 * size * (k + .37) / 400 for k in range(400)]
        self.region = {'var': var, 'world': world, 'tries': sorted(tries), 'edges': edges}
        self.solved_for = var, world, -size, size, edges, lambda v: False
        want = self.region['true'] = self.where_true(xs, ops)
        got = [self.where_true(*s) for s in said] or [set(range(len(tries))) if everything else set()]
        got = set.intersection(*got) if apart else set().union(*got)
        got -= {k for k, v in enumerate(self.region['tries']) if any(close(v, u) for u in left_out)}
        if got != want:
            at = min(got ^ want, key=lambda k: (self.region['tries'][k] not in edges, abs(self.region['tries'][k])))
            v = self.region['tries'][at]
            self.out.fail(f'{var} = {nice(v)} {"makes" if at in want else "does not make"} {text} true, but the answer '
                          f'{"leaves it out" if at in want else "includes it"}')
        if self.calc:
            self.tries = self.varying(world, var, [])
        self.say(f'same numbers from {nice(-size)} to {nice(size)}')
        self.use([world])
        return self.source(text, *as_list(c.get('given')))

    def where_true(self, xs, ops):
        """Which of the numbers that are tried make this true. At an edge the two sides are equal, so < is false and ≤ is true."""
        out, w, signs, every = set(), self.region['world'].copy(), M.signs(*xs), all if '≠' in ops else any    # x ≠ ±3 is both, and x = ±3 is one of the two

        def true(sign):
            w.sign = sign
            try:
                sides = [M.real(M.evaluate(x, w)) for x in xs]
            except M.UNDEFINED:
                return False
            return all((op in '≤≥=≈') if close(p, q) else op == '≠' or (p < q) == (op in '<≤') and op not in '=≈' for op, p, q in zip(ops, sides, sides[1:]))
        for k, v in enumerate(self.region['tries']):
            w.values[self.region['var']] = v
            if every(true(sign) for sign in signs):
                out.add(k)
        return out

    def region_line(self, xs, ops, text, where, skip, work):
        """A line about x in an inequality problem. Returns where it is true, for a line of work with an inequality in it."""
        got = self.where_true(xs, ops)
        if all(op == '=' for op in ops):                            # x = 3 is an edge of the answer, or a number being tried
            stray = self.stray(xs, ops) if work else None
            if stray is not None:
                self.out.fail(f'{where}: "{text}" is also true for {self.region["var"]} = {nice(stray)}, which is not an edge of the answer')
            elif any(self.region['tries'][k] in self.region['edges'] for k in got):
                self.out.true += 1
            elif work:
                self.out.fail(f'{where}: "{text}" is not an edge of the answer')
            else:
                skip('a number to try')
            return None
        want, tries = self.region['true'], self.region['tries']
        if set(ops) == {'≠'} and got > want and any(tries[k] in self.region['edges'] for k in set(range(len(tries))) - got):
            self.out.true += 1                                      # "x ≠ -2" for (x - 1)/(x + 2) ≤ 0 is a fact, but not the whole answer
            return None
        if where.startswith('step') and 'words' not in where:
            return got
        if got == self.region['true']:
            self.out.true += 1
        else:
            skip('a condition, not a fact')
        return None

    def samples(self, names, world, positive=False):
        """Worlds with random values for these letters, some negative unless the problem says positive."""
        out = []
        for k in range(12):
            vals = {n: self.random.uniform(.4, 2.6) * (1 if positive or k < 6 else self.random.choice((-1, 1))) for n in sorted(names)}
            out.append(world.copy(**vals))
        return out

    def check_equal(self, c):
        """The answer equals the expression for many random values, and is in the form that was asked for."""
        text, world = c['expression'], self.define(c.get('given'))
        tree = parse(text)
        if chain(tree)[1]:
            return self.equal_equation(c, text, world)
        names = {n for n in letters(tree) if n not in world.values and n not in world.functions and n not in 'ei'}
        worlds = self.samples(names, world, c.get('assume') == 'positive')
        for s in self.chosen(c, 1):
            xs, _ = chain(parse(s))
            answer = xs[-1]
            if plain(show(answer)) == plain(show(tree)):
                self.out.fail('the answer is the same as the problem')
            tried = 0
            for w in worlds:
                w.complex = 'i' in M.atoms(tree) and 'i' not in w.values
                try:
                    want = M.evaluate(tree, w)
                except M.UNDEFINED:
                    continue
                try:
                    got = M.evaluate(answer, w)
                except M.UNDEFINED:
                    got = None
                tried += 1
                if got is None or not close(got, want, 1e-8):
                    at = ', '.join(f'{n} = {w.values[n]:.3g}' for n in sorted(names))
                    self.out.fail(f'{show(answer)} does not equal {text}' + (f' (at {at}: {"undefined" if got is None else nice(got)}, '
                                  f'not {nice(want)})' if at else f' ({nice(got) if got is not None else "undefined"}, not {nice(want)})'))
                    break
            if not tried:
                raise MathError('the expression is undefined for every value that was tried')
            for form in as_list(c.get('form')):
                self.check_form(form, answer)
        self.use(worlds if names else [world])

        def has_value(name, x):
            for v in M.every_value(x, world):
                try:
                    M.evaluate(tree, worlds[0].copy(**{name: v}))
                    return True
                except M.UNDEFINED:
                    pass
            return False
        self.has_value = has_value if names else None
        self.say(f'equal at {tried} random values' if names else 'same value')
        self.asked_form(c)
        return self.source(text, *as_list(c.get('given')))

    def equal_equation(self, c, text, world):
        """An equation written another way: solved for one letter, in center-radius form, or with x and y for r and θ. It has to be true for the same numbers."""
        s, positive = self.chosen(c, 1)[0], c.get('assume') == 'positive'
        problem, answer = chain(parse(text)), chain(parse(s))
        if {*problem[1], *answer[1]} != {'='} or not answer[1]:
            raise MathError('the problem and the answer should both be equations here')
        if plain(s) == plain(text):
            self.out.fail('the answer is the same as the problem')
        words = f'{self.problem.get("lead") or ""} {self.part["ask"]}'
        letter = re.search(r'\bfor \$\s*([^$\s]+)\s*\$', words) if re.search(r'\b(solve|isolate|rearrange)', words, re.I) else None
        if letter and (show(answer[0][0]) != letter[1] or any(letter[1] in letters(x) for x in answer[0][1:])):
            self.out.fail(f'the answer is not solved for {letter[1]}')
        for form in as_list(c.get('form')):
            for x in answer[0]:
                self.check_form(form, x)
        self.asked_form(c)
        names, polar = equations.alphabets(problem, answer, world)
        if not any(names):                                          # log_{2} 8 = 3 and 2^{3} = 8
            for eq, one in ((problem, text), (answer, s)):
                if not M.holds(*eq, world):
                    self.out.fail(f'{one} is not true')
            self.say('both are true, but a person should see if they say the same')
            return FROM_SETUP
        found = equations.differ(problem, answer, world, self.random, positive)
        if found:
            at = ', '.join(f'{n} = {v:.3g}' for n, v in sorted(found[0].items()))
            try:
                hint = min(found[0].values()) < 0 and not equations.differ(problem, answer, world, self.random, True)
            except MathError:
                hint = False
            self.out.fail(f'{s} does not say the same as {text}: at {at}, only the one in the {"answer" if found[1] else "problem"} is true' +
                          (' (if the letters are positive, add "assume": "positive")' if hint else ''))
        spots = equations.places(problem, names[0], world, self.random, positive, 6)
        if polar:                                                   # every point gets x, y, r and θ, written the way that fits the answer
            spots = [next((p for p in ways if equations.holds(answer, p, world)), ways[0]) for ways in (equations.names_of(p, world) for p in spots)]
        worlds = [world.copy(**p) for p in spots]
        for w in worlds:
            w.kind, w.tolerance = 'place', 1e-7
        self.use(worlds)
        self.say('true for the same numbers' + ('' if letter or c.get('form') else ', but read its form yourself'))
        return self.source(text, *as_list(c.get('given')))

    def asked_form(self, c):
        """"Factor completely" needs a check of the form too, or 2(x^{2} - 9) would pass."""
        words = re.sub(r'\$[^$]*\$', 'it', f'{self.problem.get("lead") or ""} {self.part["ask"]}')
        for pattern, form in ASKED:
            if 'form' not in c and re.search(pattern, words, re.I):
                self.out.fail(f'the problem asks for a form, so the check needs "form": "{form}" (or "form": [] if any form will do)')

    def check_form(self, form, e):
        say = self.out.fail
        fracs = [x for x in M.walk(e) if x.tag == 'frac']
        negative = lambda x: x.tag == 'pow' and (M.exact(x.args[1]) or 0) < 0
        if form == 'no_variable_in_denominator':
            if any(letters(f.args[1]) for f in fracs):
                say('a variable is still in a denominator')
        elif form == 'no_negative_exponents':
            if any(negative(x) for x in M.walk(e)):
                say('there is still a negative exponent')
        elif form == 'no_radical_in_denominator':
            if any(y.tag == 'root' or y.tag == 'pow' and (M.exact(y.args[1]) or Fraction(1)).denominator > 1
                   for f in fracs for y in M.walk(f.args[1])):
                say('a root is still in a denominator')
        elif form == 'single_log':
            logs = [a for a in M.atoms(e) if a in ('log', 'ln')]
            top = M._flat(e)[0]
            if len(logs) != 1 or not (top.tag == 'atom' and top.args[0] in ('log', 'ln') or top.tag == 'sub'):
                say('this is not a single log')
        elif form == 'lowest_terms':
            for f in fracs:
                p, q = M.exact(f.args[0]), M.exact(f.args[1])
                if p is not None and q is not None and (p.denominator != 1 or q.denominator != 1 or math.gcd(int(p), int(q)) > 1):
                    say(f'{show(f)} is not in lowest terms')
        elif form == 'simple_radicals':
            for x in M.walk(e):
                n = M.exact(x.args[1]) if x.tag == 'root' else None
                if n is None:
                    continue
                if n.denominator != 1:
                    say(f'{show(x)} has a fraction under the root')
                elif any(abs(int(n)) % k ** x.args[0] == 0 for k in range(2, int(abs(n) ** (1 / x.args[0]) + 1e-9) + 1)):
                    say(f'{show(x)} can be simplified more')
        elif form == 'expanded':
            sums = lambda x: M.unwrap(x).tag == 'binary' and M.unwrap(x).args[0] in '+-'
            for x in M.walk(e):
                fs = M._flat(x) if x.tag == 'join' else []
                if x.tag == 'pow' and sums(x.args[0]) or any(sums(f) and not (j and M._names_function(fs[j - 1])) for j, f in enumerate(fs)):
                    say('this is not fully expanded')
                for f, after, last in zip(fs, fs[1:], fs[2:] + [None]):
                    inside = M.unwrap(after)
                    if last is not None and M.is_number(inside):    # log 2x is log(2x)
                        inside = M.Expr('join', inside, last)
                    if {'log', 'ln'} & set(M.atoms(f)[:1]) and letters(inside) and (inside.tag in ('join', 'frac', 'pow', 'root') or inside.tag == 'binary' and inside.args[0] == '·'):
                        say(f'{show(f)}({show(inside)}) can still be split up')
        elif form == 'factored':
            self.check_factored(e)

    def check_factored(self, e):
        def factors(x):
            x = M.unwrap(x)
            if x.tag == 'unary' and x.args[0] == '-':
                return factors(x.args[1])
            if x.tag == 'join' or x.tag == 'binary' and x.args[0] == '·':
                return [f for y in x.args if isinstance(y, M.Expr) for f in factors(y)]
            if x.tag == 'pow' and (M.exact(x.args[1]) or Fraction(1, 2)).denominator == 1:
                return factors(x.args[0])
            return [x]
        fs, top = factors(e), M.unwrap(e)
        while top.tag == 'unary':
            top = M.unwrap(top.args[1])
        if top.tag == 'binary' and top.args[0] != '·':
            self.out.fail('the answer is a sum, so it is not factored')
            return
        for f in fs:
            p = M.polynomial(f)
            if p is None or len(p) < 2:
                continue
            left = leftover_factor(p)
            if left:
                self.out.fail(f'({show(f)}) can still be factored: {left}')
            elif max(sum(k for _, k in m) for m in p) > 3 and not is_sum_of_two(p):
                self.say(f'could not be sure ({show(f)}) is fully factored')

    def check_value(self, c):
        """Work out one expression. "expression" is printed in the problem, "compute" is a setup written for the check."""
        text = c.get('expression') or c.get('compute')
        if not text:
            raise KeyError('expression')
        world = self.define(c.get('given'))
        world.complex = 'i' in M.atoms(parse(text)) and 'i' not in world.values
        true = self.value_or_none(parse(text), world, c)
        world.complex = False
        for s in self.chosen(c, 1) if true is not None else []:
            self.compare_answer(s, true, c.get('round'), world)
        for f in as_list(c.get('form')):
            for s in self.chosen(c, 1):
                self.check_form(f, chain(parse(s))[0][-1])
        if c.get('expression'):
            self.asked_form(c)
        if self.calc:
            self.steps_for(world, parse(text))
        else:
            self.use([world])
        if c.get('compute'):
            seen = {a for s in self.given_text for a in M.atoms(parse(s))}
            words = ' '.join([self.part['ask'], self.problem.get('lead') or ''] + [p[k] for p in self.earlier() for k in ('ask', 'answer')] +
                             [str(x) for f in self.figures for r in f.get('rows', []) for x in r]).replace('\\$', '')
            seen |= {n.replace(',', '') for n in M.NUMBER.findall(words)}
            there = [float(n.replace(',', '')) for n in seen if M.NUMBER.fullmatch(n)]
            there += [float(n.replace(',', '')) / 100 for n in re.findall(rf'({M.NUMBER.pattern})\s*\$?\s*%', words)]     # 55% is 0.55
            new = sorted({a for a in M.atoms(parse(text)) if M.NUMBER.fullmatch(a) and not any(close(float(a.replace(',', '')), v) for v in there)} - {'1', '2'})
            self.say(f'setup: {text}' + (f'; {", ".join(new)} not in the problem' if new else ''))
            return FROM_SETUP
        return self.source(text, *as_list(c.get('given')))

    def check_find(self, c):
        """Work out things like u - 2v, |u|, f(-2) or "direction of u" from what the problem gives."""
        given, finds = as_list(c.get('given')), as_list(c['find'])
        world = self.define(given)
        texts = self.chosen(c)
        if len(texts) < len(finds):
            raise MathError(f'it looks for {len(finds)} answers, but the key has {len(texts)}')
        per = [[t] for t in texts] if len(texts) == len(finds) else None
        if per is None:
            if len(finds) != 1:
                raise MathError(f'it looks for {len(finds)} answers, but the key has {len(texts)}: use "answer" to pick')
            per = [texts]
        for what, answers in zip(finds, per):
            if what.startswith('inverse of '):
                self.compare_inverse(what[11:].strip(), answers, world)
                continue
            listed = self.phrase(what, world)
            if listed is not None:
                self.compare_list(answers, listed, c.get('round'), world, what)
                continue
            if what.startswith('direction of '):
                v = M.value(what[13:], world)
                x, y = v.v if isinstance(v, Vec) else (v.real, v.imag)
                true = world.from_radians(math.atan2(y, x)) % world.from_radians(2 * math.pi)
            else:
                tree = parse(what)
                world.complex = 'i' in M.atoms(tree) and 'i' not in world.values
                true = M.evaluate(tree, world)
                world.complex = False
            for s in answers:
                self.compare_answer(s, true, c.get('round'), world, f'{what}: ')
        if self.calc:
            self.use_varying(self.varying(world, self.body_letter(), []))
        elif not self.options:
            self.use([world])
        self.say('found ' + ', '.join(finds))
        return self.source(*given)

    def compare_inverse(self, name, texts, world):
        """The inverse takes f(t) back to t, for every t that the problem allows."""
        if name not in self.bodies:
            raise Unknown(name)
        f, var = world.functions[name], self.bodies[name][0]
        limits = [s for t in self.given_text for s in statements(parse(t)) if s[1] and set(s[1]) <= set('<>≤≥') and set().union(*map(letters, s[0])) == {var}]
        for s in texts:
            answer, pairs = chain(parse(s))[0][-1], []
            letter = next(iter(sorted(letters(answer) - set(world.values) - {'e'})), var)
            for k in range(200):
                t = self.random.uniform(-3, 3) if k % 2 else self.random.uniform(-40, 40)
                if len(pairs) == 20 or not all(M.holds(*s, world.copy(**{var: t})) for s in limits):
                    continue
                try:
                    v = M.real(f(t))
                except M.UNDEFINED:
                    continue
                try:
                    back = M.real(M.evaluate(answer, world.copy(**{letter: v})))
                except M.UNDEFINED:
                    back = None
                if back is None or not close(back, t, 1e-6):
                    same = back is not None and self.true_chain([parse(f'{name}({var})'), parse('ξ')], ['='], world.copy(**{var: back, 'ξ': v}))
                    self.out.fail(f'{show(answer)} is not the inverse of {name}: {name}({t:.4g}) is {v:.4g}, and it takes {v:.4g} to {"nothing" if back is None else f"{back:.4g}"}' +
                                  (f' ({name}({back:.4g}) is the same number, so {name} has an inverse only if the problem says which {var} to use)' if same else ''))
                    break
                pairs.append((t, v))
            if not pairs and not self.out.wrong:
                raise MathError(f'{name} is undefined at every {var} that was tried')
            world.functions[name + '^{-1}'] = M.Body(letter, answer, world)
            y = 'x' if var == 'y' else 'y'                          # x = f(y) after the letters trade places, and y = f(x) before
            self.options.append(world.copy(**{var: pairs[0][0], y: pairs[0][1]}) if pairs else world)
            self.use([world.copy(**{var: v, y: t}) for t, v in pairs[:4]] or [world])

    def check_fits(self, c, every=False):
        """Put the answer's values into every equation or condition of the problem."""
        given, conditions = as_list(c.get('given')), as_list(c['equations'])
        if uses_calculus(conditions):
            return self.fits_calculus(c, given, conditions)
        world, rows = self.define(given), [(text, *chain(parse(text))) for text in conditions]
        names = sorted({n for _, xs, _ in rows for x in xs for n in letters(x)} - {*world.values, *world.functions, 'e', 'i'})
        cases = self.cases(self.chosen(c), names, world)
        tries = [world.copy(**case) for case in cases]
        for text, xs, ops in rows:
            if not ops:
                raise MathError(f'"{text}" is not an equation')
            for case, w in zip(cases, tries):
                if not M.holds(xs, ops, w):
                    at = ', '.join(f'{n} = {nice(v)}' for n, v in case.items() if n in names)
                    self.out.fail(f'the answer does not fit {text}' + (f' when {at}' if at else ''))
        rules = [n for n in world.functions if n in {show(xs[0]) for s in self.chosen(c) for xs, _ in statements(parse(s))}]
        body = next((xs[1] for s in self.chosen(c) for xs, ops in statements(parse(s)) if ops and rules == [show(xs[0])]), None)
        if body is not None:                                        # y = 2x + 1: the steps should be true all along the line
            x = next(iter({n for n in letters(body) if n not in world.values and n not in 'ei'}))
            self.curve = rules[0]
            self.use([world.copy(**{x: v, rules[0]: world.functions[rules[0]](v)}) for v in (self.random.uniform(-3, 3) for _ in range(4))])
        elif world.sequences and 'n' not in world.values:           # t_{n} = 3n + 1 should be true for every n
            self.use([world.copy(n=float(n)) for n in (2, 3, 5)])
        else:
            if len(cases) > 1:
                self.unknowns = set(cases[0])
                for w in tries:
                    w.kind = 'true'
            self.use(tries)
        self.say(f'fits {len(conditions)} condition{"s" * (len(conditions) != 1)}')
        level = self.source(*given, *conditions)
        if len(rows) == len(names) == 1 and rows[0][2] == ['='] and names[0] in cases[0]:
            p = M.polynomial(M.Expr('binary', '-', *rows[0][1]))    # x^{2} + 4x + 13 = 0 has no more than two solutions
            if p and all(n == names[0] for m in p for n, _ in m) and equations.all_roots(p, names[0], [case[names[0]] for case in cases]):
                return level
            if every and p:
                self.out.fail(f'{conditions[0]} has more solutions than the answer gives')
        return FROM_SETUP if level == FROM_SETUP else WORKS

    def cases(self, texts, names, world):
        """What the answer says the letters are, one dict for each solution. "$x = 1$, $y = 2$ or $x = 2$, $y = 1$" has two, and so does "$(1, 2)$ and $(2, 1)$"."""
        got, bare = {}, []
        for s in texts:
            for xs, ops in statements(parse(s)):
                first = xs[0]
                if ops[:1] == ['='] and first.tag in ('atom', 'sub') and show(first) != 'ξ':
                    vals = self.take_answer(first, xs[1], world)
                    if vals:
                        got.setdefault(show(first), []).extend(vals)
                        world.values.setdefault(show(first), vals[0])
                elif not ops and first.tag == 'group' and first.args[1].tag == 'list' and len(first.args[1].args) == len(names):
                    for n, x in zip(names, first.args[1].args):
                        got.setdefault(n, []).extend(M.every_value(x, world))
                elif not letters(xs[-1]) and (not ops or show(first) == 'ξ'):
                    bare += M.every_value(xs[-1], world)
        if bare and not got and len(names) == 1:                    # "$5$ hours" when there is only one letter
            got[names[0]] = bare
        count = max(map(len, got.values()), default=1)
        for n, v in got.items():
            if len(v) not in (1, count):
                raise MathError(f'the answer gives {len(v)} values for {n} and {count} for another letter: write one solution after the other, like x = 1, y = 2 or x = 2, y = 1')
        out = []
        for k in range(count):
            case = {n: v[k % len(v)] for n, v in got.items()}
            if case not in out:
                out.append(case)
        return out

    @staticmethod
    def take_answer(name, body, world):
        """'x = 3' is a value, and it is returned. 'y = 2x + 1' can be used as y(3), and 't_{n} = 3n' as t_{5}."""
        free = {n for n in letters(body) if n not in world.values and n not in 'ei'}
        if name.tag == 'sub' and len(letters(name.args[1])) == 1:
            n = next(iter(letters(name.args[1])))
            world.sequences[name.args[0].args[0]] = lambda k: M.evaluate(body, world.copy(**{n: float(k)}))
            world.functions[name.args[0].args[0]] = world.sequences[name.args[0].args[0]]     # t(4) means t_{4}
        elif len(free) == 1:
            x = next(iter(free))
            world.functions[show(name)] = lambda v: M.evaluate(body, world.copy(**{x: v}))
        else:
            return M.every_value(body, world)

    def check_point(self, c):
        """Every point in the answer is the same place as the given point, written in the way that was asked for."""
        text, world = c['given'], self.world()
        place = M.value(text, world)
        if not isinstance(place, (complex, Vec)):
            raise MathError(f'"{text}" is not a point')
        if c.get('choices'):
            options = [s for s in spans(self.part['ask']) if s[:1] in '(⟨' and plain(s) != plain(text)]
            want = {plain(s) for s in options if close(M.value(s, world), place, 1e-9)}
            got = {plain(s) for s in self.chosen(c)}
            for s in sorted(want - got):
                self.out.fail(f'{s.replace(" ", "")} is also the same point')
            for s in sorted(got - want):
                self.out.fail(f'{s.replace(" ", "")} is not the same point')
            self.say(f'{len(want)} of {len(options)} choices match')
        else:
            texts, forms = self.chosen(c), as_list(c.get('forms'))
            if forms and len(forms) != len(texts):
                raise MathError(f'there are {len(forms)} forms but {len(texts)} answers')
            for k, s in enumerate(texts):
                self.compare_answer(s, place, c.get('round'), world)
                pair = next((x.args[1].args for x in M.walk(parse(s)) if x.tag == 'group' and x.args[1].tag == 'list'), None)
                for cond in as_list(forms[k]) if forms else []:
                    if pair is None or len(pair) != 2:
                        raise MathError(f'"{s}" is not a point')
                    w = self.world(**{'r': M.evaluate(pair[0], world), 'θ': M.evaluate(pair[1], world),
                                      'x': M.evaluate(pair[0], world), 'y': M.evaluate(pair[1], world)})
                    xs, ops = chain(parse(cond))
                    if not M.holds(xs, ops, w):
                        self.out.fail(f'{s} does not have {cond}')
            self.say('same point')
        x, y = place.v if isinstance(place, Vec) else (place.real, place.imag)
        full = world.from_radians(2 * math.pi)
        for s in [text] + self.answers:
            pair = next((g.args[1].args for g in M.walk(parse(s)) if g.tag == 'group' and g.args[1].tag == 'list' and len(g.args[1].args) == 2), None)
            if pair and M.is_angle(pair[1], world):
                self.options.append(self.world(r=M.evaluate(pair[0], world), θ=M.evaluate(pair[1], world), x=x, y=y))
        self.use([self.world(**{'r': math.hypot(x, y), 'θ': world.from_radians(math.atan2(y, x)) % full, 'x': x, 'y': y})])
        return self.source(text)

    @staticmethod
    def plain_letters(e):
        """The letters of 8x - y. The t and n of t_{n} are not in it."""
        if e.tag == 'sub':
            return set()
        if e.tag == 'atom':
            return letters(e) - {'e', 'i'}
        return set().union(*(PartCheck.plain_letters(x) for x in e.args if isinstance(x, M.Expr)))

    def check_sequence(self, c):
        """Build the sequence from its terms, its rule or its formula, then compare."""
        given, world = c['given'], self.world()
        texts = [str(t).strip('$') for t in as_list(given.get('terms'))]
        texts += [show(x) for k in ('formula', 'rule', 'start') for t in as_list(given.get(k)) for x in chain(parse(t))[0][1:]]
        for n in sorted(set().union(*(self.plain_letters(parse(t)) for t in texts)) - {'n'}):
            world.values[n] = self.random.uniform(.4, 2.6)          # 8x - y, 6x + 2y, ...: the letters get some value
        letter_values = dict(world.values)
        name, f, first, known = make_sequence(given, world.copy())
        find = c['find']
        last = first + (known if known else 12) - 1
        ns = list(range(first, last + 1))
        starts = [str(t) for t in as_list(given.get('terms'))] + as_list(given.get('start')) + \
                 [given[k] for k in ('rule', 'formula') if given.get(k)]
        better = f
        if find == 'formula':
            for s in self.chosen(c, 1):
                xs, ops = chain(parse(s))
                if xs[0].tag != 'sub' or not ops:
                    raise MathError('write the formula like $t_{n} = ...$')
                n_name = show(xs[0].args[1])
                for x in xs[1:]:
                    for n in ns:
                        got = M.evaluate(x, self.world(**{**letter_values, n_name: float(n)}))
                        if not close(got, f(n)):
                            self.out.fail(f'the formula {show(x)} gives {nice(got)} for term {n}, but it should be {nice(f(n))}')
                            break
                body = xs[1]
                better = lambda n, body=body, n_name=n_name: M.evaluate(body, self.world(**{**letter_values, n_name: float(n)}))
            self.say(f'same {len(ns)} terms')
        elif find == 'rule':
            parts = [s for s in self.chosen(c) if chain(parse(s))[1][:1] == ['=']]
            rule = next((s for s in parts if letters(chain(parse(s))[0][0].args[1] if chain(parse(s))[0][0].tag == 'sub' else parse('0'))), None)
            if rule is None:
                raise MathError('write the rule like $t_{1} = 5$ and $t_{n+1} = 2t_{n} - 3$')
            own = self.world(**letter_values)
            for s in parts:                                         # t_{n+1} = t_{n} + d, where d = 3x
                xs, _ = chain(parse(s))
                if xs[0].tag == 'atom':
                    own.values[xs[0].args[0]] = M.evaluate(xs[1], own)
            _, g, g_first, _ = make_sequence({'rule': rule, 'start': [s for s in parts if s != rule and chain(parse(s))[0][0].tag == 'sub']}, own)
            if g_first != first:
                self.out.fail(f'the rule starts at term {g_first}, but the sequence starts at term {first}')
            for n in range(max(first, g_first), last + 1):
                if not close(g(n), f(n)):
                    self.out.fail(f'the rule gives {nice(g(n))} for term {n}, but it should be {nice(f(n))}')
                    break
            self.say(f'same {len(ns)} terms')
        elif find in ('terms', 'sum'):
            which = as_list(c['which'])
            if known and max(which) > last:
                f = better = continue_pattern(f, first, last)
                if f is None:
                    raise MathError(f'only {known} terms are given: check the formula first, then give it to this check')
            if find == 'sum':
                wants = [sum(f(k) for k in range(first, which[-1] + 1))]
            else:
                wants = [f(k) for k in which]
            got = []
            for s in self.chosen(c):
                for xs, ops in statements(parse(s)):
                    if xs[-1].tag != 'atom' or xs[-1].args[0] != '…':
                        got.append(show(xs[-1]))
            if len(got) != len(wants):
                raise MathError(f'it looks for {len(wants)} value{"s" * (len(wants) != 1)}, but the answer has {len(got)}')
            for k, (s, want) in enumerate(zip(got, wants)):
                self.compare_answer(s, want, c.get('round'), world, f'term {which[k]}: ' if find == 'terms' else 'the sum: ')
            self.say('sum' if find == 'sum' else f'term{"s" * (len(which) != 1)} {", ".join(map(str, which))}')
        elif find == 'which':
            xs, ops = chain(parse(c['where']))
            hit = None
            if known:                                               # go on after the listed terms, with the formula if it was checked
                proven = self.levels == [FROM_PROBLEM] and not self.out.wrong
                f = self.worlds[0].sequences.get(name) if proven else continue_pattern(f, first, last)
                if f is None:
                    raise MathError(f'only {known} terms are given: put a check with "find": "formula" before this one')
                better = f
            for n in range(first, 5000):
                w = self.world(**{'n': float(n)})
                w.sequences[name] = f
                try:
                    found = M.holds(xs, ops, w)
                except Unknown:                                     # t_{n-1} at the first term
                    continue
                if found:
                    hit = n
                    break
            if hit is None:
                raise MathError(f'no term has {c["where"]}')
            self.compare_answer(self.chosen(c, 1)[0], float(hit), None, world, 'which term: ')
            world.values['n'] = float(hit)
            self.say(f'first term with {c["where"]}')
        elif find == 'kind':
            t = [f(n) for n in ns[:8]]
            if len(t) < 3:
                raise MathError('it needs at least 3 terms')
            d = {round(b - a, 9) for a, b in zip(t, t[1:])}
            r = {round(b / a, 9) for a, b in zip(t, t[1:])} if all(t) else {0, 1}
            kind = 'arithmetic' if len(d) == 1 else 'geometric' if len(r) == 1 else 'neither'
            words = self.part['answer'].lower()
            said = 'neither' if 'neither' in words else next((k for k in ('arithmetic', 'geometric') if k in words), None)
            if said != kind:
                self.out.fail(f'the sequence is {kind}, but the key says {said or "nothing"}')
            for k, s in enumerate(self.answers, 1):
                xs, ops = chain(parse(s))
                if ops and xs[0].tag == 'atom' and xs[0].args[0] in 'dr' and kind != 'neither':
                    self.looked_at.add(k)
                    self.compare_answer(s, t[1] - t[0] if kind == 'arithmetic' else t[1] / t[0], c.get('round'), world)
            if kind != 'neither':
                world.values['d' if kind == 'arithmetic' else 'r'] = t[1] - t[0] if kind == 'arithmetic' else t[1] / t[0]
            self.say(kind)
        else:
            raise MathError('"find" should be formula, rule, terms, sum, which or kind')
        base = self.world(**world.values)
        base.sequences[name] = better
        if find == 'which':
            old = self.worlds[0]
            for k, v in old.values.items():
                base.values.setdefault(k, v)
            self.worlds, self.terms = [base], [base.copy(n=float(n)) for n in (first + 1, first + 2, first + 4)]
        elif 'n' in base.values or 'n' in self.worlds[0].values:
            self.use([base])
        else:                                                       # a line with n in it should be true for every n
            self.use([base.copy(n=float(n)) for n in (first + 1, first + 2, first + 4)
                      if better is not f or not known or n + 1 <= last] or [base])
        return self.source(*starts)

    def check_match(self, c):
        """Each equation is matched to the figure that shows it, and to no other."""
        drawn = {}
        for f in self.figures:
            if f.get('title') and len(f.get('curves', [])) == 1:
                cv = f['curves'][0]
                drawn[f['title']] = cv if isinstance(cv, str) else cv['of']
        said = dict(re.findall(r'\((\w+)\)\s*([A-Z])\b', self.part['answer']))
        for key, eq in c['equations'].items():
            if key not in said:
                self.out.fail(f'({key}) has no match in the answer')
                continue
            fits = [g for g, of in drawn.items() if plain(eq) == plain(of) or not equations.differ(chain(parse(eq)), chain(parse(of)), self.world(), self.random, graph=True)]
            if fits != [said[key]]:
                self.out.fail(f'({key}) {eq} is graph {" or ".join(fits) or "none of them"}, but the key says {said[key]}')
        self.say(f'{len(c["equations"])} graphs')
        return self.source(*c['equations'].values())

    # ---- the worked steps
    def add_let(self):
        """Adds the values in "let": one value, a list of values that should all work, or "any"."""
        let = self.part.get('let')
        if not let:
            return
        for choice in as_list(let):
            pools = {}
            for name, vals in choice.items():
                if vals == 'any':
                    pools[name] = [self.random.uniform(.4, 2.6) for _ in range(3)]
                else:
                    pools[name] = [M.value(str(v), self.worlds[0]) for v in as_list(vals)]
            made = []
            for w in self.worlds:
                for combo in itertools.product(*pools.values()):
                    made.append(w.copy(**dict(zip(pools, combo))))
            choice['_'] = made
        self.worlds = [w for choice in as_list(let) for w in choice.pop('_')]
        unique, seen = [], set()
        for w in self.worlds:
            key = (w.kind, tuple(sorted((k, repr(v)) for k, v in w.values.items())))
            if key not in seen:
                seen.add(key)
                unique.append(w)
        self.worlds = unique

    def check_steps(self):
        self.in_step = []
        for s in (spans(self.problem.get('lead')) if self.calc else []) + spans(self.part['ask']):
            self.line(s, 'ask', quiet=True)
        self.last = None
        n = 0
        for st in self.part['steps']:
            if st.get('work'):
                n += 1
            where = f'step {n}' if st.get('work') else 'note'
            covered, about_x, self.in_step, rows = set(), False, [], []
            lines = [(row, *x) for row, one in enumerate(as_list(st.get('work'))) for x in work_lines({'work': [one]})]
            for k, (self.row, math_text, is_work) in enumerate(lines):
                goes_on = k + 1 < len(lines) and lines[k + 1][1].strip()[:1] in ('=', '≈')
                got = self.line(math_text, where, work=is_work, goes_on=goes_on)
                if got is not None:
                    about_x = True
                    covered |= got
                rows.append((math_text, got if got is not None else self.gives(math_text)))
            if about_x:
                self.coverage(st, where, covered.union(*(got for _, got in rows)), [x for x in rows if x[1]])
            if self.in_step:
                self.same_region(st, where)
            for t in (st.get('why'), st.get('note'), st.get('text'), st.get('heading')):
                self.sentence(t, where + ' words')
            self.try_later()
        self.try_later(again=True)                                  # now that every letter in the key has its value
        self.leftovers()
        for k, s in enumerate(self.answers, 1):
            before = self.out.true, len(self.out.wrong)
            self.line(s, 'answer', quiet=True)
            bare = s.replace('ξ ', '')
            if k not in self.looked_at and (self.out.true, len(self.out.wrong)) == before and re.search(r'[\d=<>≤≥≈]', bare) and not self.in_problem(bare):
                self.unseen(k, bare)
        for k, w in enumerate(self.worlds):
            var = self.solved_for and self.solved_for[0]
            if w.kind == 'rejected' and k not in self.reached and any(close(w.values.get(var, math.inf), v) for v in self.thrown):
                self.out.unchecked.append(('answer', f'{var} = {nice(w.values[var])}', 'thrown out, but no line of the steps gives it'))
        for s in spans(self.part.get('watch')):
            self.line(s, 'watch', quiet=True, soft=True)

    def unseen(self, k, text):
        """A number in the answer that no check is about would look checked when it isn't."""
        if self.explains:
            self.out.unchecked.append(('answer', text, 'no check is about it'))
        else:
            self.out.fail(f'no check is about "{text}" in the answer: add one with "answer": {k}, or leave it out')

    def sentence(self, text, where):
        """The math inside a sentence. A place ("at $x = 4$") or one of two cases ("$6x = 0$ or $x = 2$") doesn't have to be true everywhere."""
        found = sentence_math(text)
        for s, place, group in found:
            before, true = list(self.out.wrong), self.out.true
            self.line(s, where, quiet=not re.search('[=<>≤≥≈]', s))
            cases = sum(g == group for _, _, g in found) > 1
            if len(self.out.wrong) == len(before):
                if cases and self.everywhere and '=' in s and not self.true_somewhere(s):
                    self.out.fail(f'{where}: "{s.strip()}" is not true for any solution')
                continue
            if place and self.is_setting(s) or cases and self.true_somewhere(s):
                self.out.wrong, self.out.true = before, true
                if place and not cases:
                    self.out.unchecked.append((where, s.strip(), 'read as a place, not as a fact'))
                else:
                    self.out.true += 1

    @staticmethod
    def is_setting(text):
        """Is it a letter and one number, like x = 4?"""
        xs, ops = chain(parse(text))
        return ops == ['='] and xs[0].tag == 'atom' and bool(letters(xs[0])) and not letters(xs[1])

    def true_somewhere(self, text):
        """Is this true for one of the values that x has in the key?"""
        try:
            xs, ops = chain(parse(text))
        except MathError:
            return False
        for w in self.worlds + [self.set_to(v) for v in self.everywhere if self.free]:
            try:
                if ops and M.holds(xs, ops, w):
                    return True
            except (Unknown, *M.UNDEFINED):
                pass
        return False

    def try_later(self, again=False):
        """Lines that had a letter with no value yet, like du = 2x dx right before "so u = x^{2}"."""
        waiting, self.later, self.late = self.later, [], True
        for args in waiting:
            self.statement(*args, again=again)
        self.late = False

    def same_region(self, st, where):
        """In an inequality problem, the lines of a step are together true for the same numbers as the inequality."""
        texts, want = [t for t, _ in self.in_step], self.region['true']
        if st.get('only'):
            self.out.unchecked += [(where, t, 'about one case only') for t in texts]
        elif set().union(*(g for _, g in self.in_step)) == want and not self.lost_line(self.in_step, want) or \
                all('≠' in t for t in texts) and set.intersection(*(g for _, g in self.in_step)) == want:
            self.out.true += len(texts)
        else:
            self.out.fail(f'{where}: "{" or ".join(texts)}" is not true for the same numbers as the inequality in the problem '
                          '(use "only" if the step is about one case)')

    def gives(self, text):
        """The solutions that a line with no x in it ends in: 180° - 30° = 150° gives θ = 150°."""
        var = self.solved_for and self.solved_for[0]
        try:
            v = M.evaluate(statements(parse(text.strip().lstrip('=≈')))[-1][0][-1], self.worlds[0]) if var else None
        except (Unknown, *M.UNDEFINED):
            return set()
        return {k for k, w in enumerate(self.worlds) if v is not None and w.kind == 'true' and close(w.values[var], v)}

    @staticmethod
    def lost_line(rows, wanted):
        """A line can be about one case when the lines next to it have the others: x = 3, then x = -2. If they don't, this is the last of them."""
        some, run = set(), None
        for text, got in rows + [(None, wanted)]:
            if got >= wanted:
                if run and some & wanted and not some >= wanted:
                    return run, some
                some, run = set(), None
            else:
                some, run = some | got, text
        return None

    @property
    def solving_for(self):
        return self.unknowns or {as_list(self.part['check'])[0].get('for', 'x')}

    def coverage(self, st, where, covered, rows):
        """In a solving problem, the lines of a step together must keep every solution."""
        true = [k for k, w in enumerate(self.worlds) if w.kind == 'true']
        if st.get('only'):
            wanted = [M.value(str(v), self.worlds[0]) for v in as_list(st['only'])]
            names = self.solving_for                                # only the letter being solved for: h = 16 is not t = 16
            values = lambda w: [w.values[n] for n in names if n in w.values] or w.values.values()
            true = [k for k in true if any(close(v, u) for v in values(self.worlds[k]) for u in wanted)]
        elif covered and all(self.worlds[k].kind == 'rejected' for k in covered):
            return                                                  # a step that tests a value and throws it out
        lost = [k for k in true if k not in covered]
        if lost and covered:
            solution = ', '.join(f'{n} = {nice(self.worlds[lost[0]].values.get(n, 0))}' for n in sorted(self.solving_for))
            fix = 'add it to "only", or fix the step' if st.get('only') else 'use "only" if the step is about one case'
            self.out.fail(f'{where}: {solution} is a solution, but no line in this step is true for it ({fix})')
        elif self.solved_for and true:
            found = self.lost_line(rows, set(true))
            if found:
                var, k = self.solved_for[0], min(set(true) - found[1])
                self.out.fail(f'{where}: "{found[0]}" leaves out the solution {var} = {nice(self.worlds[k].values[var])}, and no line next to it has it '
                              '(use "only" if the step is about one case)')

    def line(self, text, where, work=False, quiet=False, soft=False, goes_on=False):
        """Checks one piece of math in the key. For a solving problem, returns which solutions it is true for."""
        def skip(why, piece=None):
            if not quiet and not (goes_on and why == 'no equals sign') and not self.in_problem(text.strip().lstrip('=≈')):
                self.out.unchecked.append((where, piece or text.strip(), why))

        text = text.strip()
        joined = text[:1] in ('=', '≈')
        try:
            tree = parse(text[1:] if joined else text)
        except MathError as err:
            self.out.fail(f'{where}: {err}')
            return None
        parts = statements(tree)
        if joined and where.endswith('words') and not (self.last and self.is_true([self.last] + parts[0][0], [text[0]] + parts[0][1])):
            if not parts[0][1]:                                     # "the p-value is $≈ 0.05$" doesn't go on from the last line
                skip('it is unclear what this is the value of')
                return None
            joined = False
        if joined:
            if self.last is None:
                self.out.fail(f'{where}: "{text}" continues a line, but there is nothing before it')
                return None
            parts[0] = ([self.last] + parts[0][0], [text[0]] + parts[0][1])
        if work:
            self.last = parts[-1][0][-1]
        about = None
        for k, (xs, ops) in enumerate(parts):
            self.joined = joined and k == 0
            got = self.statement(xs, ops, text, where, skip, work, soft)
            if got is not None:
                about = (about or set()) | got
        return about

    def is_true(self, xs, ops):
        try:
            return all(M.holds(xs, ops, w) for w in self.worlds)
        except (Unknown, *M.UNDEFINED):
            return False

    def statement(self, xs, ops, text, where, skip, work, soft, again=False):
        def wait(why):
            """Not enough letters have values yet: try once more at the end, unless a letter was used for two things."""
            if again or any(self.guessed.get(n, 0) > 1 for x in xs for n in letters(x)):
                skip(why)
            else:
                self.later.append((xs, ops, text, where, skip, work, soft))

        if not ops:
            if work:
                skip('no equals sign')
            return None
        if ops == ['='] and not self.joined and xs[1].tag == 'atom' and letters(xs[1]) and xs[0].tag != 'atom' and not function_name(xs[0]):
            xs = xs[::-1]                                           # x^{2} + 1 = u says the same as u = x^{2} + 1
        if not again:
            xs, ops = self.split_off(xs, ops, text, where, skip, work, soft)
        if self.region and any(self.region['var'] in letters(x) for x in xs):
            if self.tries and not soft:
                self.identities(xs, ops, text, where)
            try:
                got = self.region_line(xs, ops, text, where, skip, work)
            except Unknown as err:
                skip(f'no value for {err}')
                return None
            if got is not None:
                self.in_step.append((text, got))
            return None
        if self.free and not self.region:
            self.calculus_line(xs, ops, text, where, skip, wait, work, soft)
            return None
        if self.has_value and ops == ['≠'] and xs[0].tag == 'atom' and not letters(xs[1]):
            if not self.has_value(xs[0].args[0], xs[1]):
                self.out.true += 1
            elif not soft:
                self.out.fail(f'{where}: "{text}" leaves out a number, but the expression in the problem has a value there')
            return None
        limits = any(op in '<>≤≥≠' for op in ops)
        if limits and (where == 'ask' or any(self.guessed.get(n, 0) > 1 for x in xs for n in letters(x))):
            skip('a condition, not a fact')                         # "with r > 0", "when cos θ > 1/3"
            return None
        if any(x in ('…', '?', '△', '∠', '∞') for e in xs for x in M.atoms(e)):
            skip('can\'t be worked out')
            return None
        # "m = 4" gives m a value for the lines after it
        name = show(xs[0]) if xs[0].tag in ('atom', 'sub') and letters(xs[0]) else None
        new = name and ops[0] == '=' and name not in 'ei' and not again and (name in self.guessed or all(name not in w.values for w in self.worlds))
        if new and self.late and all(name in w.values for w in self.worlds):
            new = False                                             # b = 1.015b - 250 came before the line that gives b
        if new and xs[0].tag == 'sub' and any(xs[0].args[0].args[0] in w.sequences for w in self.worlds):
            new = False
        if new:
            try:
                vals = [M.evaluate(xs[1], w) for w in self.worlds]
            except (Unknown, *M.UNDEFINED):
                vals = None
            if vals is None:
                wait(f'no value for {name}')
                return None
            changed = name in self.guessed and not all(close(w.values[name], v) for w, v in zip(self.worlds, vals))
            self.guessed[name] = self.guessed.get(name, 1) + changed
            for w, v in zip(self.worlds, vals):
                w.values[name] = v
            if len(xs) == 2:
                return None
            xs, ops = xs[1:], ops[1:]
        elif name and ops[0] == '≈' and len(xs) > 2 and all(name not in w.values for w in self.worlds):
            xs, ops = xs[1:], ops[1:]                               # θ ≈ 180° + 66.8° = 246.8°
        for k, (op, p, q) in enumerate(zip(ops, xs, xs[1:])):       # 3n^{2} - 4n - 384 = (n - 12)(3n + 32) = 0: the first part is true for every n
            if self.terms and k + 2 < len(xs) and 'n' in letters(p) & letters(q) and any(self.true_at(op, p, q, w) is False for w in self.terms):
                if not soft:
                    self.out.fail(f'{where}: "{text}" is not true' + self.sides([p, q], [op], next(w for w in self.terms if self.true_at(op, p, q, w) is False)))
                return None
        true, false, why = set(), [], None
        for k, w in enumerate(self.worlds):
            try:
                if M.holds(xs, ops, w):
                    true.add(k)
                else:
                    false.append(k)
            except Unknown as err:
                wait(f'no value for {err}')
                return None
            except M.UNDEFINED as err:
                why = str(err) or 'undefined'
        solving = any(w.kind in ('true', 'rejected') for w in self.worlds)
        var = min(self.solving_for)
        about_x = solving and any(self.solving_for & letters(x) for x in xs)
        if about_x:
            if not true and false:
                if where != 'ask' and not soft:
                    v = self.outside(xs, ops) if self.outside else None
                    self.out.fail(f'{where}: "{text}" is not true for any solution' + (
                        f' in the interval ({var} = {nice(v)} is outside it: if the key throws it out, add "rejected": "{nice(v)}")' if v is not None else ''))
            elif not true:
                skip(why or 'undefined')
            else:
                stray = self.stray(xs, ops) if work else None
                if stray is not None:
                    self.out.fail(f'{where}: "{text}" is also true for {var} = {nice(stray)}, which is no solution of the problem '
                                  f'(if the key throws it out, add "rejected": "{nice(stray)}")')
                self.out.true += stray is None
                self.reached |= true
            return true
        if false and any(self.true_at(op, p, q, w) for w in self.options for op, p, q in zip(ops[:1], xs, xs[1:])) and len(xs) == 2:
            true, false = {0}, []
        if false and self.about_another(xs, ops):
            true, false = {0}, []
        if false and not soft:
            w = self.worlds[false[0]]
            self.out.fail(f'{where}: "{text}" is not true' + self.sides(xs, ops, w))
        elif true and not false:
            self.out.true += 1
        elif not true and not false:
            skip(why or 'undefined')
        return None

    def about_another(self, xs, ops):
        """In "find the line through (2, 1) parallel to y = 3x - 4", a line of the key can be about y = 3x - 4 too, also written as y + 4 = 3x."""
        printed = [ys for s in self.given_text for ys, ops2 in statements(parse(s)) if ops2 == ['=']]
        heads = [show(ys[0]) for ys in printed if ys[0].tag == 'atom' and letters(ys[1])]
        names = {self.curve} | {n for n in heads if heads.count(n) > 1}                    # the y of the answer, or of two curves in the problem
        if ops != ['='] or not any(names & letters(x) for x in xs):
            return False
        for ys in printed:
            if any(names & letters(y) for y in ys):
                try:
                    if not equations.differ((ys, ['=']), (xs, ops), self.world(), self.random):
                        return True
                except (Unknown, *M.UNDEFINED):
                    pass
        return False

    def split_off(self, xs, ops, text, where, skip, work, soft):
        """z = (x - μ)/σ = (85 - 70)/10 = 1.5 before x, μ and σ have a value: the formula waits for them, and the rest is checked now."""
        def known(x):
            try:
                for w in self.worlds:
                    M.evaluate(x, w if 'C' in w.values or not self.free else w.copy(C=1.37))
            except Unknown:
                return False
            except M.UNDEFINED:
                pass
            return True
        new = xs[0].tag in ('atom', 'sub') and letters(xs[0]) or function_name(xs[0])
        keep = [k for k, x in enumerate(xs) if not k and new or known(x)]
        if len(xs) < 3 or len(keep) in (0, 1, len(xs)) or not set(ops) <= {'=', '≈'}:
            return xs, ops
        for k in sorted(set(range(len(xs))) - set(keep)):
            j = next((j for j in keep if j > k), keep[-1])
            a, b = min(j, k), max(j, k)
            op = '≈' if '≈' in ops[a:b] else '='
            piece = f'{show(xs[a])} {op} {show(xs[b])}'
            self.later.append(([xs[a], xs[b]], [op], text, where, lambda why, what=None, piece=piece: skip(why, piece), work, soft))
        return [xs[k] for k in keep], ['≈' if '≈' in ops[a:b] else '=' for a, b in zip(keep, keep[1:])]

    @staticmethod
    def true_chain(xs, ops, w):
        try:
            return M.holds(xs, ops, w)
        except (Unknown, *M.UNDEFINED):
            return False

    @staticmethod
    def true_at(op, p, q, w):
        """Is p = q true in this world? None when that can't be said."""
        try:
            return M.holds([p, q], [op], w)
        except (Unknown, *M.UNDEFINED):
            return None

    def sides(self, xs, ops, w):
        try:
            for op, p, q in zip(ops, xs, xs[1:]):
                if not M.holds([p, q], [op], w):
                    used = {n: w.values[n] for x in (p, q) for n in letters(x) if n in w.values}
                    at = ' when ' + ', '.join(f'{n} = {nice(v)}' for n, v in sorted(used.items())) if used else ''
                    return f' ({nice(M.evaluate(p, w))} and {nice(M.evaluate(q, w))}{at})'
        except (Unknown, *M.UNDEFINED):
            pass
        return ''


# ---------------------------------------------------------------- factoring, sequences and curves
def leftover_factor(p):
    """A way to factor this polynomial more, in words, or None."""
    terms = list(p.items())
    if all(c.denominator == 1 for _, c in terms):
        g = 0
        for _, c in terms:
            g = math.gcd(g, int(c))
        if g > 1:
            return f'{g} divides every term'
    shared = set.intersection(*({n for n, _ in m} for m, _ in terms))
    if shared:
        return f'{sorted(shared)[0]} is in every term'
    if len(terms) == 2:
        (m1, c1), (m2, c2) = terms

        def is_power(m, c, k):
            root = lambda n: round(n ** (1 / k)) ** k == n
            return all(e % k == 0 for _, e in m) and root(abs(c.numerator)) and root(c.denominator)
        if c1 * c2 < 0 and is_power(m1, c1, 2) and is_power(m2, c2, 2):
            return 'it is a difference of squares'
        if is_power(m1, c1, 3) and is_power(m2, c2, 3):
            return 'it is a sum or difference of cubes'
    names = {n for m, _ in terms for n, _ in m}
    if len(names) == 1:
        degree = max((k for m, _ in terms for _, k in m), default=0)
        co = {(m[0][1] if m else 0): c for m, c in terms}
        if degree < 2 or any(c.denominator != 1 for c in co.values()) or 0 not in co:
            return None
        lead, tail = abs(int(co[degree])), abs(int(co[0]))
        if max(lead, tail) > 10 ** 7:
            return None
        divisors = lambda n: [d for d in range(1, int(n ** .5) + 1) if n % d == 0] + [n // d for d in range(1, int(n ** .5) + 1) if n % d == 0]
        for a, b in itertools.product(divisors(tail), divisors(lead)):
            for r in (Fraction(a, b), Fraction(-a, b)):
                if sum(c * r ** k for k, c in co.items()) == 0:
                    return f'it is 0 at {sorted(names)[0]} = {r}'
    if len(names) == 2 and len(terms) == 3:                          # x^2 + 5xy + 6y^2 factors if x^2 + 5x + 6 does
        x, y = sorted(names)
        one = {}
        for m, c in terms:
            k = dict(m).get(x, 0)
            one[((x, k),) if k else ()] = one.get(((x, k),) if k else (), 0) + c
        total = {sum(k for _, k in m) for m, _ in terms}
        if len(total) == 1 and len(one) == 3:
            return leftover_factor(one) and f'it factors like {" + ".join(str(c) + (f"{x}^{m[0][1]}" if m else "") for m, c in one.items())}'
    return None


def continue_pattern(f, first, last):
    """The listed terms carried on, if they are arithmetic, geometric (at least 3 terms) or quadratic (at least 4), else None."""
    t = [f(n) for n in range(first, last + 1)]
    if len(t) < 3:
        return None
    if all(close(b - a, t[1] - t[0]) for a, b in zip(t, t[1:])):
        return lambda n: t[0] + (n - first) * (t[1] - t[0])
    if all(t) and all(close(b / a, t[1] / t[0]) for a, b in zip(t, t[1:])):
        return lambda n: t[0] * (t[1] / t[0]) ** (n - first)
    d = [b - a for a, b in zip(t, t[1:])]
    if len(t) >= 4 and all(close(b - a, d[1] - d[0]) for a, b in zip(d, d[1:])):
        return lambda n: t[0] + (n - first) * d[0] + (n - first) * (n - first - 1) / 2 * (d[1] - d[0])
    return None


def is_sum_of_two(p):
    """x^2 + 4y^4: two terms with the same sign whose powers share nothing bigger than 2. These never factor more."""
    (m1, c1), (m2, c2) = list(p.items())[:2]
    powers = [k for m in (m1, m2) for _, k in m]
    return len(p) == 2 and c1 * c2 > 0 and math.gcd(powers[0], powers[-1]) <= 2


def make_sequence(given, world):
    """(name, function from n to the nth term, first n, how many terms are known or None)"""
    if given.get('terms'):
        vals = [M.value(str(t).strip('$'), world) for t in given['terms']]
        first = given.get('first', 1)

        def listed(n):
            if not first <= n < first + len(vals):
                raise Unknown(f'term {n}')
            return vals[n - first]
        return given.get('name', 't'), listed, first, len(vals)
    text = given.get('formula') or given.get('rule')
    if not text:
        raise KeyError('terms, rule or formula')
    xs, ops = chain(parse(text))
    if ops[:1] != ['='] or xs[0].tag != 'sub':
        raise MathError(f'write "{text}" like t_{{n}} = ...')
    name, index, body = xs[0].args[0].args[0], xs[0].args[1], xs[1]
    n_name = next(iter(letters(index)), 'n')
    if given.get('formula'):
        return name, lambda n: M.evaluate(body, world.copy(**{n_name: float(n)})), given.get('first', 1), None
    shift = int(M.evaluate(index, World({n_name: 0.0})))
    known = {}
    for s in as_list(given.get('start')):
        sx, so = chain(parse(s))
        if so[:1] != ['='] or sx[0].tag != 'sub':
            raise MathError(f'write the start like {name}_{{1}} = 5, not "{s}"')
        known[int(M.evaluate(sx[0].args[1], World()))] = M.evaluate(sx[1], world)
    if not known:
        raise MathError('the rule needs a starting term')

    def earlier(j, k):
        if j >= k:
            raise MathError(f'the rule for term {k} uses term {j}, which isn\'t known yet')
        return known[j] if j in known else term(j)

    def term(n):
        if n < min(known):
            raise Unknown(f'term {n}')
        for k in range(min(known), n + 1):
            if k not in known:
                w = world.copy(**{n_name: float(k - shift)})
                w.sequences[name] = lambda j, k=k: earlier(j, k)
                known[k] = M.evaluate(body, w)
        return known[n]
    return name, term, min(known), None


# ---------------------------------------------------------------- the whole test
def check_test(test, avoid=()):
    validate(test)
    report = Report(test['title'])
    degrees = test.get('angles', 'degrees') == 'degrees'
    parts_for = {(m['id'], key): [] for m in test.get('misses', []) for key in ('aims', 'contrast')}
    asked = {}
    for n, problem in enumerate(test['problems'], 1):
        for what in unfinished(problem.get('lead'), problem.get('figure'), problem['parts']):
            report.wrong.append(f'problem {n} asks for a {what}, but no step in the key shows it finished: add a "figure" to a step')
        for k, part in enumerate(problem['parts']):
            name = label(n, k, len(problem['parts']))
            report.parts.append(PartCheck(name, part, problem, degrees).run())
            for key in ('aims', 'contrast'):
                for a in as_list(part.get(key)):
                    parts_for[a, key].append(name)
            for what in unfinished(part['ask'], part.get('figure'), [part]):
                report.wrong.append(f'{name} asks for a {what}, but no step in the key shows it finished: add a "figure" to a step')
            for s in spans(part['ask']) + spans(problem.get('lead')):
                try:
                    asked.setdefault(plain(s), name)
                except MathError:
                    pass
    for m in test.get('misses', []):
        aims = parts_for[m['id'], 'aims']
        report.misses.append({**{k: m.get(k) for k in ('id', 'what', 'source', 'original', 'wrote', 'right')}, 'parts': aims, 'contrast': parts_for[m['id'], 'contrast']})
        check_right(m, report, degrees)
        if not aims:
            report.wrong.append(f'nothing in the test practices "{m["what"]}"')
        elif len(aims) == 1:
            report.notes.append(f'only {aims[0]} practices "{m["what"]}": two or more is better')
    old = [(s, 'the graded work') for m in test.get('misses', []) for s in spans(m.get('original'))]
    old += [(s, 'an older test') for text in list(test.get('avoid', [])) + list(avoid) for s in spans(text)]
    for s, where in old:
        try:
            key = plain(s)
        except MathError:
            continue
        if len(key.split()) >= 6 and key in asked:
            report.wrong.append(f'{asked[key]} reuses "{s}" from {where}: change the numbers')
    same_answers(test, report)
    bare = [f'{label(n, k, len(p["parts"]))} step {i}' for n, p in enumerate(test['problems'], 1) for k, part in enumerate(p['parts'])
            for i, s in enumerate([s for s in part['steps'] if s.get('work')], 1) if not s.get('why')]
    if bare:
        report.notes.append(f'no "why" in {named(bare)}')
    if any(p.get('note') for p in test['problems']):
        report.notes.append('the short rules at the top of each key section ("note") are not checked by the script')
    return report


def check_right(miss, report, degrees):
    """The key prints the right answer to the problem that was missed, so it gets checked like any other answer."""
    source = miss.get('source') or f'the problem behind "{miss["what"]}"'
    if miss.get('wrote') and not miss.get('right'):
        report.wrong.append(f'the key shows what was written in {source}, but not the right answer: add "right"')
    elif miss.get('right') and not miss.get('check'):
        report.notes.append(f'the right answer to {source} was not checked: add a "check" to the miss, or work it twice')
    elif miss.get('right'):
        checks = [dict(c) for c in as_list(miss['check'])]
        if len(checks) == 1 and 'answer' not in checks[0] and checks[0]['type'] in ('value', 'stats', 'probability', 'find', 'derivative', 'integral', 'equal', 'rates'):
            count = len(as_list(checks[0].get('find'))) or 1        # the answer comes first, and math after it explains it
            checks[0]['answer'] = list(range(1, min(count, len(spans(miss['right']))) + 1))
        part = {'ask': miss.get('original') or '', 'answer': miss['right'], 'steps': [], 'check': checks}
        one = PartCheck(source, part, {}, degrees)
        one.explains = True
        out = one.run()
        report.wrong += [f'the right answer to {source}: {w}' for w in out.wrong]
        if out.unchecked:
            report.notes.append(f'in the right answer to {source}, check {named([math for _, math, _ in out.unchecked])} by hand')


def same_answers(test, report):
    """Two answers in a row that are the same make a student doubt a right answer, or guess the next one."""
    last = None
    for n, problem in enumerate(test['problems'], 1):
        for k, part in enumerate(problem['parts']):
            try:
                now = [plain(s) for s in spans(part['answer'])]
            except MathError:
                now = []
            name = label(n, k, len(problem['parts']))
            if now and last and now == last[1]:
                report.notes.append(f'{last[0]} and {name} have the same answer: change the numbers in one, unless that is the point')
            last = name, now


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except UnicodeDecodeError:
        raise BadTest(f'{path} is not saved as UTF-8 text')
    except json.JSONDecodeError as err:
        raise BadTest(f'{path} is not valid JSON: line {err.lineno}, {err.msg}')


def math_in(test):
    """All the problem text of a test, for --avoid."""
    return [t for p in test.get('problems', []) for t in [p.get('lead') or ''] + [part.get('ask', '') for part in p.get('parts', [])]]


def print_math():
    """Windows and some servers can't print √ or ≤ unless they are told to."""
    for out in (sys.stdout, sys.stderr):
        if hasattr(out, 'reconfigure'):
            out.reconfigure(encoding='utf-8')


def main():
    print_math()
    ap = argparse.ArgumentParser(description='Checks a practice test and its answer key.')
    ap.add_argument('test', help='the test.json file')
    ap.add_argument('--avoid', nargs='*', default=[], metavar='OLD', help='older test.json files whose problems must not repeat')
    ap.add_argument('--json', metavar='FILE', help='also save the result as JSON')
    args = ap.parse_args()
    try:
        report = check_test(load(args.test), [t for old in args.avoid for t in math_in(load(old))])
    except (BadTest, OSError) as err:
        print(f'The test could not be checked: {err}')
        return 2
    print(report.text())
    if args.json:
        Path(args.json).write_text(json.dumps(report.as_dict(), indent=2, ensure_ascii=False), encoding='utf-8')
    return 0 if report.ok else 1


if __name__ == '__main__':
    sys.exit(main())
