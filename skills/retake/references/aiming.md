# Aiming at a mistake

## Name the mistake

Find the first wrong line, then say what was done, not which topic it was.

| Too vague | Say this |
|---|---|
| Factoring | Taking out a negative without flipping every sign |
| Logs | Turning log(a + b) into log a + log b |
| Trig equations | Stopping at the first angle and missing the second |
| Chain rule | Taking the derivative of the outside and forgetting to multiply by the derivative of the inside |
| Standard deviation | Dividing by n for a sample instead of n - 1 |
| Careless | Dropping the minus when copying the next line |

Sort each one:
- **Slip**: they did the same step right somewhere else. Aim with 2 parts.
- **Gap**: they did it wrong every time, or left it blank. Aim with 3 parts, from easier to harder, and write longer reasons in the key.
- **Unfinished**: right so far, but it stopped early (not factored completely, one solution of two). Aim with parts where stopping early looks finished.
- **Misread**: they answered a different question. Aim with the same kind of wording.

If the same mistake shows up in two topics, list it once and practice it in both.

## Write a problem that catches it

1. Work out what the student would write if they made the mistake again.
2. Change the numbers until that wrong answer is different from the right one and still looks reasonable. If the mistake makes no difference to the answer, the problem doesn't test it.
3. Put that wrong answer in `watch`, with the reason it is wrong.

For each mistake, make the parts different from each other:
- one that looks like the problem they missed, with new numbers
- one where it hides inside another topic from the same test
- one where the usual shortcut fails, such as an extraneous answer that is positive

## Make it hard to pass by luck

Before you write the key, read the answers in a row and look for a pattern. Change the numbers when a student could get several parts right without knowing the rule:
- The same thing always wins. If the maximum is always at the right end, put one at the left end.
- A number hides the step. If the bottom of every integral becomes 0, nobody has to subtract it.
- Every part has the same shape. For the chain rule, if every inside is $x^{2}$ plus a number, the student only learns to put an $x$ in front. Use an inside like $x^{2} + 3x$ or $5 - 2x$, and a root as well as a power.
- Two answers next to each other are the same, or a wrong answer in one part is the right answer in the next.
- A wrong shortcut gives the right answer too. If P(A) · P(B) happens to be P(A ∩ B), a student who multiplies looks right. Try every wrong way you can think of.
- One part does the first step for the next one. Ask for the last thing only, at least once.

Let the student decide what to do. If the method depends on one word, like "sample", have at least one part that describes the situation without that word: "10 apples picked at random from the harvest. Estimate the standard deviation of the whole harvest."

In a full test, have at least one part that works backward, like finding $P(A ∩ B)$ from $P(A ∪ B)$. 

A "find the mistake" problem prints the mistake, so it can give the other parts away. Keep it away from the parts that practice the same thing. Show two students' work and ask about each one, or don't say that the answer is wrong. Sometimes both are right.

Practice the decision and not the arithmetic. If the mistake is dividing by the wrong number, one or two full standard deviations are enough. After that, describe three situations and ask only what to divide by, and why.

If the graded problem made the student find a number, like 1/4 from "4 choices each", don't hand it over in every new part.

Don't put the topics in the same order as the graded work.

## The part without the trap

Mix in a part where the trap is not there, when a student could pass by always doing the same thing. An example is one perfect square among differences of squares. Give that part `"contrast": "id"`, not `"aims": "id"`. It doesn't count as practice, because the mistake does no harm there.

To tell them apart, do the part once with the mistake. Wrong answer: `aims`. Right answer: `contrast`. One part can aim at one mistake and be the contrast for another.

## Keep it fair

- Match the class: its words, its notation, and whether a calculator is allowed.
- Match how hard the graded work was. One or two parts can go a step past it, not all of them.
- Don't use a method the class hasn't covered. With graded work, ask if you aren't sure. In a quick start, use the most common one and say so when you hand it over.
- Use numbers that could be real in the situation.
- Don't tell the student in the test which mistake a part is about. Bold on the deciding word tells them, and so does "find all the times" when the mistake is stopping at one. With more than one mistake, don't put three parts with the same trick in a row.
- In a full test, the last problem mixes the mistakes, so the student has to notice which one is coming.
