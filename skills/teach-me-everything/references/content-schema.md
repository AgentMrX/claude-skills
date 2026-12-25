# Content schema

Everything the engine shows comes from JSON. This file lists every field. `examples/algorithms-basics/` uses nearly all of them.

## Contents
1. Inline markup (used in every text field)
2. book.json
3. Topic files
4. Blocks
5. Steps (worked solutions)
6. Examples
7. Questions
8. Flashcards, key points, formulas
9. Test pattern
10. Common validator errors

## 1. Inline markup

Any text field (`text`, `simple`, `detailed`, `eli5`, `problem`, `q`, `why`, option text, card faces…) accepts:

| Write | Shows |
|---|---|
| `**bold**`, `*italic*` | bold, italic |
| ```` ``` ```` on its own line, code, ```` ``` ```` | a code block inside a `problem`, a `q` or any longer text; add the language after the first marks (```` ```python ````) |
| `` `code` `` | inline code, shown as typed: `[[…]]`, `[^…]` and `$` inside it are not links, citations or math, so `` `df[['a', 'b']]` `` is fine |
| `$x^2 + \frac{a}{b}$` | inline math (KaTeX) |
| `$$\sum_{i=1}^n i$$` on its own paragraph | display math |
| `[[topic-id]]` | link chip "Chapter 3: Title" (the word follows `meta.unitName`) |
| `[[topic-id#block-id]]` | link to a specific block, labelled with the block's `label` or `title` |
| `[[topic-id\|custom words]]` | link with your own words |
| `[^source-id]`, `[^source-id:p. 12]` | citation `[2]` or `[2, p. 12]` linking to Sources |
| `[words](https://…)` | external link (opens in a new tab) |
| blank line | new paragraph |
| lines starting `- ` | bullet list; `1. ` numbered list |
| `\$` | a literal dollar sign |

In JSON every backslash is doubled: `"$\\frac{a}{b}$"`. Writing the JSON from Python (`json.dump`) with raw strings avoids mistakes.

## 2. book.json

```json
{
  "meta": {
    "id": "daa-unit1",                    // short slug; progress is saved per id
    "title": "Design & Analysis of Algorithms: Unit 1",
    "subtitle": "One line shown under the title.",
    "subject": "Computer Science", "audience": "2nd-year B.Tech",
    "language": "en",
    "basedOn": "material",               // "material" or "topic"
    "look": "modern",                    // "modern" (default), "notebook", "library", "high-contrast", "chalkboard", "newspaper", "field-guide" or "poster"; readers can switch in Settings
    "purpose": "course",                 // "exam", "course", "interest" or "work" (missing = "exam"); sets the voice and the engine's wording
    "intro": "Optional paragraph on the home page (markup allowed).",
    "disclaimer": "Generated with AI from the sources listed. Check anything important against your course material.",
    "howTo": true,                        // false hides the "How to use this book" box
    "unitName": "Chapter",                // what a topic is called on screen: "Chapter" (default), "Unit", "Lesson", "Module"...
    "glanceName": "Cheat sheet"           // optional: renames the one-page summary; leave out to use the purpose's name (exam "Glance sheet", course "Revision sheet", interest "Quick recap", work "Cheat sheet")
  },
  "features": { "levels": true, "examples": true, "stepByStep": true, "linking": true, "patterns": true,
                "interactives": true, "quizzes": true, "flashcards": true, "test": true, "glance": true,
                "citations": true, "map": true, "wordsToggle": true,
                "credit": true,                   // "Made with teach-me-everything" line in the menu and on the home page; false only if the person asks to remove it
                "search": true,                   // magnifier in the top bar: searches every chapter at every level
                "listen": true,                   // Listen button on chapters and the one-page summary
                "backup": true,                   // "Back up or restore" in Settings and on the home page
                "shortcuts": true,                // keyboard shortcuts; readers can also switch them off in Settings
                "offline": true,                  // fonts and math are inside the file; false links to them on the web (smaller file, needs internet)
                "allLookFonts": false },          // true also adds the fonts of the other seven looks (about 1 MB more)
  "levels": ["simple", "detailed", "eli5"],   // which levels the switch offers (order matters)
  "settings": { "minExamples": 3,             // build.py requires this many examples per topic
                "shuffleOptions": true },   // false keeps every MCQ in its written order
  "order": ["growth-rates", "counting-steps"],// topic ids, in reading order (files in topics/)
  "sources": [ { "id": "clrs", "title": "Introduction to Algorithms, 4th ed.", "author": "Cormen et al.",
                 "year": "2022", "url": "https://…", "note": "Chapter 3" } ],
  "test":  { … see section 9 … },
  "bank":  [ { "topic": "growth-rates", …question… } ],  // extra test-only questions
  "glanceExtra": "Optional markup appended to the glance sheet (e.g. an exam-day checklist)."
}
```

A feature set to `false` disappears everywhere (its page, its nav link, its blocks). All of them are on when left out, except `allLookFonts`.

**Offline and looks:** a book holds the fonts of its own `meta.look`, plus Atkinson Hyperlegible and Lexend for the Font setting. A reader who switches to another look gets its colours and shapes with the device's own fonts, unless `allLookFonts` is on.

How the reader tools behave, in case the person asks:

- **Search** finds text in explanations, examples, tables, code, key points, exercises, flashcards and sources. A match that is only in another level opens in that level.
- **Listen** uses only voices stored on the device, never online ones, so it works offline and sends nothing anywhere. It picks a voice for `meta.language` and is hidden when the device has none. Formulas are read in words; code, interactives and exercises are skipped.
- **Backup** saves chapters done, quiz results, flashcard schedules, test history and settings as a file, or as text to copy (viewers such as Claude artifacts block downloads). A backup only fits the book with the same `meta.id`, so never change the id of a book people already use.

 Small books can put topics inline as `"topics": [ … ]` instead of using `topics/` files.

## 3. Topic files

`topics/01-growth-rates.json`:

```json
{
  "id": "growth-rates",                  // lowercase-hyphen, unique, stable (progress is keyed on it)
  "title": "Growth rates and Big-O",
  "summary": "One line; shown on cards and under the title. Markup allowed.",
  "minutes": 15,
  "uses": ["intro"],                      // earlier topics this one builds on (drives map + chips)
  "goals": ["By the end you can …", "…"],
  "blocks":   [ … ],
  "examples": [ … ],
  "quiz":     [ … ],
  "flashcards": [ … ],
  "keyPoints": ["…"],
  "formulas": [ {"tex": "…", "label": "…", "say": "…"} ],
  "examplesOptional": false               // true for an overview or summary topic with no problems
}
```

## 4. Blocks

Every block may have `id` (an anchor for links), `only` (list of levels to show it at), and level variants `simple` / `detailed` / `eli5` on its text.

| type | fields | notes |
|---|---|---|
| `text` | `text` and/or `simple`, `detailed`, `eli5` | The main explanation block. The ELI5 version gets a soft highlight. |
| `heading` | `text` | A sub-heading inside a topic. |
| `math` | `tex`, `label`, `say` | Display formula. `label` shows under it and names the anchor. |
| `code` | `code`, `lang`, `title`, `highlight` (line numbers), `caption` | Highlighted, numbered, copyable. |
| `callout` | `kind`, `title`, `text` (+ variants), `glance` | Kinds: `key`, `tip`, `pattern`, `trick`, `mistake`, `warning`, `exam`, `eli5`, `note`. `glance` is a one-line version for the glance sheet; otherwise its first paragraph is used. |
| `steps` | `title`, `steps`, `answer` | A worked derivation inside the explanation (section 5). |
| `list` | `items` (strings), `ordered` | |
| `table` | `head`, `rows`, `caption`, `label` | Cells accept markup. |
| `svg` | `svg` (inline SVG string), `caption` | Static diagram. Use `currentColor` and CSS variables such as `var(--accent)` and `var(--ink)` so it works in dark mode. Give it a `viewBox` and no fixed width, and design it for a 340 px phone column: text scales with the drawing, so keep the viewBox about 340 units wide with labels of `font-size` 12 or more (or use a tall, vertical layout). |
| `details` | `summary`, `blocks` | Collapsible "Go deeper" section. |
| `widget` | `widget`, `props`, `title`, `caption` | An interactive. See `widgets.md`. |

Example `text` block with levels:

```json
{"type": "text",
 "simple":   "Insertion sort keeps a **sorted part** on the left and inserts each next element into it [^wiki-ins].",
 "detailed": "… plus the loop invariant and why it proves correctness …",
 "eli5":     "You are holding some cards in order. Someone hands you a new card. You slide it in …"}
```

## 5. Steps

Used in `steps` blocks, example solutions and question `solution`s.

```json
{"text": "Divide both functions by $n\\log n$:",      // what you do (variants allowed)
 "tex": "\\frac{f(n)}{n\\log n} = n",                  // optional display equation for this step
 "say": "f of n over n log n equals n",                // optional spoken form of tex
 "code": {"lang": "python", "code": "…"},              // optional code for this step
 "why": "Dividing by the same positive amount keeps the order.",  // reason; always shown in Detailed
 "uses": ["growth-rates#order"],                       // earlier ideas this step relies on
 "title": "optional bold lead-in"}
```

Write one action per step. In Detailed mode every `why` is shown, so a student who asks "why can we do that?" finds the answer; in Simple mode a "Why?" toggle appears.

## 6. Examples

```json
{"title": "Which grows faster?",
 "difficulty": "exam",                     // basic | standard | exam
 "id": "ex-log-power",                     // optional anchor
 "problem": "Let $f(n) = …$. Which is true …?",
 "blocks": [ {"type": "callout", "kind": "mistake", "text": "…"} ],   // optional, shown with the problem
 "uses": ["growth-rates"],                 // optional, for the whole example
 "steps": [ … ],
 "answer": "$g(n) = O(f(n))$",
 "check": "Optional sanity check, e.g. substitute a value.",
 "source": "past-2024"}                    // optional citation id (e.g. a past paper)
```

The student sees the problem and a "Try it yourself first" prompt; the solution opens on tap.

## 7. Questions

Common fields: `type`, `q`, `why`, `difficulty` (`easy` / `medium` / `hard`), `hint`, `note` (e.g. an answer-key disagreement), `solution` (a list of steps shown with the feedback), `marks` (written questions), `test: false` (practice only, never in tests), `shuffle: false` (keep this question's options in their written order).

`code` shows a highlighted code block under the question text, for "what does this print?" and "which line fails?" questions: `"code": {"lang": "python", "code": "print(2 ** 3)"}` (or a string plus `"lang"`). Run the snippet and use its real output as the answer.

| type | answer fields |
|---|---|
| `mcq` | `options` (2+), `answer` = 0-based index, `wrong` = one reason per option (`null` for the right one) |
| `multi` | `options`, `answer` = list of indices, `wrong` (optional, per option) |
| `truefalse` | `answer` = `true` / `false` |
| `numeric` | `answer` = number, `tolerance` (absolute; default 0.5% of the answer), `unit` |
| `short` | `model` (model answer, markup allowed), `points` (marking points the student ticks) |

```json
{"type": "mcq", "q": "$2^{2n+1}$ belongs to which class?",
 "options": ["$O(2^n)$", "$O(4^n)$", "$O(n^2)$", "$O(2n)$"], "answer": 1,
 "why": "$2^{2n+1} = 2 \\cdot 4^n$.",
 "wrong": ["$4^n/2^n = 2^n$ is unbounded.", null, "Exponentials beat polynomials.", "Confuses $2^n$ with $2n$."],
 "hint": "Rewrite $2^{2n}$ as $(2^2)^n$.", "difficulty": "medium"}
```

Good distractors are real misconceptions (a sign error, the wrong case, a formula for a neighbouring concept), not obvious nonsense, and the `wrong` text names the misconception.

**Option order is shuffled.** MCQ and multi options appear in a new order on every quiz attempt and every test (a test keeps its order if the page is reloaded), so students learn the answer, not its letter. Write `answer` and `wrong` against the order you wrote; the engine remaps them. The engine keeps the written order automatically when:

- an option depends on position ("All of the above", "None of these", "Both A and B");
- every option is a number (ordered values read best in order);
- the question's `why`, `note`, `hint` or `wrong` text names an option by letter ("the key is D", "(B) is wrong").

So in explanations, **name options by their text, not their letter**: "the PB keys *Cost Explorer*", not "the PB keys D". `build.py` warns about letter references. Set `"shuffle": false` on a question when its order matters for another reason, or `settings.shuffleOptions: false` for the whole book.

## 8. Flashcards, key points, formulas

```json
"flashcards": [ {"front": "What does $f = O(g)$ mean?", "back": "For large $n$, $f(n) \\le c\\,g(n)$: an upper bound."} ],
"keyPoints":  [ "Nested loops multiply; sequential loops add." ],
"formulas":   [ {"tex": "\\sum_{i=1}^n i = \\frac{n(n+1)}{2}", "label": "triangle sum", "say": "optional"} ]
```

Flashcards use spaced repetition (Again / Hard / Good / Easy). Keep each face short enough to read in three seconds.

## 9. Test pattern

```json
"test": {
  "pattern": "custom",                 // "custom" = copied from the person's exam; "default" = balanced
  "title": "Mid-sem pattern",
  "label": "Matches your exam",        // optional chip on the test page; defaults to "Matches your exam" (custom) or "Balanced default"
  "durationMin": 60,
  "timer": true,
  "instructions": ["Section A: 10 MCQs, 1 mark each, −0.25 for wrong answers.", "…"],
  "sections": [
    {"name": "Section A · MCQ", "types": ["mcq", "multi"], "count": 10, "marks": 1, "negative": 0.25},
    {"name": "Section B · Numericals", "types": ["numeric"], "count": 5, "marks": 2},
    {"name": "Section C · Long answers", "types": ["short"], "count": 3, "marks": 5,
     "topics": ["insertion-sort", "master-theorem"], "difficulty": ["medium", "hard"]}
  ]
}
```

`truefalse` counts as `mcq`. Each section draws randomly from every topic's quiz plus `bank`, without repeats across sections. In a general book (purpose `course`, `interest` or `work`) that uses an exam-style pattern without copying one person's exam, set `"label"` (for example "Exam-style marking"), since the default chip says "Matches your exam". Leave `test` out (or set `"pattern": "default"`) for the balanced default: objective, numerical and written sections sized from the questions available.

Map a real exam onto sections: one section per part of the paper, with its question types, count, marks and negative marking. If the exam has a question type the engine lacks (for example "match the following"), use `mcq` with the pairings as options, or `short`.

## 10. Common validator errors

| Message | Fix |
|---|---|
| `answer must be the 0-based index` | MCQ answers count from 0: the first option is `0`. |
| `odd number of $ signs` | A `$` is unclosed, or a price needs `\$`. |
| `link to unknown anchor` | Give the target block an `"id"`. |
| `citation to unknown source` | Add the source to `book.sources`, or fix the id. |
| `has 2 solved examples; at least 3 expected` | Add an example, or set `"examplesOptional": true` for an overview topic. |
| `stepper recorder … is not registered` | Name mismatch between `props.recorder` and `StudyBook.recorder('…')`. |
| `-x^n` warning | Write `-(x^n)` in plot and calc expressions; JavaScript rejects `-x**2`. |
