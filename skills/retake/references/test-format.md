# test.json

```json
{
  "title": "Quiz 3 Practice",
  "angles": "degrees",
  "misses": [
    {"id": "negative", "what": "Taking out a negative without flipping every sign", "source": "Quiz 3, problem 1", "original": "$-3x^{2} + 12x + 15$"}
  ],
  "problems": [
    {
      "title": "Factoring out a negative",
      "lead": "Factor completely.",
      "note": "When the first term is negative, take out a negative. Every sign inside flips.",
      "columns": 2,
      "parts": [
        {
          "ask": "$-2x^{2} - 6x + 56$",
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
| `subtitle` | Optional line under the title |
| `angles` | `degrees` (default) or `radians` |
| `misses` | `id`, `what` (plain words, printed in the key), `source`, `original` (the problem they missed; the checker makes sure it isn't reused), `wrote` (what they wrote, like `"$(x - 4)^{2}$ for $x^{2} - 16$"`, printed in the key) |
| `avoid` | Optional list of old problems, with their math between `$ $`, that must not repeat |
| `problems` | The problems, in order |

## Problem
| Key | |
|---|---|
| `title` | Shown in the key only |
| `lead` | Instructions for all its parts |
| `note` | The rule to remember, shown in the key only. The script does not check it |
| `columns` | How many parts sit side by side on the test (default 1) |
| `figure` | A figure for the whole problem |
| `parts` | One or more parts. They are labeled a, b, c when there are two or more |

## Part
| Key | |
|---|---|
| `ask` | The question |
| `room` | Blank space under it, in points (72 is an inch; default 60) |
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
| `why` | The reason, in small text under the work |
| `heading` | A small heading, for a part with several cases. Numbering starts again after it |
| `note` | A sentence with no step number |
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
| `2 · 3` `12 ÷ 4` `6/7 · 2/3` | times and divide. The fractions on each side of a dot stay separate |
| `±√7` `≈` `≤` `≥` `≠` | |
| `log_{2} 8` `log x` `ln x` `sin 30°` `sin^{2} x` `tan^{-1}(3/4)` | functions. `log` alone is base 10 |
| `f(x)` | a function, once the check defines it |
| `⟨3, 4⟩` `⟨5, 30°⟩` | a vector by parts, or by length and direction |
| `(3, 4)` `(5, 30°)` | a point, or a polar point |
| `3 + 4i` | a complex number |
| `π` `θ` `∞` `…` | |

Absolute value and magnitude use plain bars: `|x - 4|`, `|v|`.

If something is unclear, like `sin xy` or `12 ÷ 3x`, the checker asks for brackets.

## Figures
Graphs are drawn from the same equations that get checked.

```figures
{"type": "plane", "x": [-6, 6], "y": [-4, 4], "curves": ["y = x^{2} - 3"], "points": [{"at": [2, 1], "label": "P"}]}
{"type": "plane", "x": [-6, 6], "y": [-2, 5], "arrows": [{"label": "u", "vec": [-4, 4]}, {"label": "v", "vec": [3, 1], "from": [1, 1]}]}
{"type": "polar", "rings": 4, "curves": ["r = 4 cos θ"], "points": [{"at": ["3", "120°"], "label": "A"}]}
{"type": "normal", "mean": 75, "sd": 8, "shade": "X < 87"}
{"type": "table", "rows": [["$n$", "1", "2", "3"], ["$t_{n}$", "5", "8", "11"]]}
{"type": "row", "figures": [{"type": "polar", "title": "A", "curves": ["r = 3"]}, {"type": "polar", "title": "B", "curves": ["r = 3 sin θ"]}]}
```

- `plane`: `x` and `y` are ranges. Also `cell` (size of one square, in points), `grid`, `axes`, `numbers` (true or false), `complex` (true names the axes Re and Im), `title`.
- `polar`: also `size` (width in points), `unit` (what one ring is worth), `labels`, `title`.
- `normal`: a bell curve. `shade` is like `"X < 87"`, `"60 < X < 70"`, or a list: `["z < -2", "z > 2"]`. Also `size` (width in points), `title`.
- An arrow can also have `color`, `dashed`, and `"side": "right"` to move its label to the other side.
- A curve can be `{"of": "y = 2x", "color": "green"}`. Colors: red, blue, green, orange, gray, black. A polar curve can have `"turns": 2`.
- `row`: also `per_line` (default 4).
