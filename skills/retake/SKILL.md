---
name: retake
description: Makes a math practice test aimed at the mistakes a student actually makes, plus a step-by-step answer key that a script checks. Works from one typed sentence ("I keep messing up negatives when factoring") or from photos or PDFs of graded quizzes. Use when someone wants a practice test, practice quiz, extra problems, or help studying for a math quiz, test or final, or shares graded math work and wants to do better next time.
allowed-tools: Read(/${CLAUDE_SKILL_DIR}/**) Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/check.py" *) Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/build.py" *) Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/check.py *) Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/build.py *) Bash(~/.cache/retake/bin/python "${CLAUDE_SKILL_DIR}/scripts/build.py" *) Bash(~/.cache/retake/bin/python ${CLAUDE_SKILL_DIR}/scripts/build.py *)
license: MIT
compatibility: Needs Python 3.9 or newer, and reportlab 4 for the PDFs.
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

They are in the folder this file is in. The commands below call that folder `SKILL_DIR`: put its full path there. On Windows, write `python` for `python3`, and `~/.cache/retake/Scripts/python` for `~/.cache/retake/bin/python`.

## 1. Pick the version

**Quick start**: the student typed what goes wrong and attached nothing.
- Do not ask for files. Ask one question only if you can't tell what kind of problem they mean.
- Name the 1 or 2 mistakes that fit their words best. Say in one line what you will aim at, then go straight to step 3.
- Don't ask about degrees, calculators or the level. Pick what is usual for that topic, and say what you picked when you hand it over.
- Make 6 to 8 parts, 1 to 2 pages.

**Full version**: the student gave graded work, a topic list, or both.
- Go through step 2.
- Make 1 to 2 parts per topic, plus 2 to 3 per mistake. A part can count for both. Keep the test under 7 pages unless they ask for more.

If the work is a test or quiz that has not been handed back yet, or one the student is taking now, stop and say you can only help once it is graded.

## 2. Find the mistakes (full version)

1. Look at every page of the graded work. Convert HEIC photos first (on a Mac: `sips -s format jpeg IN.heic --out OUT.jpg`). If a page can't be read, say which one and ask for a better photo.
2. For each place that lost points, work the problem yourself, then find the first line where the student's work goes wrong. Name it the way `aiming.md` says.
3. Work the problems that got full points too, since teachers miss things. List something nobody marked only when the method or the idea is wrong, like an arrow drawn in the wrong direction, and write "not marked" next to it.
   - In a sketch, compare how steep and how long each labeled line is with what was given. $2v$ has to be parallel to $v$ and twice as long. You can see that without the arrowheads, so an unclear one is no reason to skip it. A bit off by hand is fine.
   - Leave rounding out completely, unless it lost points: not on the list, not in the message, not in the key, and no problems aimed at it. A teacher's note about rounding that cost nothing doesn't count.
   - Do the same with one digit or sign that may be handwriting or a copying slip, when the rest of the work shows they know it.
4. Keep the problem, the line they wrote and the right answer, for `original`, `wrote` and `right` in the file. The key starts with all three, so the student can correct the old quiz too.
5. Show a short list: the problem, what went wrong, and how sure you are. Separate slips from things they don't know how to do yet. If a topic came up only once you can't tell, so say that and treat it as something they don't know yet.
6. Ask once: is this list right, and is there anything on the next test that isn't here? Wait for the answer.

Never guess at handwriting you can't read, and never list a mistake you didn't see.

## 3. Write the problems

Make a folder in the current directory, named after the new test, and write `test.json` in it.

Rules:
- Every number is new. Never copy a problem from the graded work, a textbook or an older test.
- Every mistake gets at least 2 parts where it leads to a wrong answer. `misses` names it in plain words.
- Stay on the topics of the graded work and the topic list.
- Match the level. A student who lost only a few points gets fewer routine parts and more hard ones. A student who lost many starts easier.
- Don't make every part "compute this". In a full test, at least 3 parts mix two topics, work backward from an answer, use a real situation, or ask what went wrong in someone's work.
- The test shows only the title, a line for the name and score, and the problems with their points, and a `subtitle` for rules like "No calculator". Hints, mistakes and topic names go in the key, and the title doesn't name the mistake. Don't bold the word that decides the method, like "sample".
- Say how to round, or what form to use, once for the whole test in the `subtitle` when you can. When an answer uses a rounded number from an earlier step, say which number to round and to round nothing else until the end.
- When there are two good ways to do a problem, say the other one in a step `note`, with its answer.
- An answer says everything a teacher wants: "maximum 67, at $x = -5$", with units.
- Give every part `points`: 1 for one quick step, 2 for a normal part, 3 or 4 for a long one or one with two answers. The script adds them up.
- Put short parts side by side with `columns` 2 or 3. Don't leave one problem alone on the last page.
- Solve each problem yourself before writing the key. Pick numbers that work out cleanly unless the class uses a calculator.
- Every `watch` names the exact wrong answer this mistake leads to.
- Give every part the strongest check that fits. Use `none` only when no check type can do it.

The key has to teach, and still be short enough to read. It may be 2 pages longer than the test, no more:
- Use 2 to 4 steps in a part, 5 in the longest ones. Put routine algebra together in one step, as a list of lines: get 0 on one side, factor, and read off the solutions.
- Every step has `work` and a `why` of one line, about 12 words. Say what was done and what is easy to miss, not what the student can see.
- Never skip the line where the mistake happens. It gets its own step: the formula with the numbers in it, then the result.
- `watch` is one sentence. Leave it out when the `note` or a step already says it.
- The key has two columns. A line of work up to about 40 characters fits in one. Break a longer one into a list of lines that start with `=`.
- The `note` for a mistake has three things, in 2 or 3 sentences: the name of the rule the way a class says it ("the chain rule"), the rule, and why it is true. A tiny case with small numbers explains best: "$(x^{2})^{3}$ is $x^{6}$, and its derivative is $6x^{5}$. Without the $2x$ you get only $3x^{4}$."
- No number comes from nowhere. For $C(6, 2) = 15$, say what is being counted and where the 6 and the 5 come from.
- Use the words the class uses, like "critical point" and "limits of integration". Say what they mean the first time.
- When a calculator is allowed, show what to type as well as the work by hand.
- Explain a rule once, in the `note`. In the steps, say only what is new in this part.
- Show the student how to catch the mistake, once per mistake, in a step `note` that starts with "Check it yourself:". Put the answer back in, take the derivative of the integral, or ask if it should be more than half.
- If the student has to sketch, plot or fill something in, give a step a `figure` with it finished: the points on the grid, or the table with its numbers. When several parts share one grid, the last part shows all of them. The key leaves out the empty grid.
- Give a step a `figure` when a picture explains it, too. Put it before the numbers when a student should draw it first, like a shaded normal curve.

## 4. Check it

```bash
python3 "SKILL_DIR/scripts/check.py" "FOLDER/test.json"
```

- Fix everything marked WRONG, then run it again. It ends with exit code 1 until then, which is normal. Work the problem again first: do not change the check to match the key.
- If your math is right, the message says what the script needs, or `checks.md` does. Often the same line only has to be written another way.
- Read each part marked "a person should read the setup" against the problem, word by word.
- Check by hand each equation listed as not checked, each answer listed as "read by hand", and every `why`, `note` and `watch`. The script doesn't check words, or a number that stands alone in a sentence.
- Read the notes at the end. Two answers in a row that are the same make a student doubt a right answer.
- If there are older tests in the folder, add `--avoid OLD/test.json`.

Go on only when it says `RESULT: everything that was checked is right`.

If you can't run Python here, tell the student before you go on: there will be no PDFs, and no script checked the key. If they still want it, write the test in the chat, and the key in a separate message after they have tried it.

## 5. Build the PDFs

```bash
python3 "SKILL_DIR/scripts/build.py" "FOLDER/test.json"
```

If it says reportlab is missing or can't be used, use the first of these that works:
1. `~/.cache/retake/bin/python "SKILL_DIR/scripts/build.py" "FOLDER/test.json"`. It works if reportlab was installed last time.
2. Ask the student if you may install reportlab. If yes, run `python3 -m venv ~/.cache/retake && ~/.cache/retake/bin/python -m pip install 'reportlab<5'`, then go back to 1.

## 6. Look at every page

The script says which parts are on which page of the test. If a page is mostly empty, change `room` and build again before you look. If it says the key is too long, shorten the steps and build again: cut words, not the step where the mistake happens.

Open both PDFs and look at each page. If you can't open a PDF, turn its pages into images first, for example with `pdftoppm -r 80 -png`. Check:
- Is there enough room to work under each part?
- Do figures show what the problem says, with labels that don't cover anything?
- Are the name line, the points and the total there?
- Does any line look cramped, cut off or different from what you meant?
- Does the test give away an answer, or which mistake a part is about?
- Read the steps of the 3 hardest parts as the student. Does any line appear from nowhere?
- Take one part per mistake. Could the student pass it by a trick, without having learned the rule?

Fix `test.json`, then check and build again.

## 7. Hand it over

Tell the student, in a few lines:
- where the two PDFs are. In a chat app, give them as files to download
- which mistakes each problem practices
- what the script did not check, if anything
- to do the test without the key, then bring back what they missed

When they come back with the finished test, start again at step 2 with it, and use `--avoid` on the last `test.json`.
