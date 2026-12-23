# test.json

```json
{
  "title": "Quiz 3 Practice",
  "angles": "degrees",
  "misses": [
    {"id": "negative", "what": "Taking out a negative without flipping every sign", "source": "Quiz 3, problem 1", "original": "Factor $-3x^{2} + 12x + 15$.",
     "wrote": "$-3(x^{2} + 4x - 5)$", "right": "$-3(x - 5)(x + 1)$", "check": {"type": "equal", "expression": "-3x^{2} + 12x + 15", "form": "factored"}}
  ],
  "problems": [
    {
      "title": "Factoring out a negative",
      "lead": "Factor completely.",
      "note": "Taking out a negative divides every term by a negative, so every sign inside flips. To check, multiply it back.",
      "columns": 2,
      "parts": [
        {
          "ask": "$-2x^{2} - 6x + 56$",
          "points": 2,
          "room": 90,
          "aims": "negative",
          "answer": "$-2(x + 7)(x - 4)$",
          "steps": [
            {"work": "-2x^{2} - 6x + 56 = -2(x^{2} + 3x - 28)", "why": "Take out $-2$ and flip the signs."},
            {"work": "-2(x^{2} + 3x - 28) = -2(x + 7)(x - 4)", "why": "$7(-4) = -28$ and $7 + (-4) = 3$."}
          ],
          "watch": "$-2(x^{2} - 3x - 28)$ forgets to flip the $-6x$.",
          "check": {"type": "equal", "expression": "-2x^{2} - 6x + 56", "form": "factored"}
        }
      ]
    }
  ]
}
```

## Test
| Key | |
|---|---|
| `title` | Printed at the top, and used as the file name |
| `subtitle` | Optional line under the title, like "No calculator" |
| `angles` | `degrees` (default) or `radians` |
| `misses` | What the test aims at. See below |
| `avoid` | Optional list of old problems, with their math between `$ $`, that must not repeat |
| `problems` | The problems, in order |

## Miss
The first page of the key prints these after the quick answers, so the student can correct the graded work too. With no graded work, `id` and `what` are enough.

| Key | |
|---|---|
| `id` | A short name, for `aims` and `contrast` |
| `what` | The mistake in plain words |
| `source` | Where it happened: `"Quiz 3, problem 1"` |
| `original` | The problem they missed, with its instructions. The checker makes sure it isn't reused |
| `wrote` | What they wrote. Needs `right` as well |
| `right` | The right answer to that problem first, then a few words on why. For more than one solution, say in the check which `$ $` they are, like `"answer": [1, 2]` |
| `check` | How the script checks `right`, the same as for a part |

## Problem
| Key | |
|---|---|
| `title` | Shown in the key only. It can have math between `$ $` |
| `lead` | Instructions for all its parts |
| `note` | The rule to remember: its name, what it says, and why it is true. A list makes separate paragraphs, for two rules. Shown in the key only. The script does not check it, but it has to be able to read its math |
| `columns` | How many parts sit side by side on the test (default 1) |
| `figure` | A figure for the whole problem |
| `parts` | One or more parts. They are labeled a, b, c when there are two or more |

## Part
| Key | |
|---|---|
| `ask` | The question |
| `points` | What it is worth, a whole number (default 2). Printed after the question, and added up on the name line and in the key |
| `room` | Blank space under it, in points (72 is an inch; default 60). A page holds about 680, with the questions |
| `figure` | A figure for this part |
| `aims` | The `id` of the miss it practices, or a list of them. The mistake gives a wrong answer here |
| `contrast` | The `id` of a miss that does no harm in this part, put in on purpose. See `aiming.md` |
| `answer` | The answer, with every value between `$ $` |
| `steps` | The worked solution |
| `watch` | The wrong answer to look out for |
| `check` | How the script checks the answer, or a list of checks. See `checks.md` |
| `let` | Values for letters in the steps, only if the checker asks for one: `{"n": [1, 2, 5]}` or `{"a": "any"}` |

## Step
| Key | |
|---|---|
| `work` | One line of math with no `$`, or a list of lines. A line that starts with `=` or `≈` goes on from the one above |
| `why` | The reason, in small text under the work. It needs `work` above it |
| `heading` | A small heading, for a part with several cases |
| `note` | A sentence with no step number. A step can have only this |
| `figure`, `text` | A figure in the key, and a line under it |
| `only` | For a step about one case: the solutions it is about, like `["3"]`. In an inequality, `true` |

To mix words and math in `work`, start the line with `~` and put the math between `$ $`: `"~$x = 5$ or $x = -2$"`.

## Text
- Math goes between `$ $`. `**bold**` is bold.
- A price is `\\$40` in the file.
- Write words outside the math: `"$x = 3$ or $x = 5$"`, not `"$x = 3 or x = 5$"`.

## Math
| Write | For |
|---|---|
| `x^{2}` `a^{-n}` `t_{n+1}` | exponents and subscripts |
| `√(x + 1)` `√5` `∛8` `√[4]{16}` | roots. With no brackets, a root covers one number or letter |
| `(x + 1)/(x - 2)` | a stacked fraction. Put brackets around any top or bottom with more than one term |
| `1/2 u^{6}` `1/3(x + 1)` | half of $u^{6}$, a third of the bracket. `(1/2)` prints big brackets |
| `2 · 3` `12 ÷ 4` `6/7 · 2/3` | times and divide. The fractions on each side of a dot stay separate |
| `±√7` `≈` `≤` `≥` `≠` | |
| `log_{2} 8` `log x` `ln x` `sin 30°` `sin^{2} x` `tan^{-1}(3/4)` | functions. `log` alone is base 10 |
| `f(x)` | a function, once the check defines it |
| `⟨3, 4⟩` `⟨5, 30°⟩` | a vector by parts, or by length and direction |
| `(3, 4)` `(5, 30°)` | a point, or a polar point |
| `3 + 4i` | a complex number |
| `Σ(x - x̄)^{2}` | a sum over the data of a `stats` check |
| `π` `θ` `∞` `…` | `...` works too |

Absolute value and magnitude use plain bars: `|x - 4|`, `|v|`.

If something is unclear, like `sin xy` or `12 ÷ 3x`, the checker asks for brackets.

## Figures
Graphs are drawn from the same equations that get checked.

```figures
{"type": "plane", "x": [-6, 6], "y": [-4, 4], "curves": ["y = x^{2} - 3"], "points": [{"at": [2, 1], "label": "P", "side": "left"}]}
{"type": "plane", "x": [-6, 6], "y": [-2, 5], "arrows": [{"label": "u", "vec": [-4, 4]}, {"label": "v", "vec": [3, 1], "from": [1, 1]}]}
{"type": "polar", "rings": 4, "curves": ["r = 4 cos θ"], "points": [{"at": ["3", "120°"], "label": "A"}]}
{"type": "plane", "x": [-3, 5], "y": [-20, 70], "size": [220, 130], "curves": [{"of": "y = x^{3} - 12x", "from": -3, "to": 5}], "points": [{"at": [-2, 16], "label": "16"}, {"at": [5, 65], "label": "65"}]}
{"type": "normal", "mean": 75, "sd": 8, "shade": "X < 87", "area": "0.9332"}
{"type": "venn", "names": ["Sport", "Music"], "only": ["12", "8"], "both": "6", "neither": "14"}
{"type": "table", "rows": [["$n$", "1", "2", "3"], ["$t_{n}$", "5", "8", "11"]]}
{"type": "table", "header": false, "rows": [["Line 1", "$2x + 6 = 10$"], ["Line 2", "$2x = 16$"]]}
{"type": "row", "figures": [{"type": "polar", "title": "A", "curves": ["r = 3"]}, {"type": "polar", "title": "B", "curves": ["r = 3 sin θ"]}]}
```

- `plane`: `x` and `y` are ranges. Also `cell` (size of one square, in points), `grid`, `axes`, `numbers` (true or false), `complex` (true names the axes Re and Im), `title`.
- `"size": [width, height]` stretches a `plane` to fit, for a graph that is much taller than it is wide. It has no squares then. `from` and `to` stop a curve at the ends of an interval. `"names": ["t", "h"]` renames the axes.
- `polar`: also `size` (width in points), `unit` (what one ring is worth), `labels`, `title`.
- `normal`: a bell curve. `shade` is like `"X < 87"`, `"60 < X < 70"`, or a list: `["z < -2", "z > 2"]`. `area` writes how big it is. Also `size` (width in points), `title`.
- `venn`: two circles that overlap. `shade` is `both` (default), `either` or `none`.
- `table`: `"header": false` when the first row is not a heading, like the lines of someone's work.
- A point can have `"side"`: `left`, `above` or `below`, when its label would sit on the graph. Label every point that the answer names.
- An arrow can also have `color`, `dashed`, and `"side": "right"` to move its label to the other side.
- A curve can be `{"of": "y = 2x", "color": "green"}`. Colors: red, blue, green, orange, gray, black. A polar curve can have `"turns": 2`.
- `row`: also `per_line` (default 4).
- An empty grid is a `plane` or `polar` with nothing on it, and an empty table has `""` in the cells to fill in. A step in the key has to show it finished.
- In the key, a figure up to about 200 points wide fits in a column, and one up to 280 is made a bit smaller. A wider one takes the whole page. On the test, a figure that is too wide for its place is made smaller.
- Labels and titles can have math in them: `"z_{1}"` or `"$y = x^{2}$"`.
