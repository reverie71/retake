# Calculus and statistics

Read this only when the test has calculus, statistics or probability in it.

Set `"angles": "radians"` for the whole test when there is calculus with trig functions.

## How to write it
| Write | For |
|---|---|
| `f'(x)` `y''` `dy/dx` `d^{2}y/dx^{2}` | derivatives |
| `d/dx(x^{2} + 1)` | the derivative of something, in brackets |
| `∫ (2x + 1) dx` `∫_{0}^{3} x^{2} dx` | integrals. The inside needs brackets when it has more than one term |
| `[x^{3}/3]_{0}^{3}` | the value at the top minus the value at the bottom |
| `lim_{x→2} (x^{2} - 4)/(x - 2)` `lim_{x→0^{+}} 1/x` `lim_{x→∞} 3/x` | limits |
| `P(X < 85)` `P(60 ≤ X ≤ 70)` `P(z > 1.5)` | probabilities. `z` is the standard normal |
| `P(A ∩ B)` `P(A | B)` `P(Drives | Senior)` `P(not A)` | probabilities of events. A name can be a word |
| `x̄` `ŷ` `p̂` `μ` `σ` `E(X)` `z*` `C(5, 2)` `5!` `95%` | statistics |

## derivative
Compares the answer with the slope of the function at several x's.

```json
{"ask": "Find $f'(x)$ if $f(x) = x^{2}e^{3x}$.", "answer": "$f'(x) = xe^{3x}(2 + 3x)$", "check": {"type": "derivative", "of": "f(x) = x^{2}e^{3x}"}}
```
```json
{"ask": "Find the slope of $y = ln(x^{2} - 3)$ at $x = 2$.", "answer": "$4$", "check": {"type": "derivative", "of": "y = ln(x^{2} - 3)", "at": "x = 2"}}
```
```json
{"ask": "Find $dy/dx$ if $x^{3} + y^{3} = 6xy$.", "answer": "$dy/dx = (2y - x^{2})/(y^{2} - 2x)$", "check": {"type": "derivative", "of": "x^{3} + y^{3} = 6xy"}}
```
```json
{"ask": "Find the tangent line to $x^{2} + y^{2} = 25$ at $(3, 4)$.", "answer": "$y = -(3/4)x + 25/4$", "check": {"type": "derivative", "of": "x^{2} + y^{2} = 25", "at": "(3, 4)", "tangent": true}}
```

- `of`: a function, an expression, or a curve with x and y in it. `for`: the letter, if it isn't x. `"order": 2` for the second derivative.
- `at`: where to find the slope. For a curve it needs the whole point.
- `"tangent": true` or `"normal": true`: the answer is that line, at `at`.

## integral
Without ends, it takes the derivative of the answer, and wants `+ C`. With ends, it works out the number.

```json
{"ask": "Find $∫ 3x^{2}√(x^{3} + 1) dx$.", "answer": "$(2/3)(x^{3} + 1)^{3/2} + C$", "check": {"type": "integral", "integral": "∫ 3x^{2}√(x^{3} + 1) dx"}}
```
```json
{"ask": "Find $∫_{1}^{4} (2x - 3) dx$.", "answer": "$6$", "check": {"type": "integral", "integral": "∫_{1}^{4} (2x - 3) dx"}}
```

- `∫ 1/x dx` is `ln|x| + C`, with the bars.
- `"does_not_exist": true` when it diverges. The answer says so in words.

## Limits
Use `value`.

```json
{"ask": "Find $lim_{x→3} (x^{2} - 9)/(x - 3)$.", "answer": "$6$", "check": {"type": "value", "expression": "lim_{x→3} (x^{2} - 9)/(x - 3)"}}
```
```json
{"ask": "Find $lim_{x→0} |x|/x$.", "answer": "It does not exist", "check": {"type": "value", "expression": "lim_{x→0} |x|/x", "does_not_exist": true}}
```

## Using derivatives
| Problem | Check |
|---|---|
| Critical numbers | `solve` with `"given": "f(x) = ..."` and `"equation": "f'(x) = 0"` |
| Increasing, decreasing | `inequality` with `"f'(x) > 0"` |
| Concave up, concave down | `inequality` with `"f''(x) > 0"` |
| Mean Value Theorem | `solve` for `c`, with `"f'(c) = (f(5) - f(1))/(5 - 1)"` and an `interval` |
| Maximum or minimum from a to b | `find`, with the words below |
| Optimization | `find`, with your own function in `given` |
| Area, volume, average value | `value` with `compute`, like `"π∫_{0}^{4} (√x)^{2} dx"` |

```json
{"ask": "Find the critical numbers of $f(x) = x^{3} - 12x$.", "answer": "$x = 2$ and $x = -2$", "check": {"type": "solve", "given": "f(x) = x^{3} - 12x", "equation": "f'(x) = 0"}}
```
```json
{"ask": "Find the maximum and minimum of $f(x) = x^{3} - 3x$ on $0 ≤ x ≤ 3$.", "answer": "Maximum $18$, minimum $-2$", "check": {"type": "find", "given": "f(x) = x^{3} - 3x", "find": ["maximum of f from 0 to 3", "minimum of f from 0 to 3"]}}
```

`find` understands these words, for any function in `given`:
- `maximum of f from a to b`, `minimum of f from a to b`
- `where f is largest from a to b`, `where f is smallest from a to b`
- `where f has a local maximum`, `local maximum of f` (the y), and the same with `minimum`
- `where f has an inflection point`

## Differential equations and initial values
Use `fits`. The answer is a function.

```json
{"ask": "Find $F(x)$ if $F'(x) = 6x^{2} - 2$ and $F(1) = 5$.", "answer": "$F(x) = 2x^{3} - 2x + 5$", "check": {"type": "fits", "equations": ["F'(x) = 6x^{2} - 2", "F(1) = 5"]}}
```
```json
{"ask": "Solve $dy/dx = 2xy$ with $y(0) = 3$.", "answer": "$y = 3e^{x^{2}}$", "check": {"type": "fits", "equations": ["dy/dx = 2xy", "y(0) = 3"]}}
```

When the question asks for a number at the end, like "how high is it at $t = 3$?", use `value` with the change added to the start.

```json
{"ask": "A drone's height changes at $h'(t) = 6t - 4$ meters per second. At $t = 1$ it is $5$ meters high. How high is it at $t = 3$?", "answer": "$21$ meters", "steps": [{"work": "h(t) = ∫ (6t - 4) dt = 3t^{2} - 4t + C"}, {"work": ["h(1) = 3 - 4 + C = 5", "C = 6"]}, {"work": "h(3) = 3(3)^{2} - 4(3) + 6 = 21"}], "check": {"type": "value", "compute": "5 + ∫_{1}^{3} (6t - 4) dt"}}
```

## rates
Related rates. Give the equations between the letters, and what is known at that moment.

```json
{"ask": "A $10$ ft ladder slides down a wall. Its bottom moves away at $2$ ft/s. How fast is the top falling when the bottom is $6$ ft from the wall?", "answer": "$dy/dt = -3/2$ ft/s", "check": {"type": "rates", "equations": "x^{2} + y^{2} = 100", "given": ["x = 6", "dx/dt = 2"], "find": "dy/dt"}}
```

- `equations` can be a list: `["V = (1/3)πr^{2}h", "r = h/2"]`. `constant`: letters that don't change.
- Use the letters h, l, r to z, A, P, Q, S, V or θ, so that `dh/dt` can be read.
- "How fast is it falling" asks for a positive number. Then write the answer like `It falls at $3/2$ ft/s, because $dy/dt = -3/2$`, with `"find": ["|dy/dt|", "dy/dt"]`.

## stats
Works from the data.

```json
{"ask": "Find the mean and the sample standard deviation of 2, 4, 9.", "answer": "Mean $5$, standard deviation $s ≈ 3.61$", "check": {"type": "stats", "data": [2, 4, 9], "find": ["mean", "sample standard deviation"], "round": 2}}
```
```json
{"ask": "Find the line of best fit for $(1, 2)$, $(2, 3)$, $(3, 5)$, $(4, 6)$.", "answer": "Slope $1.4$, intercept $0.5$", "check": {"type": "stats", "x": [1, 2, 3, 4], "y": [2, 3, 5, 6], "find": ["slope", "intercept"]}}
```

- `find` for `data`: `mean`, `median`, `mode`, `range`, `sum`, `count`, `min`, `max`, `Q1`, `Q3`, `IQR`, `outliers`, `sample standard deviation`, `population standard deviation`, `sample variance`, `population variance`.
- `find` for `x` and `y`: `slope`, `intercept`, `correlation`. For `["slope", "intercept"]` the answer can also be the whole line: `$ŷ = 1.4x + 0.5$`.
- Q1 and Q3 leave the middle number out, like a TI-84. Outliers are more than 1.5 IQRs away. If the class does it another way, use `value` with `compute`.
- Say in the problem whether the data is a sample or a population.
- For a standard deviation, the key shows each square, not only their sum. The formula is `s = √((Σ(x - x̄)^{2})/(n - 1))`.
- Say why a sample divides by n - 1: its numbers are closer to their own mean than to the real one, so their squares add up to too little. A small case: a sample of 1 number has distance 0 from its own mean. Dividing by 1 says there is no spread, and dividing by 0 says you can't tell, which is true.

## probability
A normal distribution, a binomial one, or events like A and B.

```json
{"ask": "Scores are normal with mean $75$ and standard deviation $8$. What part of the scores is below $87$?", "answer": "$0.9332$", "check": {"type": "probability", "mean": 75, "sd": 8, "find": "P(X < 87)", "round": 4}}
```
```json
{"ask": "Scores are normal with mean 500 and standard deviation 100. What score is at the 90th percentile?", "answer": "$x ≈ 628$", "check": {"type": "probability", "mean": 500, "sd": 100, "where": "P(X < x) = 0.9", "round": 0}}
```
```json
{"ask": "$P(A) = 0.5$, $P(B) = 0.4$ and $P(A ∪ B) = 0.7$. Find $P(A ∩ B)$.", "answer": "$0.2$", "check": {"type": "probability", "given": ["P(A) = 0.5", "P(B) = 0.4", "P(A ∪ B) = 0.7"], "find": "P(A ∩ B)"}}
```
```json
{"ask": "A fair coin is flipped $5$ times. Find the probability of exactly $3$ heads.", "answer": "$5/16$", "check": {"type": "probability", "n": 5, "p": 0.5, "find": "P(X = 3)"}}
```

- Say how to look it up: with a calculator, or with a table that the class has. The key shows the area in a `normal` figure.
- In a binomial problem, the first step says what n, k and p are.
- A normal probability that becomes the p of a binomial takes two checks in a list. Give both numbers in the answer.
- Pick numbers where z has exactly 2 decimals, so a table and a calculator give the same answer.
- A number from a table is rounded, so it takes `≈`: `P(z < 1.25) ≈ 0.8944`.
- For events, `find` can be `P(A ∪ B)`, `P(A | B)`, `P(not A ∩ B)` and so on, with up to four events. Add `"independent": true` when the problem says so.
- For everything else (counting people in a table, expected value, a confidence interval) use `value` with `compute`: `"0.1/0.4"`, or `"(75 - 1.96 · 6/√36, 75 + 1.96 · 6/√36)"`.
- It can't work out t, chi-square or F probabilities. Use `none` for those, and say so.

# Steps in calculus

x stands for several numbers at once in the steps.
- `f'(x) = 3x^{2} - 12` has to be true for every x.
- `3x^{2} - 12 = 0` is an equation. The next `x = 2` has to solve it.
- After `x = 2`, lines like `y = 5` are read at x = 2. To change the ends of an integral: `x = 1 ⇒ u = 2`.
- `u = x^{2}` and `du = 2x dx` can be used in the lines after them. So can `u'`, `v'`, `du` and `dv`.
- `C` can be any constant, until a line like `C = 3`.
- Write each limit in full on every line: `lim_{x→3} (x + 3) = 6`, not `x + 3 = 6`.
