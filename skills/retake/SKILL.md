---
name: retake
description: Makes a math practice test aimed at the mistakes a student actually makes, plus a step-by-step answer key that a script checks. Works from one typed sentence ("I keep messing up negatives when factoring") or from photos or PDFs of graded quizzes. Use when someone wants a practice test, practice quiz, extra problems, or help studying for a math quiz, test or final, or shares graded math work and wants to do better next time.
argument-hint: "[what you keep getting wrong, or the graded quiz files]"
allowed-tools: Read(/${CLAUDE_SKILL_DIR}/**) Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/check.py" *) Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/build.py" *)
license: MIT
compatibility: Needs Python 3.9 or newer, and reportlab for the PDFs.
---

# Retake

Make two PDFs: a practice test, and its answer key. Every problem is new and aims at something the student got wrong.

Covers algebra, exponents and radicals, logs, trig, polar, sequences, vectors, complex numbers, calculus (limits, derivatives, integrals and what they are used for), basic statistics and probability, and word problems that turn into those. For proofs, geometry diagrams or another subject, say that the script can't check it, and ask if the student still wants it.

## 0. Read these first

Read these before you do or ask anything else:
- `references/test-format.md`: the file format, how to write math, and figures
- `references/checks.md`: how each answer gets checked
- `references/aiming.md`: how to name a mistake, and how to write a problem that catches it
- `references/calculus-and-stats.md`: only when the test has calculus, statistics or probability

They are in `${CLAUDE_SKILL_DIR}`.

## 1. Pick the version

**Quick start**: the student typed what goes wrong and attached nothing.
- Do not ask for files. Ask one question only if you can't tell what kind of problem they mean.
- Say in one line what mistake you will aim at, then go straight to step 3.
- Make 6 to 8 parts, 1 to 2 pages.

**Full version**: the student gave graded work, a topic list, or both.
- Go through step 2.
- Make 1 to 2 parts per topic, plus 2 to 3 per mistake. Keep the test under 7 pages unless they ask for more.

If the work is a test or quiz that has not been handed back yet, or one the student is taking now, stop and say you can only help once it is graded.

## 2. Find the mistakes (full version)

1. Look at every page of the graded work. Convert HEIC photos first (on a Mac: `sips -s format jpeg IN.heic --out OUT.jpg`). If a page can't be read, say which one and ask for a better photo.
2. For each place that lost points, work the problem yourself, then find the first line where the student's work goes wrong. Name it the way `aiming.md` says.
3. Keep the line they wrote, for `wrote` in the file: the key shows it next to the parts that practice it.
4. Show a short list: the problem, what went wrong, and how sure you are. Separate slips from things they don't know how to do yet.
5. Ask once: is this list right, and is there anything on the next test that isn't here? Use the AskUserQuestion tool if you have it. Wait for the answer.

Never guess at handwriting you can't read, and never list a mistake you didn't see.

## 3. Write the problems

Make a folder named after the test in the current directory, and write `test.json` in it with the Write tool.

Rules:
- Every number is new. Never copy a problem from the graded work, a textbook or an older test.
- Every mistake gets at least 2 parts where it leads to a wrong answer. `misses` names it in plain words.
- Stay on the topics of the graded work and the topic list.
- Match the level. A student who lost only a few points gets fewer routine parts and more hard ones. A student who lost many starts easier.
- Don't make every part "compute this". In a full test, at least 3 parts mix two topics, work backward from an answer, use a real situation, or ask what went wrong in someone's work.
- The test shows only the title and the problems. Hints, mistakes and topic names go in the key. Don't bold the word that decides the method, like "sample".
- Put short parts side by side with `columns` 2 or 3. Don't leave one problem alone on the last page.
- Solve each problem yourself before writing the key. Pick numbers that work out cleanly unless the class uses a calculator.
- Every step has `work` and a short `why`. A student who missed the problem should be able to follow it alone.
- Never skip the line where the mistake happens. Write the formula, then the same line with the numbers in it, then the result.
- If a part asks for a sketch, or a picture explains the step, give the step a `figure` with the finished drawing.
- Every `watch` names the exact wrong answer this mistake leads to.
- Give every part the strongest check that fits. Use `none` only when no check type can do it.

## 4. Check it

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/check.py" "FOLDER/test.json"
```

- Fix everything marked WRONG, then run it again. Work the problem again first: do not change the check to match the key.
- Read each part marked "a person should read the setup" against the problem, word by word.
- Look at each equation listed as not checked, and check it by hand.
- If there are older tests in the folder, add `--avoid OLD/test.json`.

Go on only when it says `RESULT: everything that was checked is right`.

## 5. Build the PDFs

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/build.py" "FOLDER/test.json"
```

If it says reportlab is missing, use the first of these that works, with the same arguments:
1. `~/.cache/retake/bin/python "${CLAUDE_SKILL_DIR}/scripts/build.py"`, if that Python exists from last time.
2. `uv run "${CLAUDE_SKILL_DIR}/scripts/build.py"`, if `uv` is installed.
3. Ask the student if you may install reportlab. If yes, run `python3 -m venv ~/.cache/retake && ~/.cache/retake/bin/python -m pip install reportlab`, then go back to 1.

## 6. Look at every page

Open both PDFs with the Read tool and look at each page:
- Is there enough room to work under each part?
- Do figures show what the problem says, with labels that don't cover anything?
- Does any line look cramped, cut off or different from what you meant?
- Does the test give away an answer, or which mistake a part is about?
- Read the steps of the 3 hardest parts as the student. Does any line appear from nowhere?

Fix `test.json`, then check and build again.

## 7. Hand it over

Tell the student, in a few lines:
- where the two PDFs are
- which mistakes each problem practices
- what the script did not check, if anything
- to do the test without the key, then bring back what they missed

When they come back with the finished test, start again at step 2 with it, and use `--avoid` on the last `test.json`.
