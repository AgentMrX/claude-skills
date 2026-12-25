# Intake: choosing features

Ask as few questions as you can. Skip anything the person already told you. When a question tool is available (`AskUserQuestion` in Claude, `ask_user` in Gemini CLI), use it; it allows 1–4 questions per call and 2–4 options per question, and the person can always type their own answer. Without one (for example in OpenAI Codex), send the message in "Plain-text version" below and wait for the answer.

## Call 1: setup (always)

1. **"What is this book for?"** (single choice; skip only if the request already says, for example "my exam is on Friday" or "just curious about black holes") → `meta.purpose`
   - An exam or test coming up → `"exam"`
   - A course I'm taking: learn it properly over the term → `"course"`
   - Learning for interest or curiosity → `"interest"`
   - A skill for work or a project → `"work"`
2. **"Which look do you want?"** (single choice; the reader can still switch in the book's Settings) → `meta.look`
   There are eight (see "Looks" below) and a question tool shows at most four options: offer the four that fit the purpose and topic best, put the best one first and mark it as recommended, and name the other four in the question text so the person can type one.
3. **"How should I build your study book?"** (single choice)
   - Default (recommended): everything that suits that purpose (see "Purpose profiles" below).
   - Customize: choose features.
4. **"Who is it for?"** (single choice; skip if obvious) School / University / Self-study / Competitive exam

A question tool takes at most 4 questions per call, so the next two questions go in a second call.

## Looks

| `meta.look` | What it looks like | Suits |
|---|---|---|
| `modern` | Crisp white pages, teal accents, clean sans-serif | Exams, courses, work; the safe default |
| `notebook` | Graph paper, handwritten headings, highlighter, sticky notes | School, casual learning |
| `library` | Navy and gold, elegant serif, always dark | Night reading, history, literature |
| `high-contrast` | Black and white, thick outlines, larger text, a font made for low vision | Low vision, bright sunlight, poor screens |
| `chalkboard` | Green board in a wooden frame with chalk titles; a whiteboard in light mode | School, tuition classes, maths |
| `newspaper` | Big black headlines, thin rules, a red accent | History, politics, economics, current affairs |
| `field-guide` | Leaf greens, a specimen-label chapter tag, soft panels | Biology, medicine, geography, environment |
| `poster` | Huge headline, giant chapter number, one strong red | Work skills, design, business |

Good sets of four: exam or course: `modern`, `notebook`, `chalkboard`, plus the one that fits the subject. Interest: `library`, `newspaper`, `field-guide`, `notebook`. Work: `modern`, `poster`, `newspaper`, `library`. Always offer `high-contrast` when the person mentions their eyesight or trouble reading.

## Call 1b: delivery, and the exam pattern (always)

Ask this call every time, in Default and in Customize. Never decide on your own where the book goes.

5. **"Where should the finished book go?"** (multi-select: the person can pick several)
   - The HTML file: one file to keep, or send on WhatsApp or by email → send the file
   - A link here in Claude → publish as an artifact (offer this only when an artifact or page-publishing tool is available)
   - A public link on GitHub Pages: a permanent `https://<user>.github.io/...` address that works on any device; needs a GitHub account → follow `github-pages.md`
   - Also add it to the open Study library, where anyone can find and read it → follow "The open Study library" in `github-pages.md` (only for books written from public sources)

   Both GitHub options make the book public. Choosing them here is not yet a yes to push: before pushing, show the exact address and ask once more, as `github-pages.md` says. If the book reproduces their course material, warn them at that point.

6. **"Do you know your exam pattern?"** (single choice; only when the purpose is `exam`, or `course` with a test they mention)
   - Yes, I'll describe it or upload a past paper
   - No, use a balanced practice test
   - No test mode, thanks

If they choose "Yes", ask them (in plain text, in your next message) for: the sections, question types, number of questions, marks each, negative marking, and duration. A photo of a past paper is enough; read the pattern from it yourself.

If the person is away or does not answer, deliver the HTML file (and a Claude link if available) and publish nothing.

## Call 2: only if they chose Customize

All multi-select, everything pre-described so the person can untick what they don't want:

1. **"How should topics be explained?"**
   - Three levels: Simple, Detailed and ELI5 → `features.levels`
   - Step-by-step solutions with reasons → `features.stepByStep`
   - Links between topics → `features.linking` (and `map`)
   - Patterns, tricks and common mistakes → `features.patterns`
2. **"What should each topic include?"**
   - At least 3 solved examples → `features.examples`
   - Interactive graphs and simulations → `features.interactives`
   - Sources and citations → `features.citations`
3. **"How do you want to practise?"**
   - Quizzes with explanations → `features.quizzes`
   - Flashcards with spaced repetition → `features.flashcards`
   - Timed test mode → `features.test`
   - A one-page summary (glance sheet / recap / cheat sheet, named to suit the purpose) → `features.glance`
4. **"Which reader tools should the book have?"**
   - Search across the whole book → `features.search`
   - Listen: chapters read aloud → `features.listen`
   - Progress backup → `features.backup`
   - Keyboard shortcuts → `features.shortcuts`

Anything unticked becomes `false` in `features`. If they want only some levels (for example no ELI5), set `"levels": ["simple", "detailed"]`. If they ask for more examples per topic, set `settings.minExamples`.

## Plain-text version

For tools without clickable questions. Send it as one message, in the person's language. Leave out every question they already answered, renumber what is left, and leave out question 6 unless the purpose is an exam or a course with a test. Then stop and wait for the reply.

```text
A few quick questions before I write your book. Reply like "1b, 2a, 3a, 4b, 5a", or in your own words. "Default" is fine for anything.

1. What is it for?
   a) An exam or test   b) A course I'm taking   c) Interest or curiosity   d) A skill for work
2. Which look? (you can switch later in the book)
   a) Modern: clean and serious   b) Notebook: graph paper and handwriting   c) Library: navy and gold, always dark   d) High contrast: easiest to read
   e) Chalkboard   f) Newspaper   g) Field guide: greens, for nature and medicine   h) Poster: big and bold
3. How should I build it?
   a) Default: everything that suits your purpose   b) Let me choose the features
4. Who is it for?
   a) School   b) University   c) Self-study   d) Competitive exam
5. Where should the finished book go? (pick any)
   a) An HTML file   b) A public link on GitHub Pages   c) Also the open Study library
6. Do you know your exam's pattern?
   a) Yes, I'll describe it or send a past paper   b) No, use a balanced practice test   c) No test, thanks
```

Add "a link here in Claude" to question 5 only where you can publish one. If they answer 3b, send the four questions of Call 2 the same way. If they answer only some, use the default for the rest and say so in one line. Never treat 5b or 5c as the final yes to publish: show the exact address and ask again.

## Purpose profiles

The purpose decides the voice of the whole book and which features Default turns on. **Never assume an exam.** A book written for curiosity that reads like a cram sheet is the most common complaint. If the purpose is unknown and you cannot ask (the person is away), use `"course"`, the balanced middle, and say so in one line.

| | `exam` | `course` | `interest` | `work` |
|---|---|---|---|---|
| Voice | Exam-focused: what gets marks, how questions are asked, what to write | Build real understanding first, then practise; exam tips only where they help | Curious and story-like: why it matters, where it came from, surprising connections, real-world examples | Practical: how to do it, real use cases, decisions and trade-offs, pitfalls that cost time |
| Examples | `basic` → `standard` → `exam`, in the style of their paper | `basic` → `standard` → `exam` | Everyday and real-world problems; the hardest is shown as "Challenge" | Realistic tasks; the hardest is shown as "Advanced" |
| Callouts | `exam`, `mistake`, `pattern`, `trick` | all kinds, `exam` sparingly | `key`, `tip`, `eli5`, `note`; **no `exam`** | `tip`, `mistake`, `warning`, `key`; **no `exam`** |
| Quizzes | Exam-style | Yes | Short, friendly checks of understanding | Scenario questions ("what would you do") |
| Test mode | On; copy their pattern | On, balanced default | **Off** | **Off** |
| Glance sheet | "Glance sheet", for the night before | "Revision sheet" | "Quick recap" | "Cheat sheet" |
| Flashcards | On | On | On, fewer (4–5 per topic) | On, for commands, terms and rules |

The engine changes its own wording to match `meta.purpose` (the glance sheet's name, the label on the hardest examples, the level descriptions), so only the content needs to follow this table.

## Default configuration

```json
"features": {"levels": true, "examples": true, "stepByStep": true, "linking": true, "patterns": true,
             "interactives": true, "quizzes": true, "flashcards": true, "test": true, "glance": true,
             "citations": true, "map": true, "wordsToggle": true,
             "search": true, "listen": true, "backup": true, "shortcuts": true},
"levels": ["simple", "detailed", "eli5"],
"settings": {"minExamples": 3}
```

## Turning an exam pattern into `test`

| They say | `test.sections` entry |
|---|---|
| "20 MCQs, 1 mark, −0.25 negative" | `{"name": "Section A · MCQ", "types": ["mcq", "multi"], "count": 20, "marks": 1, "negative": 0.25}` |
| "5 numericals of 2 marks" | `{"name": "Section B · Numerical", "types": ["numeric"], "count": 5, "marks": 2}` |
| "Answer 3 long questions, 10 marks each" | `{"name": "Section C · Long answer", "types": ["short"], "count": 3, "marks": 10}` |
| "True/false" | `"types": ["mcq"]` (true/false questions count as MCQ) |
| "Match the following", "assertion–reason" | write them as `mcq` questions whose options are the possible pairings or verdicts |

Set `"pattern": "custom"`, the real `durationMin`, and `instructions` copied from the paper. Then write enough questions of each type (topic quizzes plus `bank`) to fill every section at least twice, so retakes differ.
