# Subject guides

What good examples, interactives and traps look like in different subjects. Read the section that fits the book; mix sections for cross-subject books.

## Mathematics

- **Examples:** a fully worked calculation per technique, then a word problem, then an exam-style multi-part question. Number every step; one algebraic move per step, with `why` naming the rule used ("product rule", "divide both sides by $x$, allowed because $x > 0$"). Link steps to the topic where the rule was taught.
- **Detailed level:** show the "obvious" algebra textbooks skip (expanding brackets, cancelling, sign changes).
- **Interactives:** `plot` with parameters (how $a$, $b$, $c$ change a parabola; tangent lines; Riemann sums as the number of strips grows); `calc` for formulas (quadratic roots, compound interest, area and volume); stepper `text` view for long derivations.
- **Patterns and tricks:** question shapes ("if you see $\int f'(x)/f(x)\,dx$, the answer is $\ln|f(x)|$"), sanity checks (units, sign, limiting cases), quick estimates.
- **Traps:** sign errors, dropping the $+C$, dividing by something that can be zero, confusing $\sin^{-1}$ with $1/\sin$.
- Verify every answer with Python (`sympy` for algebra and calculus, `fractions` for exact arithmetic).

## Computer science: algorithms and data structures

- **Examples:** a trace on a small input (the array after each pass, the tree after each insert), a count (comparisons, swaps, recursive calls), and an analysis (best, worst and average case with a derivation).
- **Interactives:** a `stepper` for every algorithm a student must trace in an exam: sorting (bars), searching (cells), heaps and BSTs (tree), graphs (graph view: BFS, DFS, Dijkstra, Prim, Kruskal), DP tables (cells with several rows), recursion (text view of the call stack). Give it pseudocode in the textbook's notation, a trace table with the columns an exam answer needs, and presets named after the person's practice questions.
- **Patterns:** "nested loops multiply", "halving gives $\log n$", "choose the sort by the data (nearly sorted → insertion; small key range → counting)".
- **Traps:** off-by-one indexing (0- versus 1-based: match the person's textbook and set `base`), stability, best-case claims that need an early-exit flag.
- Run every algorithm on every example in code and copy the traces from the output.

## Programming (a language or framework)

- **Examples:** read-the-code ("what does this print?"), fix-the-bug, and write-the-function, each with the output shown.
- **Code blocks:** real `lang`, `highlight` on the lines being discussed, short lines. Put the expected output in a `code` block with `lang: "output"`.
- **Interactives:** stepper `text` or `cells` view tracing variables line by line (a "memory table"); `calc` for things like bit operations or number bases.
- **Quizzes:** "what is printed", "which line raises an error", "pick the correct fix".
- Run every snippet and paste its real output; never guess output.

## Physics

- **Examples:** set out every numerical problem as **given → find → formula → substitute (with units) → answer (with units and sensible significant figures)**, one step each.
- **Interactives:** `plot` for motion graphs, waves, decay and circuits (RC charging); `calc` for formula exploration with units; custom SVG widgets for vectors, rays and optics, projectile paths and field lines.
- **Traps:** unit conversions, sign conventions (take up as positive), vector versus scalar, degrees versus radians.
- Check numerical answers in Python, including the units.

## Chemistry

- **Examples:** stoichiometry and mole calculations as step chains, equilibrium (ICE tables in a `table` block), mechanism explanations stage by stage.
- **Interactives:** a stage-based custom widget for mechanisms and bond formation (see `widgets.md`), `plot` for titration curves, rate laws and Maxwell–Boltzmann distributions, `calc` for pH, dilution and gas laws.
- **Notation:** write formulas with TeX: `$\mathrm{H_2SO_4}$`, `$\mathrm{Fe^{3+}}$`, arrows `$\rightarrow$`, `$\rightleftharpoons$`.
- **Traps:** unbalanced equations, limiting reagent, significant figures, charge balance.

## Biology and medicine

- Mostly concepts and processes: use clear sequences (`steps` without maths), comparison `table`s (mitosis versus meiosis), labelled `svg` diagrams, and plenty of flashcards for terms.
- **Examples:** data-interpretation questions (read a graph, explain an experiment), genetics crosses (Punnett squares as tables, probabilities computed step by step).
- **Interactives:** stage-based widgets for processes (cell division, action potential), `calc` for Hardy–Weinberg or dilutions, `plot` for population growth and enzyme kinetics.
- Medical content: stick closely to cited, authoritative sources and add a note that the book is for study, not clinical decisions.

## Statistics, economics, finance

- **Examples:** compute by hand step by step (mean, standard deviation, a hypothesis test with every stage named), then interpret the result in words.
- **Interactives:** `plot` of distributions with parameter sliders (normal $\mu$ and $\sigma$, binomial $n$ and $p$), supply and demand curves with sliders for shifts, `calc` for loans, NPV and elasticity.
- **Traps:** confusing population and sample formulas, one- versus two-tailed tests, correlation versus causation, nominal versus real values.

## Theory subjects: history, law, literature, languages, social sciences

There are no "problems" here, so solved examples become **model answers**:

- `basic`: a short definition or identification answer.
- `standard`: an explain or describe answer, as steps that build a paragraph (point → evidence → explanation).
- `exam`: an essay or case answer, as steps that form the plan (introduction / argument 1 with evidence / counter-argument / conclusion) with `why` explaining what earns marks.

Other tools: comparison tables, timelines (a `table` with dates, or an `svg`), cause-and-effect chains as `steps`, flashcards for dates, cases, terms and vocabulary, and `short` questions with marking points copied from mark schemes when available. Languages: example sentences with translation, grammar patterns as `pattern` callouts, common mistakes as `mistake` callouts. Law: case name → facts → issue → held → principle.

Linking still matters: connect later events, cases and concepts to the earlier ones they depend on.
