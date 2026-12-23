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
    from reportlab.platypus import Flowable, KeepTogether, SimpleDocTemplate, Spacer, Table, TableStyle
except ImportError:
    sys.exit('The PDFs need reportlab. Install it with:  python3 -m pip install reportlab  (or run this file with uv)')

from reportlab.lib import colors

import check as C
import figures
import typeset
from mathread import MathError
from typeset import BLUE, GRAY, GREEN, INK, LINE, RUST, SOFT, Text, line_up, style

WIDTH, INDENT = 492, 34
LOOK = {
    'title': style('Sans-Bold', 19, 24), 'subtitle': style('Sans', 9.5, 13, GRAY), 'body': style('Body', 11.2, 15.5),
    'label': style('Sans-Bold', 9.8, 15.5, BLUE), 'number': style('Sans-Bold', 8.2, 15.5, GRAY), 'work': style('Body', 11.4, 16),
    'rule': style('Body', 10.8, 14.5, BLUE), 'why': style('Sans', 8.2, 11.8, SOFT), 'answer': style('Body-Bold', 11.4, 15.5, GREEN), 'watch': style('Sans', 8.4, 12, RUST),
    'heading': style('Sans-Bold', 8.6, 12, BLUE), 'mistake': style('Sans', 9, 13), 'foot': style('Sans', 8, 11.5, GRAY),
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


# ---------------------------------------------------------------- the test: its title and the problems, nothing else
def test_story(test, degrees):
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
            cells.append(cell + [Spacer(1, part.get('room', 60))])
        if cols == 1:
            rows = [KeepTogether(c) for c in cells]
        else:
            rows = []
            for i in range(0, len(cells), cols):
                line_up([(c[0], WIDTH / cols - 10) for c in cells[i:i + cols]])
                row = cells[i:i + cols] + [''] * (cols - len(cells[i:i + cols]))
                t = Table([row], colWidths=[WIDTH / cols] * cols, hAlign='LEFT')
                t.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                                       ('RIGHTPADDING', (0, 0), (-1, -1), 10), ('TOPPADDING', (0, 0), (-1, -1), 0),
                                       ('BOTTOMPADDING', (0, 0), (-1, -1), 0)]))
                rows.append(t)
        if head:                                                    # the lead stays on the page with the first row of parts
            first = cells[0] if cols == 1 else [rows[0]]
            rows = [KeepTogether(head + first)] + rows[1:]
        story += rows + [Spacer(1, 8)]
    return story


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


def key_part(name, part, degrees):
    """One part. A long one may run onto the next page, but only between steps."""
    ask = [T(part['ask'], 'body')]
    if part.get('figure'):
        ask += [Spacer(1, 4), figures.make(part['figure'], degrees, WIDTH - INDENT)]
    head = [beside(T(name, 'label'), ask), Spacer(1, 5)]
    rows, n = [], 0
    for st in part['steps']:
        if st.get('heading'):
            n = 0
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
    tall = sum(x.wrap(WIDTH, 5000)[1] for x in head + rows + tail)
    if tall < 340:                                                  # half a page
        return [KeepTogether(head + rows + tail), Spacer(1, 13)]
    return [KeepTogether(head + rows[:2])] + rows[2:-1] + [KeepTogether([rows[-1]] + tail), Spacer(1, 13)]


def key_story(test, degrees, report):
    story = [T(test['title'] + ': Answer Key', 'title'), Spacer(1, 8)]
    for n, p in enumerate(test['problems'], 1):
        head = [Heading(n, p.get('title') or f'Problem {n}'), Spacer(1, 6)]
        for text, look in ((p.get('lead'), 'body'), (p.get('note'), 'rule')):
            if text:
                head += [T(text, look), Spacer(1, 3)]
        head.append(Spacer(1, 5))
        if p.get('figure'):
            head += [figures.make(p['figure'], degrees), Spacer(1, 8)]
        for k, part in enumerate(p['parts']):
            blocks = key_part(C.label(n, k, len(p['parts'])), part, degrees)
            if k == 0:                                              # the heading stays with the first part
                blocks = [KeepTogether(head + blocks[0]._content)] + blocks[1:]
            story += blocks
        story.append(Spacer(1, 6))
    return story + [KeepTogether(about_key(report))]


def about_key(report):
    """The last lines of the key: each mistake with the parts that practice it, then how much of the key a script checked."""
    out = [Heading('✓', 'What this test practices' if report.misses else 'How this key was checked'), Spacer(1, 6)]
    for m in report.misses:
        out += [T(f'**{m["what"]}**' + (f' ({m["source"]})' if m['source'] else ''), 'mistake')]
        if m['wrote']:
            out.append(T(f'You wrote {m["wrote"]}', 'foot'))
        out += [T('Practiced in ' + C.practiced(m), 'foot'), Spacer(1, 5)]
    total, solved, setup, works, none = (len(report.parts), *(report.count(x) for x in (C.FROM_PROBLEM, C.FROM_SETUP, C.WORKS, C.NOT_CHECKED)))
    said = [f'worked out {"all" if solved == total else f"{solved} of the"} {total} answers from the problems'] if solved else []
    said += [f'checked {setup} {"more " if solved else ""}from a setup written for it'] if setup else []
    said += [f'tried {works} {"more " if solved or setup else ""}in the problems, and they fit'] if works else []
    lines = ['A script ' + (', '.join(said[:-1]) + (', and ' if len(said) > 2 else ' and ') if said[1:] else '') + said[-1] + '.'] if said else []
    if none:
        lines.append(f'Not checked by the script: {", ".join(p.name for p in report.parts if p.level == C.NOT_CHECKED)}.')
    return out + [T(' '.join(lines), 'foot')]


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
        files = [(out / f'{name}.pdf', test['title'], test_story(test, degrees)),
                 (out / f'{name} - Answer Key.pdf', test['title'] + ': Answer Key', key_story(test, degrees, report))]
        for path, title, story in files:
            write(path, title, story, not report.ok)
            print(path)
    except (C.BadTest, MathError, OSError) as err:
        print(f'The PDFs could not be made: {err}')
        return 2
    print(report.text().split('\n\n')[-1])
    if typeset.SHRUNK:
        print('Too wide, so it was made smaller (split it into two lines if it is hard to read): ' + ' | '.join(typeset.SHRUNK))
    return 0 if report.ok else 1


if __name__ == '__main__':
    sys.exit(main())
