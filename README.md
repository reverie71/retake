# Retake

Type one sentence about the math you keep getting wrong, or give it a graded quiz. You get a new practice test aimed at those mistakes, with an answer key that a script checks.

![A missed quiz problem, a new problem like it, and the checked answer key](examples/picture.png)

One sentence is enough, like "I keep messing up negatives when factoring". With a graded quiz, as a photo or a PDF, it finds the mistakes for you. Either way it makes two PDFs: a new practice test with points, and a short key. The first page of the key has all the answers, to mark your test with, and what you missed on the quiz. After that, every problem is worked out.

Retake is a skill for AI agents. It uses the open [Agent Skills](https://agentskills.io) format, so it should work in any agent that supports skills and can run Python, like Claude, Codex or Cursor. It has been tested in Claude Code and the Claude app.

## Install it

**Most agents:** this asks which agent you use, and needs [Node.js](https://nodejs.org).

```
npx skills add reverie71/retake
```

**Claude Code, without Node.js:**

```
/plugin marketplace add reverie71/retake
/plugin install retake@retake
```

**The Claude app:** download this project, zip the `skills/retake` folder, and upload the zip as a skill.

**Anything else:** copy the `skills/retake` folder to where your agent keeps its skills.

## Try it

Type one sentence:

> Use Retake. I keep messing up negatives when factoring.

Or attach a graded quiz, as photos or a PDF:

> Use Retake on these quizzes. The final is on Friday.

With a graded quiz, it lists what you missed, asks if the list is right, and then writes new problems for each one.

It works on Mac, Windows and Linux, and needs Python 3.9 or newer. The PDFs also need `reportlab`, and your agent will ask before installing it.

## See an example

| | |
|---|---|
| [The graded quiz](examples/graded-quiz.png) | Made up, with four kinds of mistakes |
| [The practice test](<examples/Quiz 3 Practice.pdf>) | 12 new problems aimed at those mistakes |
| [The answer key](<examples/Quiz 3 Practice - Answer Key.pdf>) | 4 pages: quick answers first, then every step and why it works |

## Why check the key?

An AI can write a wrong answer key that looks right, and then you study the mistake. So Retake doesn't trust its own key. A separate script solves each problem from the question itself, compares the answers, and checks the equations in the steps. If something doesn't match, there are no PDFs until it's fixed.

It catches things like:
- a missing or extra solution, or one that doesn't work in the original equation
- a sign that got flipped in the middle of the steps
- an answer that isn't fully factored, or still has a root in the denominator
- an angle in the wrong quadrant
- a derivative that forgot the chain rule, or an integral that forgot `+ C`
- a standard deviation that divided by the wrong number
- a P(A or B) that counted the overlap twice
- `<` where it should be `≤`

The tests plant 313 mistakes in answer keys, and the script has to catch all of them.

## What it can't do

- **It can't check everything.** The end of the key names any answer that no script could check. The words aren't checked either: the short rules, the "Watch out" lines, and a number that stands alone in a sentence.
- **Word problems need your eyes.** The script checks the math, but the AI turns the words into math. The end of the key says where to look twice.
- **It covers** algebra, exponents and radicals, logs, trig, polar, sequences, vectors, complex numbers, calculus, and basic statistics and probability. No proofs or geometry diagrams, and no t or chi-square tests.
- **An AI can misread handwriting.** That's why it shows you the list of mistakes first.
- **Your photos go to the AI you use,** like anything else you give it. The scripts themselves run on your computer and don't send anything.

It's for studying from work you already got back, not for tests you're still taking.

## Use the scripts by themselves

A test is one JSON file, so you can also write or edit one by hand:

```bash
python3 skills/retake/scripts/check.py examples/test.json
python3 skills/retake/scripts/build.py examples/test.json
```

The format is in [test-format.md](skills/retake/references/test-format.md), and the kinds of checks are in [checks.md](skills/retake/references/checks.md) and [calculus-and-stats.md](skills/retake/references/calculus-and-stats.md).

To run the tests:

```bash
python3 -m unittest discover tests
```

## License

MIT. The fonts (Computer Modern from KaTeX, and DejaVu) have [their own licenses](skills/retake/scripts/fonts/LICENSE.txt).
