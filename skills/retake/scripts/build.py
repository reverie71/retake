#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["reportlab"]
# ///
"""Makes two PDFs from test.json: the practice test, and its answer key with worked steps.

    python3 build.py test.json [--out FOLDER] [--draft]

It runs the checker first and stops if something in the key is wrong. --draft makes the PDFs anyway and marks them as a draft.
Needs reportlab (python3 -m pip install reportlab).
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from reportlab.platypus import Flowable, KeepTogether, PageBreak, SimpleDocTemplate, Spacer, Table, TableStyle
except ImportError:
    sys.exit('The PDFs need reportlab. Install it with:  python3 -m pip install reportlab  (or run this file with uv)')

from reportlab.lib import colors

import check as C
import figures
import typeset
from mathread import MathError
from typeset import BLUE, GRAY, GREEN, INK, LINE, RUST, Text, line_up, style

WIDTH, INDENT = 492, 34
WHY = colors.HexColor('#434d58')                                    # the reasons do the teaching, so they are easy to read
LOOK = {
    'title': style('Sans-Bold', 19, 24), 'subtitle': style('Sans', 9.5, 13, GRAY), 'body': style('Body', 11.2, 15.5),
    'label': style('Sans-Bold', 9.8, 15.5, BLUE), 'number': style('Sans-Bold', 8.2, 15.5, GRAY), 'work': style('Body', 11.4, 16),
    'rule': style('Body', 10.8, 14.5, BLUE), 'why': style('Sans', 8.8, 12.6, WHY), 'answer': style('Body-Bold', 11.4, 15.5, GREEN), 'watch': style('Sans', 8.8, 12.6, RUST),
    'heading': style('Sans-Bold', 8.6, 12, BLUE), 'mistake': style('Sans', 9.2, 13.4), 'foot': style('Sans', 8.8, 12.6, WHY),
    'quick': style('Body', 10.4, 14),
}


def T(text, look, size=None):
    return Text(text, LOOK[look], size)


def beside(left, right, first=INDENT, gap=0):
    top = right[0] if isinstance(right, list) else right
    if isinstance(left, Text) and isinstance(top, Text):
        line_up([(left, first), (top, WIDTH - first)])
    t = Table([[left, right]], colWidths=[first, WIDTH - first], hAlign='LEFT')
    t.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                           ('RIGHTPADDING', (0, 0), (-1, -1), 0), ('TOPPADDING', (0, 0), (-1, -1), 0),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), gap)]))
    return t


class Heading(Flowable):
    """The problem number in a circle, its title, and a thin line."""

    def __init__(self, number, title):
        Flowable.__init__(self)
        self.number, self.title, self.width, self.height = str(number), title, WIDTH, 26

    def wrap(self, *_):
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.setFillColor(BLUE)
        c.circle(11, 13, 10.5, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont('Sans-Bold', 11 if len(self.number) < 2 else 9.5)
        c.drawCentredString(11, 9.2, self.number)
        c.setFillColor(INK)
        c.setFont('Sans-Bold', 12.5)
        c.drawString(29, 8.8, self.title)
        c.setStrokeColor(LINE)
        c.setLineWidth(.9)
        c.line(0, 0, self.width, 0)


class Mark(Flowable):
    """Nothing on the page. It notes which page a part landed on, and how far down."""

    def __init__(self, name, pages):
        Flowable.__init__(self)
        self.name, self.pages, self.width, self.height = name, pages, 0, 0

    def wrap(self, *_):
        return 0, 0

    def draw(self):
        self.pages.append((self.canv.getPageNumber(), self.name, self.canv.absolutePosition(0, 0)[1]))


# ---------------------------------------------------------------- the test: its title and the problems, nothing else
def test_story(test, degrees, pages):
    story = [T(test['title'], 'title'), Spacer(1, 8)]
    if test.get('subtitle'):
        story[1:1] = [T(test['subtitle'], 'subtitle')]
    for n, p in enumerate(test['problems'], 1):
        parts, cols = p['parts'], max(1, int(p.get('columns', 1)))
        one = len(parts) == 1
        head = []
        if p.get('lead'):
            head = [T(f'**{n}.** ' + p['lead'], 'body'), Spacer(1, 5)]
        if p.get('figure'):
            head += ([] if head else [T(f'**{n}.**', 'body')]) + [figures.make(p['figure'], degrees), Spacer(1, 7)]
        cells = []
        for k, part in enumerate(parts):
            name = '' if one else f'**({chr(97 + k)})** '
            if not head and k == 0:
                name = f'**{n}.** ' + name
            cell = [T(name + part['ask'], 'body')]
            if part.get('figure'):
                cell += [Spacer(1, 5), figures.make(part['figure'], degrees, WIDTH / cols - 10)]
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


PAGE, LOOSE = 680, 230                                              # the height of a page, and how much of it may stay empty to keep a part whole


class Block(Flowable):
    """One part of the key. It stays whole when that leaves less than a third of the page empty. If not, it goes on after a step."""

    def __init__(self, head, rows, tail):
        Flowable.__init__(self)
        self.head, self.rows, self.tail = head, rows, tail

    def wrap(self, width, height):
        self.width = width
        return width, 0xffffff                                      # never fits by itself, so split decides

    def split(self, width, height):
        high = lambda items: sum(x.wrap(width, 5000)[1] for x in items)
        whole, room = self.head + self.rows + self.tail, height - 1
        if high(whole) <= room:
            return whole
        used, fit = high(self.head), 0
        for row in self.rows:
            used += row.wrap(width, 5000)[1]
            fit += used <= room
        fit = min(fit, len(self.rows) - 2)                          # at least two steps on each side of the break
        if high(whole) <= PAGE and height < LOOSE or fit < 2 and height < PAGE:
            return [PageBreak(), self]
        fit = max(1, fit)
        return self.head + self.rows[:fit] + [PageBreak(), Block([], self.rows[fit:], self.tail)]


# ---------------------------------------------------------------- the key: the reason sits right under each line of work
def work(step):
    out = []
    for line in C.as_list(step['work']):
        if line.startswith('~'):
            out.append(T(line[1:].strip(), 'work'))
        elif '$' in line.replace('\\$', ''):
            out.append(T(line, 'work'))
        else:
            out.append(T('$' + line + '$', 'work'))
    return out


def key_part(name, part, degrees, above):
    """One part. above: the heading of the problem, which stays with its first part."""
    ask = [T(part['ask'], 'body')]
    if part.get('figure'):
        ask += [Spacer(1, 4), figures.make(part['figure'], degrees, WIDTH - INDENT)]
    head = [beside(T(name, 'label'), ask), Spacer(1, 5)]
    rows, n = [], 0
    for st in part['steps']:
        if st.get('heading'):
            rows.append(beside('', T(st['heading'], 'heading'), gap=3))
        if st.get('work'):
            n += 1
            rows.append(beside(T(f'{n}.', 'number'), work(st) + ([T(st['why'], 'why')] if st.get('why') else []), gap=4))
        if st.get('note'):
            rows.append(beside('', T(st['note'], 'why'), gap=4))
        if st.get('figure'):
            cell = [figures.make(st['figure'], degrees, WIDTH - INDENT)]
            rows.append(beside('', cell + ([Spacer(1, 2), T(st['text'], 'why')] if st.get('text') else []), gap=6))
    tail = [Spacer(1, 1), beside('', T('Answer:  ' + part['answer'], 'answer'))]
    if part.get('watch'):
        tail += [Spacer(1, 2), beside('', T('**Watch out:** ' + part['watch'], 'watch'))]
    return Block(above + head, rows, tail + [Spacer(1, 13)])


def quick_answers(test):
    """Every answer on a few lines, to mark the test with."""
    items = [(C.label(n, k, len(p['parts'])), part['answer']) for n, p in enumerate(test['problems'], 1) for k, part in enumerate(p['parts'])]
    names, texts, first, gap = [T(name, 'label') for name, _ in items], [T(answer, 'quick') for _, answer in items], 27, 14
    room = lambda k: WIDTH / k - first - gap
    widest = max(t['w'] for x in texts for t in x.tokens)
    cols = next((k for k in (3, 2) if widest < room(k) and sum(x.natural_width() > room(k) for x in texts) <= len(texts) / 3), 1)
    tall = [max(14, x.wrap(room(cols), 5000)[1]) for x in texts]
    columns, used = [[]], 0
    for name, text, h in zip(names, texts, tall):                   # go on to the next column once this one has its share
        if columns[-1] and len(columns) < cols and used + h / 2 > sum(tall) / cols * len(columns):
            columns.append([])
        used += h
        line_up([(name, first), (text, room(cols))])
        columns[-1].append([name, text])
    plain = [('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
             ('TOPPADDING', (0, 0), (-1, -1), 0), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]
    inner = [Table(rows, colWidths=[first, room(cols)], hAlign='LEFT', style=TableStyle(plain)) for rows in columns]
    outer = Table([inner], colWidths=[WIDTH / cols] * len(inner), hAlign='LEFT', style=TableStyle(plain))
    return [KeepTogether([Heading('✓', 'Quick answers'), Spacer(1, 6), outer])]


def key_story(test, degrees, report):
    story = [T(test['title'] + ': Answer Key', 'title'), Spacer(1, 8)] + about_misses(report) + quick_answers(test) + [Spacer(1, 16)]
    for n, p in enumerate(test['problems'], 1):
        head = [Heading(n, p.get('title') or f'Problem {n}'), Spacer(1, 6)]
        for text, look in [(p.get('lead'), 'body')] + [(t, 'rule') for t in C.as_list(p.get('note'))]:
            if text:
                head += [T(text, look), Spacer(1, 3)]
        head.append(Spacer(1, 5))
        if p.get('figure'):
            head += [figures.make(p['figure'], degrees), Spacer(1, 8)]
        for k, part in enumerate(p['parts']):
            story.append(key_part(C.label(n, k, len(p['parts'])), part, degrees, [] if k else head))
        story.append(Spacer(1, 6))
    return story + [T(line, 'foot') for line in not_checked(report)]


def about_misses(report):
    """The start of the key: each mistake with the right answer, and the parts that practice it."""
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
        blocks.append(out + [Spacer(1, 9)])
    if not blocks:
        return []
    graded = any(m['wrote'] or m['original'] for m in report.misses)
    blocks[0] = [Heading('✓', 'What you missed, and where to practice it' if graded else 'What this test practices'), Spacer(1, 7)] + blocks[0]
    return [KeepTogether(b) for b in blocks] + [Spacer(1, 6)]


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
    doc.build(story, onFirstPage=page, onLaterPages=page)
    return doc.page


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
        out = Path(args.out) if args.out else Path(args.test).resolve().parent
        out.mkdir(parents=True, exist_ok=True)
        name = re.sub(r'[^\w .()-]+', '', test['title']).strip() or 'Practice test'
        pages = []
        files = [(out / f'{name}.pdf', test['title'], test_story(test, degrees, pages)),
                 (out / f'{name} - Answer Key.pdf', test['title'] + ': Answer Key', key_story(test, degrees, report))]
        for path, title, story in files:
            count = write(path, title, story, not report.ok)
            print(f'{path} ({count} page{"s" * (count != 1)})')
    except (C.BadTest, MathError, OSError) as err:
        print(f'The PDFs could not be made: {err}')
        return 2
    print(page_report(pages))
    print(report.text().split('\n\n')[-1])
    if typeset.SHRUNK:
        print('Too wide, so it was made smaller (split it into two lines if it is hard to read): ' + ' | '.join(typeset.SHRUNK))
    return 0 if report.ok else 1


if __name__ == '__main__':
    sys.exit(main())
