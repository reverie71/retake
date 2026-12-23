#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["reportlab<5"]
# ///
"""Makes two PDFs from test.json: the practice test, and its answer key with worked steps.

    python3 build.py test.json [--out FOLDER] [--draft]

It runs the checker first and stops if something in the key is wrong. --draft makes the PDFs anyway and marks them as a draft.
Needs reportlab 4. Version 5 does not run on Python 3.9, which many Macs have.
"""
import argparse
import io
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from reportlab.platypus import Flowable, KeepTogether, SimpleDocTemplate, Spacer, Table, TableStyle
except ImportError as problem:
    missing = getattr(problem, 'name', None) == 'reportlab'
    print('reportlab is missing.' if missing else f'reportlab is installed, but this Python cannot use it: {str(problem).splitlines()[0]}', flush=True)
    start, folder, python = 'python3', '~/.cache/retake', '~/.cache/retake/bin/python'
    if sys.platform == 'win32':                                     # PowerShell may not know ~, and a user's folder can have a space in it
        start, folder = 'python', (Path.home() / '.cache/retake').as_posix()
        folder, python = [f'"{x}"' if ' ' in x else x for x in (folder, folder + '/Scripts/python')]
    sys.exit(f'The PDFs need it. Install it with these two lines, then run this file with {python}\n'
             f'  {start} -m venv {folder}\n  {python} -m pip install "reportlab<5"')

from reportlab.lib import colors
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus.doctemplate import LayoutError

import check as C
import figures
import typeset
from mathread import MathError
from typeset import BLUE, GRAY, GREEN, INK, LINE, RUST, Text, line_up, style

WIDTH, INDENT, GUTTER = 492, 26, 26
COLUMN = (WIDTH - GUTTER) / 2                                       # the key has two columns
WHY = colors.HexColor('#434d58')                                    # the reasons do the teaching, so they are easy to read
LOOK = {
    'title': style('Sans-Bold', 19, 24), 'problem': style('Sans-Bold', 12.5, 16), 'subtitle': style('Sans', 9.5, 13, GRAY), 'body': style('Body', 11.2, 15.5),
    'label': style('Sans-Bold', 9.8, 15.5, BLUE), 'number': style('Sans-Bold', 8.2, 15.5, GRAY), 'work': style('Body', 11, 15.5),
    'rule': style('Body', 10.8, 14.5, BLUE), 'why': style('Sans', 8.8, 12.6, WHY), 'answer': style('Body-Bold', 11.4, 15.5, GREEN), 'watch': style('Sans', 8.8, 12.6, RUST),
    'heading': style('Sans-Bold', 8.6, 12, BLUE), 'mistake': style('Sans', 9.2, 13.4), 'foot': style('Sans', 8.8, 12.6, WHY),
    'quick': style('Body', 10.4, 14), 'score': style('Sans', 8.4, 14, GRAY),
}


def T(text, look, size=None):
    return Text(text, LOOK[look], size)


def beside(left, right, gap=0, width=WIDTH, first=INDENT):
    top = right[0] if isinstance(right, list) else right
    if isinstance(left, Text) and isinstance(top, Text):
        line_up([(left, first), (top, width - first)])
    t = Table([[left, right]], colWidths=[first, width - first], hAlign='LEFT')
    t.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                           ('RIGHTPADDING', (0, 0), (-1, -1), 0), ('TOPPADDING', (0, 0), (-1, -1), 0),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), gap)]))
    return t


class Heading(Flowable):
    """The problem number in a circle, its title, and a thin line."""

    def __init__(self, number, title):
        Flowable.__init__(self)
        self.number, self.title, self.width, self.height = str(number), T(title, 'problem'), WIDTH, 26

    def wrap(self, *_):
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.setFillColor(BLUE)
        c.circle(11, 13, 10.5, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont('Sans-Bold', 11 if len(self.number) < 2 else 9.5)
        c.drawCentredString(11, 9.2, self.number)
        c.setStrokeColor(LINE)
        c.setLineWidth(.9)
        c.line(0, 0, self.width, 0)
        c.translate(29, 8.8)
        by = min(1, (WIDTH - 29) / self.title.natural_width())      # a long title is a bit smaller
        c.scale(by, by)
        self.title.on_one_line(c, 0, 0)


class NameLine(Flowable):
    """Name ______   Score ___ / 36"""

    def __init__(self, total):
        Flowable.__init__(self)
        self.total, self.width, self.height = f'/ {total}', WIDTH, 24

    def wrap(self, *_):
        return self.width, self.height

    def draw(self):
        c, end = self.canv, WIDTH - stringWidth(self.total, 'Sans', 9.8)
        c.setFillColor(INK)
        c.setFont('Sans', 9.8)
        c.drawString(0, 6, 'Name')
        c.drawString(end - 78, 6, 'Score')
        c.drawString(end, 6, self.total)
        c.setStrokeColor(GRAY)
        c.setLineWidth(.6)
        c.line(34, 4, end - 100, 4)
        c.line(end - 46, 4, end - 5, 4)


class Mark(Flowable):
    """Nothing on the page. It notes which page a part landed on, and how far down."""

    def __init__(self, name, pages):
        Flowable.__init__(self)
        self.name, self.pages, self.width, self.height = name, pages, 0, 0

    def wrap(self, *_):
        return 0, 0

    def draw(self):
        self.pages.append((self.canv.getPageNumber(), self.name, self.canv.absolutePosition(0, 0)[1]))


SMALL = []                                                          # the kinds of figures that were made a lot smaller


class Smaller(Flowable):
    """A figure drawn a bit smaller, to fit in its place."""

    def __init__(self, figure, width, kind):
        Flowable.__init__(self)
        w, h = figure.wrap(WIDTH, 5000)[:2]
        self.figure, self.by, self.kind = figure, min(1, width / w), kind
        self.width, self.height = w * self.by, h * self.by

    def wrap(self, *_):
        return self.width, self.height

    def draw(self):
        if self.by < .72 and self.kind not in SMALL:
            SMALL.append(self.kind)
        self.canv.scale(self.by, self.by)
        self.figure.wrapOn(self.canv, WIDTH, 5000)
        self.figure.drawOn(self.canv, 0, 0)


def fitted(f, degrees, width=WIDTH):
    """A figure, made smaller when it is too wide for its place."""
    made = figures.make(f, degrees, width)
    return Smaller(made, width, f['type']) if made.wrap(width, 5000)[0] > width else made


# ---------------------------------------------------------------- the test: its title, a line for the name and score, and the problems
def test_story(test, degrees, pages):
    story = [T(test['title'], 'title')] + ([T(test['subtitle'], 'subtitle')] if test.get('subtitle') else []) + [Spacer(1, 4), NameLine(C.total(test)), Spacer(1, 12)]
    for n, p in enumerate(test['problems'], 1):
        parts, cols = p['parts'], max(1, int(p.get('columns', 1)))
        one = len(parts) == 1
        head = []
        if p.get('lead'):
            head = [T(f'**{n}.** ' + p['lead'], 'body'), Spacer(1, 5)]
        if p.get('figure'):
            head += ([] if head else [T(f'**{n}.**', 'body')]) + [fitted(p['figure'], degrees), Spacer(1, 7)]
        cells = []
        for k, part in enumerate(parts):
            name = '' if one else f'**({chr(97 + k)})** '
            if not head and k == 0:
                name = f'**{n}.** ' + name
            cell = [T(f'{name}{part["ask"]} (' + C.worth(part).replace(' ', '\xa0') + ')', 'body')]
            if part.get('figure'):
                cell += [Spacer(1, 5), fitted(part['figure'], degrees, WIDTH / cols - 10)]
            cells.append(cell + [Spacer(1, part.get('room', 60)), Mark(C.label(n, k, len(parts)), pages)])
        if cols == 1:
            rows = [KeepTogether(c) for c in cells]
        else:
            rows = []
            for i in range(0, len(cells), cols):
                row = cells[i:i + cols]
                wide = [WIDTH / cols] * (len(row) - 1) + [WIDTH / cols * (cols - len(row) + 1)]      # the last part gets the rest of the line
                line_up([(c[0], w - 10) for c, w in zip(row, wide)])
                t = Table([row], colWidths=wide, hAlign='LEFT')
                t.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                                       ('RIGHTPADDING', (0, 0), (-1, -1), 10), ('TOPPADDING', (0, 0), (-1, -1), 0),
                                       ('BOTTOMPADDING', (0, 0), (-1, -1), 0)]))
                rows.append(t)
        if head:                                                    # the lead stays on the page with the first row of parts
            first = cells[0] if cols == 1 else [rows[0]]
            rows = [KeepTogether(head + first)] + rows[1:]
        story += rows + [Spacer(1, 8)]
    return story


PAGE = 680                                                          # the height of a page


class Columns(Flowable):
    """Pieces that fill one column after the other, under a head as wide as the page. A piece never breaks. (pieces: flowables, does a new part start here?)"""

    def __init__(self, head, pieces, cols):
        Flowable.__init__(self)
        self.head, self.pieces, self.cols, self.wide = head, pieces, cols, COLUMN if cols == 2 else WIDTH

    @staticmethod
    def high(items, width):
        return sum(x.wrap(width, 5000)[1] for x in items)

    def measure(self):
        return self.high(self.head, WIDTH), [self.high(x, self.wide) for x, _ in self.pieces]

    def halves(self, tall, room):
        """Where the second column starts: as even as possible, and at a new part when that costs little."""
        if self.cols == 1:
            return len(tall), sum(tall)
        options = [(max(sum(tall[:k]), sum(tall[k:])), k) for k in range(1, len(tall) + 1)]
        best = min(options)
        new = min((o for o in options if o[1] == len(tall) or self.pieces[o[1]][1]), default=best)
        high, k = new if new[0] <= min(room, best[0] + 80) else best
        return k, high

    def wrap(self, width, height):
        top, tall = self.measure()
        self.k, high = self.halves(tall, height - top)
        self.width, self.height = WIDTH, top + high
        return self.width, self.height

    def split(self, width, height):
        top, tall = self.measure()
        room, at, ends = height - top - 1, 0, []
        for _ in range(self.cols):
            end, used = at, 0
            while end < len(tall) and used + tall[end] <= room:
                used += tall[end]
                end += 1
            back = next((k for k in range(end, at, -1) if k == len(tall) or self.pieces[k][1]), at)
            if back > at and sum(tall[back:end]) < 70:              # end the column with a whole part, if only a little room is lost
                end = back
            ends.append(end)
            at = end
        first = next((k for k in range(1, len(tall)) if self.pieces[k][1]), len(tall))      # where the second part starts
        if height < PAGE and (self.pieces[0][1] and ends[-1] < min(first, 2) or not ends[0]):
            return []                                               # start on the next page
        if not ends[0]:                                             # too tall even for a page of its own
            if self.head:
                return [Filled(self.head, [], self.cols, [0]), Columns([], self.pieces, self.cols)]
            items, new = self.pieces[0]
            return [Columns([], [([x], new and not k) for k, x in enumerate(items)] + self.pieces[1:], self.cols)] if items[1:] else []
        return [Filled(self.head, self.pieces, self.cols, ends), Columns([], self.pieces[at:], self.cols)]

    def ends(self):
        return [self.k, len(self.pieces)][-self.cols:]

    def draw(self):
        y = self.height
        for x in self.head:
            y -= x.wrap(WIDTH, 5000)[1]
            x.drawOn(self.canv, 0, y)
        at = 0
        for col, end in enumerate(self.ends()):
            down = y
            for items, _ in self.pieces[at:end]:
                for x in items:
                    down -= x.wrapOn(self.canv, self.wide, 5000)[1]
                    x.drawOn(self.canv, col * (COLUMN + GUTTER), down)
            at = end


class Filled(Columns):
    """The columns of one page, when the rest goes on to the next page."""

    def __init__(self, head, pieces, cols, stops):
        Columns.__init__(self, head, pieces[:stops[-1]], cols)
        self.stops = stops

    def wrap(self, width, height):
        top, tall = self.measure()
        starts = [0] + self.stops[:-1]
        self.width, self.height = WIDTH, top + max(sum(tall[a:b]) for a, b in zip(starts, self.stops))
        return self.width, self.height

    def split(self, width, height):
        return []

    def ends(self):
        return self.stops


# ---------------------------------------------------------------- the key: the reason sits right under each line of work
RELATION = re.compile(r' (?=[=≈] )')


def broken(line, width):
    """A chain like a = b = c that is too wide for its column goes on under itself, starting with the = sign."""
    whole = T('$' + line + '$', 'work')
    if whole.natural_width() <= width:
        return [whole]
    pieces = ['']
    for x in RELATION.split(line):
        if pieces[-1] and any(pieces[-1].count(a) != pieces[-1].count(b) for a, b in ('()', '{}', '⟨⟩', '[]')):
            pieces[-1] += ' ' + x                                   # this = is inside brackets
        else:
            pieces.append(x)
    out = pieces[1:2]
    for x in pieces[2:]:
        if T(f'${out[-1]} {x}$', 'work').natural_width() <= width:
            out[-1] += ' ' + x
        else:
            out.append(x)
    return [T(f'${x}$', 'work') for x in out]


def work(step, width):
    out = []
    for line in C.as_list(step['work']):
        if line.startswith('~'):
            out.append(T(line[1:].strip(), 'work'))
        elif '$' in line.replace('\\$', ''):
            out.append(T(line, 'work'))
        else:
            out += broken(line, width)
    return out


def key_part(name, part, degrees, width):
    """One part, as pieces for a column. None when something in it is too wide for the column."""
    room, texts = width - INDENT, []

    def text(words, look):
        texts.append(T(words, look))
        return texts[-1]

    def figure(f):
        made = fitted(f, degrees, room)
        fits.append(not isinstance(made, Smaller) or made.by > .72)
        return made

    fits = []
    top = [text(part['ask'], 'body')]
    if part.get('figure') and (not C.blank(part['figure']) or C.unfinished('', part['figure'], [part])):      # no empty grid when the finished one follows
        top += [Spacer(1, 4), figure(part['figure'])]
    pieces, n = [[beside(T(name, 'label'), top, gap=5, width=width)]], 0
    for st in part['steps']:
        rows = []
        if st.get('heading'):
            rows.append(beside('', text(st['heading'], 'heading'), 3, width))
        if st.get('work'):
            n += 1
            lines = work(st, room)
            texts += lines
            rows.append(beside(T(f'{n}.', 'number'), lines + ([text(st['why'], 'why')] if st.get('why') else []), 4, width))
        if st.get('note'):
            rows.append(beside('', text(st['note'], 'why'), 4, width))
        if st.get('figure'):
            cell = [figure(st['figure'])]
            rows.append(beside('', cell + ([Spacer(1, 2), text(st['text'], 'why')] if st.get('text') else []), 6, width))
        pieces.append(rows)
    end = [beside('', text('Answer:  ' + part['answer'], 'answer'), 1, width)]
    if part.get('watch'):
        end.append(beside('', text('**Watch out:** ' + part['watch'], 'watch'), width=width))
    pieces[0:2] = [pieces[0] + pieces[1]]                           # the question stays with its first step, and the answer with the last one
    pieces[-1] += end + [Spacer(1, 11)]
    if width < WIDTH and not (all(fits) and all(t['w'] <= room for x in texts for t in x.tokens)):
        return None
    return [(x, k == 0) for k, x in enumerate(pieces)]


def quick_answers(test):
    """Every answer on a few lines, with a blank for the points, to mark the test with."""
    parts = [(C.label(n, k, len(p['parts'])), part) for n, p in enumerate(test['problems'], 1) for k, part in enumerate(p['parts'])]
    names, texts = [T(name, 'label') for name, _ in parts], [T(part['answer'], 'quick') for _, part in parts]
    points = [T(f'___ / {C.points(part)}', 'score') for _, part in parts]
    score = 38
    room = COLUMN - INDENT - score
    cols = 2 if all(t['w'] <= room for x in texts for t in x.tokens) and sum(x.natural_width() > room for x in texts) <= len(texts) / 3 else 1
    room += (2 - cols) * (WIDTH - COLUMN)
    rows = []
    for name, text, worth in zip(names, texts, points):
        line_up([(name, INDENT), (worth, score), (text, room)])
        row = Table([[name, worth, text]], colWidths=[INDENT, score, room], hAlign='LEFT')
        row.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                                 ('TOPPADDING', (0, 0), (-1, -1), 0), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]))
        rows.append(([row], False))
    return [Columns([Heading('✓', f'Quick answers ({C.total(test)} points)'), Spacer(1, 6)], rows, cols)]


def key_story(test, degrees, report):
    story = [T(test['title'] + ': Answer Key', 'title'), Spacer(1, 8)] + quick_answers(test) + [Spacer(1, 10)] + about_misses(report)
    for n, p in enumerate(test['problems'], 1):
        head = [Heading(n, p.get('title') or f'Problem {n}'), Spacer(1, 6)]
        for text, look in [(p.get('lead'), 'body')] + [(t, 'rule') for t in C.as_list(p.get('note'))]:
            if text:
                head += [T(text, look), Spacer(1, 3)]
        head.append(Spacer(1, 5))
        if p.get('figure') and (not C.blank(p['figure']) or C.unfinished('', p['figure'], p['parts'])):
            head += [fitted(p['figure'], degrees), Spacer(1, 8)]
        groups = []                                                 # parts that fit in a column share two columns, and a wide one gets the page
        for k, part in enumerate(p['parts']):
            name = C.label(n, k, len(p['parts']))
            pieces, cols = key_part(name, part, degrees, COLUMN), 2
            if pieces is None:
                pieces, cols = key_part(name, part, degrees, WIDTH), 1
            if groups and groups[-1][0] == cols:
                groups[-1][1].extend(pieces)
            else:
                groups.append((cols, pieces))
        story += [Columns([] if i else head, pieces, cols) for i, (cols, pieces) in enumerate(groups)]
    return story + [T(line, 'foot') for line in not_checked(report)]


def about_misses(report):
    """Each mistake with the right answer, and the parts that practice it."""
    blocks = []
    for m in report.misses:
        out = [T(f'**{m["what"]}**', 'mistake')]
        where = f'{m["source"]}: ' if m['source'] else ''
        if m['original'] or where and m['wrote']:
            out.append(T(where + (m['original'] or ''), 'foot'))
        if m['wrote']:
            out.append(T(f'You wrote: {m["wrote"]}', 'foot'))
        if m['right']:
            out.append(T(f'**Right answer:** {m["right"]}', 'foot'))
        where = C.practiced(m)
        out.append(T(f'Practiced in {where}' + '.' * (where[-1:] != '?'), 'foot'))
        blocks.append(out)
    if not blocks:
        return []
    graded = any(m['wrote'] or m['original'] for m in report.misses)
    head = [Heading('✓', 'What you missed, and where to practice it' if graded else 'What this test practices'), Spacer(1, 7)]
    narrow = all(t['w'] <= COLUMN for b in blocks for x in b for t in x.tokens)
    return [Columns(head, [(b + [Spacer(1, 9)], True) for b in blocks], 2 if narrow and blocks[1:] else 1), Spacer(1, 4)]


def not_checked(report):
    """What a student should know when an answer doesn't match the key. Nothing, when the script worked out every answer from the problem."""
    names = lambda level: [p.name for p in report.parts if p.level == level]
    none, setup, out = names(C.NOT_CHECKED), names(C.FROM_SETUP), []
    if none:
        out.append(f'No script could check {C.named(none)}. If your answer is different there, ask someone who knows.')
    if setup:
        where = 'a word problem' if len(setup) > 5 else C.named(setup).replace(' and ', ' or ')
        out.append(f'If your answer is different in {where}, first compare how you turned the words into math. No script can check that step.')
    return [' '.join(out)] if out else []


# ---------------------------------------------------------------- files
def try_figures(test, degrees):
    """Draws each figure on a page that nobody sees, so that a wrong value in one gets a message that says where it is."""
    places = [(f'problem {n}', p) for n, p in enumerate(test['problems'], 1)]
    for n, p in enumerate(test['problems'], 1):
        for k, part in enumerate(p['parts']):
            name = C.label(n, k, len(p['parts']))
            places += [(name, part)] + [(f'{name}, step {i}', s) for i, s in enumerate(part['steps'], 1)]
    for where, f in [(where, thing['figure']) for where, thing in places if thing.get('figure')]:
        try:
            made = fitted(f, degrees)
            high = made.wrapOn(Canvas(io.BytesIO()), WIDTH, 5000)[1]
            made.drawOn(Canvas(io.BytesIO()), 0, 0)
        except MathError as err:
            raise C.BadTest(f'{where}: the {f["type"]} figure can\'t be drawn: {err}')
        except Exception as err:                                    # a number, a list or a word that isn't right in its place
            raise C.BadTest(f'{where}: the {f["type"]} figure can\'t be drawn, because a value in it has the wrong form ({err or type(err).__name__}). See its example in test-format.md')
        if high > PAGE - 80:
            raise C.BadTest(f'{where}: the {f["type"]} figure is {high:.0f} points high, and a page holds {PAGE}. Make it smaller')


def write(path, title, story, draft):
    def page(c, doc):
        c.saveState()
        c.setFont('Sans', 8)
        c.setFillColor(GRAY)
        c.drawCentredString(306, 30, str(doc.page))
        if draft:
            c.setFillColor(RUST)
            c.setFont('Sans-Bold', 8)
            c.drawCentredString(306, 764, 'DRAFT: this key has mistakes that still need fixing')
        c.restoreState()
    doc = SimpleDocTemplate(str(path), pagesize=(612, 792), leftMargin=54, rightMargin=54, topMargin=50, bottomMargin=50,
                            title=title, author='Retake', invariant=1)
    try:
        doc.build(story, onFirstPage=page, onLaterPages=page)
    except LayoutError:
        raise C.BadTest(f'something on page {doc.page} of "{title}" is taller than a page: take away some "room", use fewer columns, or make a figure smaller')
    return doc.page


def most_pages(test_pages):
    """How long the key may be: the test, a page of quick answers and mistakes, and one more."""
    return test_pages + 2


def page_report(pages):
    """Which parts are on which page of the test, and if the last page is nearly empty."""
    on = {}
    for page, name, y in pages:
        on.setdefault(page, []).append((name, y))
    last = max(on)
    out = ['Pages of the test: ' + '; '.join(f'{page} has {C.named([name for name, _ in on[page]])}' for page in sorted(on))]
    left = min(y for _, y in on[last]) - 50
    if last > 1 and (len(on[last]) == 1 or left > 460):
        out.append(f'Page {last} is mostly empty: take some "room" from the parts before it, or move a longer problem there')
    where = {}
    for page, name, _ in pages:
        where.setdefault(re.match(r'\d+', name).group(), []).append(page)
    for n, on_pages in where.items():
        if len(set(on_pages)) > 1:
            out.append(f'Problem {n} is on pages {C.named([str(p) for p in sorted(set(on_pages))])}. Change "room" if its parts need each other or its first lines')
    return '\n'.join(out)


def main():
    C.print_math()
    ap = argparse.ArgumentParser(description='Makes the practice test and its answer key as PDFs.')
    ap.add_argument('test', help='the test.json file')
    ap.add_argument('--out', metavar='FOLDER', help='where to put the PDFs (default: next to test.json)')
    ap.add_argument('--avoid', nargs='*', default=[], metavar='OLD', help='older test.json files whose problems must not repeat')
    ap.add_argument('--draft', action='store_true', help='make the PDFs even if the key has mistakes')
    args = ap.parse_args()
    try:
        test = C.load(args.test)
        report = C.check_test(test, [t for old in args.avoid for t in C.math_in(C.load(old))])
        if not report.ok and not args.draft:
            print(report.text())
            print('\nNo PDFs were made. Fix these first, or use --draft.')
            return 1
        degrees = test.get('angles', 'degrees') == 'degrees'
        try_figures(test, degrees)
        typeset.SHRUNK.clear()
        SMALL.clear()
        out = Path(args.out) if args.out else Path(args.test).resolve().parent
        out.mkdir(parents=True, exist_ok=True)
        name = re.sub(r'[^\w .()-]+', '', test['title']).strip() or 'Practice test'
        pages = []
        files = [(out / f'{name}.pdf', test['title'], test_story(test, degrees, pages)),
                 (out / f'{name} - Answer Key.pdf', test['title'] + ': Answer Key', key_story(test, degrees, report))]
        counts = []
        for path, title, story in files:
            count = write(path, title, story, not report.ok)
            counts.append(count)
            print(f'{path} ({count} page{"s" * (count != 1)})')
    except (C.BadTest, MathError, OSError) as err:
        print(f'The PDFs could not be made: {err}')
        return 2
    print(page_report(pages))
    if counts[1] > most_pages(counts[0]):
        print(f'The key is {counts[1]} pages, and {most_pages(counts[0])} is enough for this test: put routine steps together, cut the reasons to one line, and say each rule only once')
    print(report.text().split('\n\n')[-1])
    if typeset.SHRUNK:
        print('Too wide, so it was made smaller (split it into two lines if it is hard to read): ' + ' | '.join(typeset.SHRUNK))
    for kind in SMALL:
        print(f'A {kind} figure was too wide, so it was made smaller, and so were its labels. Give it a smaller "cell" or "size", or put fewer figures on a line with "per_line"')
    return 0 if report.ok else 1


if __name__ == '__main__':
    sys.exit(main())
