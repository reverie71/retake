# Checks

For derivatives, integrals, limits, statistics and probability, also read `calculus-and-stats.md`.

Each part has a `check`. The script works the answer out from the problem and compares it with `answer`. It never uses the key to find the answer.

It reports one of these for each part:

| Result | Meaning |
|---|---|
| worked out from the problem | The strongest. The math in the check is printed in the problem |
| math checked, read the setup | The math is right, but you turned the words into math. Read it against the problem |
| the answer works, others not ruled out | It fits the problem. Make sure there isn't a second answer |
| not checked | Work it twice by hand |

To get the strongest result, copy the math in the check exactly as `ask` or `lead` prints it.

Every number in the answer needs a check. If a part has several answers, use a list of checks and say which answers each one is about: `"answer": 1` is the first `$ $` in the answer, `"answer": [2, 3]` the next two.

## solve
Finds every solution of an equation and compares. It catches missing, extra and extraneous ones.

```json
{"ask": "Solve $√(3x + 10) = x$.", "answer": "$x = 5$ ($x = -2$ is extraneous)", "check": {"type": "solve", "equation": "√(3x + 10) = x", "rejected": "-2"}}
```
```json
{"ask": "Solve $2 sin θ = 1$ for $0° ≤ θ < 360°$.", "answer": "$θ = 30°$ and $θ = 150°$", "check": {"type": "solve", "equation": "2 sin θ = 1", "for": "θ", "interval": [0, 360]}}
```
```json
{"ask": "Solve $3^{x} = 20$ to the nearest hundredth.", "answer": "$x ≈ 2.73$", "check": {"type": "solve", "equation": "3^{x} = 20", "round": 2}}
```
```json
{"ask": "The curve $f(x) = (x^{2} + k)^{3}$ has slope $96$ at $x = 1$, and $k > 0$. Find $k$.", "answer": "$k = 3$", "check": {"type": "solve", "for": "k", "given": "f(x) = (x^{2} + k)^{3}", "equation": "f'(1) = 96", "interval": [0, 50], "rejected": "-5"}}
```
```json
{"ask": "Solve $√(x + 5) = -3$.", "answer": "No solution", "check": {"type": "solve", "equation": "√(x + 5) = -3", "no_solution": true, "rejected": "4"}}
```

- `for`: the letter, if it isn't x. `given`: values of other letters, like `"a = 3"`.
- `rejected`: numbers the key throws out. Any other number that solves a line in the steps but not the problem is marked WRONG.
- When the situation rules out a solution, like a time before 0, give both: `"interval": [0, 50], "rejected": "-1"`. The steps can then still say `t = 4` or `t = -1`. If the time has no end, pick one that is big enough.
- It looks from -50 to 50, or further when the answer is bigger. The end of an `interval` is left out unless `"include_end": true`.
- Write each solution as `$x = ...$`. A number with its unit, like `$5$ m`, works too, and so do complex solutions of a polynomial, like `$x = -2 ± 3i$`.

## inequality
The answer has to be true for the same numbers, edges included.

```json
{"ask": "Solve $5 - 3x ≥ -4$.", "answer": "$x ≤ 3$", "check": {"type": "inequality", "inequality": "5 - 3x ≥ -4"}}
```
```json
{"ask": "Solve $x^{2} - 2x - 3 > 0$.", "answer": "$x < -1$ or $x > 3$", "check": {"type": "inequality", "inequality": "x^{2} - 2x - 3 > 0"}}
```
```json
{"ask": "Find the domain of $f(x) = 1/(x - 4)$.", "answer": "$x ≠ 4$", "check": {"type": "inequality", "inequality": "x - 4 ≠ 0"}}
```

- Between two numbers is one line: `$-2 < x ≤ 5$`. Interval notation goes outside the `$ $`.
- The answer can also be `All real numbers`, `All real numbers except $x = 4$` or `No solution`.

## equal
For simplify, factor, expand and rewrite. Compares at random values, and checks the form. It takes an equation too: a circle or a line in another form, r and θ turned into x and y, or "solve for $h$".

```json
{"ask": "Factor $-5x^{3} + 20x$ completely.", "answer": "$-5x(x - 2)(x + 2)$", "check": {"type": "equal", "expression": "-5x^{3} + 20x", "form": "factored"}}
```
```json
{"ask": "Write $2 log x + log y$ as one log.", "answer": "$log(x^{2}y)$", "check": {"type": "equal", "expression": "2 log x + log y", "form": "single_log", "assume": "positive"}}
```
```json
{"ask": "Write $x^{2} + y^{2} - 4x + 6y = 3$ in center-radius form.", "answer": "$(x - 2)^{2} + (y + 3)^{2} = 16$", "check": {"type": "equal", "expression": "x^{2} + y^{2} - 4x + 6y = 3"}}
```

- `form` (one or a list): `factored`, `expanded`, `lowest_terms`, `simple_radicals`, `no_radical_in_denominator`, `no_variable_in_denominator`, `no_negative_exponents`, `single_log`. Give one whenever the problem asks for a form, like "factor completely". `"form": []` means any form will do.
- With an equation, look at the form yourself: the script checks only that it says the same.
- An answer can end with `$x ≠ 2$`. The expression has to be undefined there.
- Use `"assume": "positive"` when the problem says the letters are positive, or has logs or even roots of letters.

## value
One number. Use `expression` for math that is printed in the problem, and `compute` for your own setup of a word problem.

```json
{"ask": "Find the exact value of $sin 60° · cos 30°$.", "answer": "$3/4$", "check": {"type": "value", "expression": "sin 60° · cos 30°"}}
```
```json
{"ask": "A \\$40 shirt is 15% off. What is the sale price?", "answer": "$34$ dollars", "check": {"type": "value", "compute": "40 - 0.15(40)"}}
```

- `round`: how many decimal places the answer should have. `0` is a whole number. `form` works here too.

## find
Works out things from functions, vectors, points or complex numbers that the problem gives.

```json
{"ask": "Let $f(x) = x^{2} - 3x$. Find $f(-2)$.", "answer": "$10$", "check": {"type": "find", "given": "f(x) = x^{2} - 3x", "find": "f(-2)"}}
```
```json
{"ask": "Find the magnitude and direction of $v = ⟨-3√3, -3⟩$.", "answer": "Magnitude $6$, direction $210°$", "check": {"type": "find", "given": "v = ⟨-3√3, -3⟩", "find": ["|v|", "direction of v"]}}
```

```json
{"ask": "Find the inverse of $f(x) = x^{2} + 1$ for $x ≥ 0$.", "answer": "$f^{-1}(x) = √(x - 1)$", "check": {"type": "find", "given": "f(x) = x^{2} + 1", "find": "inverse of f"}}
```

- One answer for each thing in `find`, in the same order. `round` works here too.

## fits
Puts the answer into every equation or condition. Use it for systems, lines through points, and "find a number so that".

```json
{"ask": "Solve $2x + y = 7$ and $x - y = 2$.", "answer": "$x = 3$, $y = 1$", "check": {"type": "fits", "equations": ["2x + y = 7", "x - y = 2"]}}
```
```json
{"ask": "Find the line with slope $-2$ through $(3, 1)$.", "answer": "$y = -2x + 7$", "check": {"type": "fits", "equations": ["y(3) = 1", "y(4) - y(3) = -2"]}}
```

- Two solutions are written `$x = 1$, $y = 2$ or $x = 2$, $y = 1$`, or as points: `$(1, 2)$ and $(2, 1)$`.

## point
The same place, written another way.

```json
{"ask": "Write $(-3, 50°)$ with $r > 0$ and $0° ≤ θ < 360°$.", "answer": "$(3, 230°)$", "check": {"type": "point", "given": "(-3, 50°)", "forms": [["r > 0", "0° ≤ θ < 360°"]]}}
```

- `forms`: the conditions for each answer, in order.
- `"choices": true` for "which of these are the same point?", when `ask` lists the points.

## sequence
```json
{"ask": "Find a formula for $7$, $11$, $15$, $19$, ...", "answer": "$t_{n} = 4n + 3$", "check": {"type": "sequence", "given": {"terms": ["7", "11", "15", "19"]}, "find": "formula"}}
```
```json
{"ask": "$t_{1} = 5$ and $t_{n} = 2t_{n-1} - 3$. Find the next three terms.", "answer": "$7$, $11$, $19$", "check": {"type": "sequence", "given": {"rule": "t_{n} = 2t_{n-1} - 3", "start": "t_{1} = 5"}, "find": "terms", "which": [2, 3, 4]}}
```

- `given` has `terms`, a `formula`, or a `rule` with its `start`. Terms can have letters in them, like `"8x - y"`. Add `"first": 0` if the terms start at 0.
- `find` is `formula`, `rule` (the answer gives the first term and the rule), `terms` or `sum` (with `which`), `which` (the first term where `where` is true, like `"t_{n} > 1000"`), or `kind` (arithmetic, geometric or neither).
- For "find a formula, then find which term is 385", use both checks, `formula` first.
- When the problem gives only two terms, like $t_{4} = 11$ and $t_{9} = -14$, use `fits` with those two equations.

## match
Match equations to graphs titled A, B, C in a `row` figure. The answer is written `(i) B, (ii) A`.

`{"type": "match", "equations": {"i": "r = 3 sin θ", "ii": "r = 3"}}`

## none
`{"type": "none", "why": "asks for a sketch"}`. The key tells the student it wasn't checked.

# Steps

Every equation in `answer` and in the `work`, `why` and `note` of a step is checked too. The `note` of a whole problem is not, and neither is a number that stands alone in a sentence, like "the slope is $3$".
- When you solve an equation, the lines of a step have to keep every solution: `x = 3` needs `x = -2` next to it. If a step is about one case, add `"only": ["3"]`.
- In a `why`, "either $x - 3 = 0$ or $x + 2 = 0$" is read as two cases, and "at $x = 4$" as a place. A place that isn't a solution is listed as not checked.
- In an inequality, each step has to be true for the same numbers as the problem.
- `m = 4` gives m a value for the lines after it.
- A wrong equation can appear only in `watch`. To say what someone's wrong line means, leave out the equals sign: "line 2 is about $log_{2}(8x)$, not $log_{2}(x + 8)$".
- An equation listed as not checked has a letter with no value. Give it one with `let`, or check it by hand. In `m = (y_{2} - y_{1})/(x_{2} - x_{1}) = (7 - 3)/(4 - 2) = 2` only the formula is left over.

# When something is marked WRONG

1. Work the problem again without looking at the key.
2. If the key was wrong, fix the key, its steps and its `watch`.
3. If the check was wrong, fix the check so it matches the problem. Never edit it just to match the answer.
4. If the math is right, write the same thing another way: one equation per line, words outside the `$ $`, or `≈` for a rounded number.
5. If it still disagrees, use `none`, and say why.
