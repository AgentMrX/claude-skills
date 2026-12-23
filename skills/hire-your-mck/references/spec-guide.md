# Storyline spec: how to write it

The spec is one JSON file (schema: `scripts/storyline.schema.json`, JSON Schema 2020-12). The renderer reads only the spec. Start from a file in `examples/` and change it.

## Top level

```json
{
  "spec_version": "0.1",
  "mode": "deck_detailed | deck_flow | deck_deep | single_slide",
  "meta": {"title": "...", "subtitle": "...", "company_name": "...", "audience": "...", "purpose": "...",
           "date": "YYYY-MM-DD", "language": "en-US", "confidentiality": "...", "theme": "navy"},
  "inputs": [{"id": "in-1", "kind": "pasted_research", "label": "...", "content": "..."}],
  "storyline": {"governing_thought": "...", "exec_summary": [...], "next_steps": [...]},
  "sections": [{"id": "1", "title": "...", "exec_item_id": "1", "tracker_label": "Growth"}],
  "slides": [...],
  "data_points": [...],
  "sources": [...]
}
```

- `exec_summary[]`: `{id, text, supports: [slide ids], sub_points: [{text, slide_id}]}` (2–3 sub_points each). Exec item id = section id.
- `next_steps[]`: `{action, owner, timing}`, 3–5 items. Shown on the end page.
- `meta.theme`: `navy` (default), `crimson`, `forest`, `mono`, `vivid`, `slate`, `terracotta`. `meta.font_pair` overrides the theme's fonts (`georgia-arial` default, `aptos-serif-aptos`, `arial`, `calibri`, `aptos`).
- Never put a firm's name in `company_name`; use the user's company.

### Decision audit (`deck_detailed`, `deck_deep`)

`decision_audit` records Step 2b of `SKILL.md`. It is not rendered; `check.py` reads it.

```json
"decision_audit": {
  "constraints": [
    {"item": "Model inference cost per active user", "reflected": true,
     "effect": "cuts the package's contribution margin; the payback title uses the margin after it", "slide_ids": ["7"]},
    {"item": "Launch budget the CFO has approved", "reflected": false,
     "effect": "the full build runs over it; the exec item says the second phase needs a new approval", "slide_ids": ["es", "8"]}
  ],
  "alternatives": [
    {"option": "Resell a partner's AI assistant instead of building our own", "verdict": "rejected",
     "why": "faster, but it cannot sit inside the month-end close, which is where users see the gain", "triage": "body", "slide_ids": ["5"]}
  ],
  "failure_threshold": {"driver": "share of customers who switch the package on", "threshold": "below about a quarter, the build does not pay back within three years",
                        "range": "payback low / base / high, from the derived data points on slide 8", "triage": "body", "slide_ids": ["8"]},
  "consistency": {"headline": "the governing thought as written", "holds": true, "fix": ""},
  "gap": {"target": "payback within three years", "base_case": "about 3.5 years on the first phase alone",
          "closers": [{"option": "Start with the two tasks with the highest time saved", "size": "payback about 2.5 years", "recommended": true, "slide_ids": ["8"]}]},
  "cases": {"base": "payback in about 2.5 years", "stress": "about 4 years if only half the planned customers switch it on; still ahead of waiting",
            "holds_in_stress": true, "slide_ids": ["8"]},
  "gates": [
    {"metric": "share of pilot customers using the package weekly", "threshold": "under 20% after 90 days",
     "when": "end of the pilot", "response": "do not raise prices; narrow the package to the close", "slide_ids": ["8"]}
  ]
}
```

- `constraints[]`: every binding constraint and known cost. `reflected: false` means the headline number leaves it out; then `effect` says what it would do and the titles that show the number must say so.
- `alternatives[]`: at least one, the strongest option a sceptic would propose. `verdict`: `rejected`, `adopted` (it became the recommendation) or `combined`. `triage`: `body`, `backup` or `drop`; `body` and `backup` list the `slide_ids` that carry it (backup slides for `backup`).
- `failure_threshold`: the driver, the value where the answer flips, the low / base / high of the headline; `triage` and `slide_ids` as above.
- `consistency.holds`: does the governing thought hold with every constraint in? If not, `fix` says how the wording changed.
- `gap`: only when the base case misses a target or breaks a constraint. `closers[]` are sized options to close it, one marked `recommended`; each lists the `slide_ids` that show it.
- `cases`: the headline number in a base and a stress case, and whether the recommendation still holds under stress.
- `gates[]`: 2–5 decision gates (metric, threshold, when, response) derived from the failure threshold and key risks; each lists the main-deck `slide_ids` that show it.

### Deep decks (`deck_deep`)

`problem`, `issue_tree` and `sections` are required; `meta.deck_type` is `client_diagnostic` (default), `policy_analysis` or `research_report`.

```json
"problem": {"statement": "Should we launch a mid-market AP product by Q3 2027, and at what price?",
            "decision_maker": "CEO and board", "success_criteria": ["Payback under 18 months"],
            "deadline": "Board meeting, March 2027", "accuracy": "±20%", "out_of_scope": ["Enterprise tier"],
            "one_day_answer": {"situation": "...", "complication": "...", "resolution": "..."}},
"issue_tree": [
  {"id": "n1", "code": "1", "label": "Demand", "hypothesis": "Mid-market firms will pay for AP automation within two years"},
  {"id": "n1a", "code": "1a", "parent": "n1", "hypothesis": "Invoice volumes grow faster than finance headcount",
   "priority": {"importance": "high", "influence": "medium"},
   "workplan": {"analysis": "Invoice CAGR against headcount CAGR", "exhibit": "line-trend, two lines, 2019–25",
                "sources": ["Census ABS"], "knock_out": true},
   "finding": {"verdict": "confirmed", "note": "..."}},
  {"id": "n5", "label": "Regulation", "hypothesis": "...", "cut_reason": "Timing is set by regulators, not by us"}
],
"sections": [{"id": "1", "title": "Demand", "exec_item_id": "1", "tree_node": "n1", "lead_slide": "L1"}]
```

- A node without `parent` is a level-1 branch (= one section). A node nobody names as parent is a leaf. `cut_reason` prunes the node and everything under it.
- Evidence slides set `"tree_node": "n1a"`; the renderer writes the code ("1a:") before the title, so leave `prefix` out. Continuation pages of a long table add "(1/2)" to the title (R12). The lead slide (first content slide after the section's agenda) has no `tree_node`.
- Each section gets a `question` (deck_deep): the Key questions page lists them under the problem statement.
- Front matter: a `problem_statement` slide (`{"id": "q", "role": "problem_statement", "status": "filled"}`) shows the problem worksheet; it is not a content slide and belongs to no exec item.
- The appendix opens with `{"id": "app", "role": "appendix_divider", "status": "filled"}` (any deck with backup slides); with an agenda, it ends with an Appendix row.
- The appendix slide "What we did not pursue" is a `backup` with `"tree_node": ["n5"]` instead of `backup_of`.
- Sections without `tree_node` are context or how to make it happen (last). Sub-sections set `parent_id` and share the parent's `exec_item_id`.

## Slides

Order: `cover`, `exec_summary`, content and backup slides by section, `end_page`.

```json
{
  "id": "3", "role": "content", "section_id": "2", "status": "filled",
  "lead_message": {"text": "...", "numbers": [{"text": "$40M", "data_ref": "gap"}], "highlights": ["Pricing"],
                   "count_word": 3, "clauses": 1},
  "message_type": "component", "archetype": "waterfall-bridge",
  "rationale": "What adds up to the gap -> waterfall",
  "unit_line": "**Operating margin**, $ millions, 2026 to 2027 target",
  "layout": {"variant": "takeaway_sidebar", "sidebar": {...}},
  "body": {...},
  "so_what": "...", "so_what_style": "bar | line",
  "callout": {"target": "Pilot", "header": "Decision point", "detail": "..."},
  "basis_line": "...",
  "footnotes": ["..."],
  "data_requirements": [...]
}
```

- `role`: `cover`, `exec_summary`, `agenda_tracker`, `section_divider`, `content`, `backup` (needs `backup_of`; title prefix `"BACKUP:"`), `end_page`.
- Navigation slides need only `id`, `role`, `status` (+ `section_id` for a divider, or for an agenda that emphasises a section): `{"id": "d2", "role": "section_divider", "section_id": "2", "status": "filled", "archetype": "section-divider", "message_type": "navigation"}`. Their text comes from `sections` and the exec summary.
- `message_type`: `item`, `component`, `time-series`, `frequency`, `correlation`, `structure`, `argument`, `navigation`.
- `lead_message.highlights` must equal the chart `highlight` (A-02). Declare every number in the title in `numbers` with a data_ref (A-01); years are not numbers.
- `clauses: 2` needs `layout.variant: "split_2"` or a panels body.

### Status

| status | Has | Rendered as |
|---|---|---|
| `ghost` | title, archetype, `data_requirements`; optional body skeleton with **only placeholders**; `so_what` = the takeaway to prove | the real exhibit with "?" values + "Takeaway to prove" + "Data needed" |
| `drafted` | body with some placeholders | finished slide, dashed "?" where data is missing, sticker |
| `filled` | every point has a sourced data_ref | finished slide |

On a ghost slide the right third is the "Takeaway to prove / Data needed" panel, so the exhibit is narrower: use at most 3 text columns, short table headers, and put the exhibit you recommend in the **first** data requirement's `recommended_exhibit` (it is the "Exhibit:" line).

## Points: the only way a number gets onto a slide

```json
{"data_ref": "d1-3"}
{"placeholder": true, "label": "mid-market freight spend by region, $B"}
```

Always give a placeholder a `label` that says what data is needed; it is shown to the reader.

## Data points and sources

```json
{"id": "d1-3", "slide_id": "1", "label": "E-commerce SMB volume CAGR", "value": 0.047, "unit": "%",
 "period": "2021–25", "source_id": "s2", "excerpt": "Small e-commerce shippers: 4.7% CAGR",
 "locator": "Table 3", "used_in": "bar: E-commerce SMB"}
{"id": "gap", "slide_id": "1", "label": "Margin gap to target", "value": 40, "unit": "$M", "period": "2027E",
 "source_id": "s3", "derived_from": ["m26", "m27"], "formula": "160 − 120"}
```

- Units: `%` (store fractions: 0.047 = 4.7%), `pp`, `x`, `$M`, `$B`, `$K`, `$`, `k`, or a plain word (`accounts`, `index points`, `months`, `years`).
- Signs: values show their own sign ("−8 pp"); store a gap as a negative number if it is a shortfall. Panel `delta` pills add "+" to positive changes (not to multiples).
- Ranges: `"value": 4, "value_high": 5, "unit": "years"` → "4–5 years".
- One number, one data point: reuse it on every slide that shows it; `slide_id` is the first slide.
- **Decimals:** by default one above 1 ($2.3M), $0.7M for amounts under one, cents for plain-dollar prices ($7.55), none for whole numbers. If a number should read otherwise, give its data point `"decimals": 0`–`3` (for a percentage, counted on the percent: 3.5% is 1); on a chart, `value_format` sets all labels. Never correct a number in the finished PPTX: the workbook and the next render would not have it.
- Sources: `{"id", "kind": "user_provided | web | derived", "name", "publisher", "url", "accessed", "published", "input_id"}`. User material beats web (D2). `derived` = your own calculation; it must list `derived_from` and `formula`.
- `excerpt` is verbatim from the source, and the value must appear in it (V-01): `"value": 1.2, "unit": "$B"` matches "$1.23 billion"; `0.047` with `%` matches "4.7 percent". If you computed the value from figures in the excerpt, it is a `derived` number with `calc`. User numbers carry an `excerpt` or at least a `locator` ("P&L export, Margin tab, row 14").
- A number read from a spreadsheet or table cell gets an excerpt in this form, so `verify.py` can find the row: the row labels in quotes, then the column and the cell as shown: `Q7 "did this business use AI in any of its business functions?", answer "Yes"; column 202524 = "17.3%"`.
- `verified` is written by `verify.py --write` (`{"result": "match", "at": "2026-11-10", "by": "verify.py"}`); set `"by": "verifier"` when you or an independent reviewer confirmed the page by reading it.
- `corroboration` (deck_deep: every title and exec summary number): `[{"source_id": "s7", "value": 0.18, "excerpt": "...", "note": "BTOS used: larger sample"}]`. The second source is another publisher that does not cite the first; a value more than 2% off needs the note.
- Web sources carry a `tier` (V-03): `T1` primary (official statistics, regulators, filings, peer-reviewed papers, a company about itself) · `T2` research firms, industry bodies, reputable surveys · `T3` reporting on another source: cite the primary instead, or name it in `"cites"` · `T4` never for numbers (blogs, vendor market claims, statistics aggregators, AI-generated pages). Give `published`; a source 4+ years old needs `"recency_ok": "<why it still holds>"` (V-04).
- When a label could mean more than one thing, pin it down (V-02): `"geography": "US"`, `"definition": "employer firms only; share of firms, not of employees"`. A number in another currency becomes a derived number converted with a dated rate in `assumptions`.
- **Calculated numbers carry `calc` (B-08):** a formula over data point ids with `+ - * / ^` and spaces around `-`, e.g. `"calc": "(pl1 - us1) * 100"`, or `"(b25 / b21) ^ (1 / 4) - 1"` for growth a year. check.py recomputes it; the workbook turns it into a live Excel formula on the Calculations sheet.
- **Estimates** (projections, sizings, uplifts) also carry `"estimate": true` and `"assumptions": ["...", "..."]`, and the slide that shows them must show their basis (next section).

## Showing the basis of an estimate (B-08)

Pick one, lightest first:
- **`basis_line`** on a chart slide, the default: one small line under the exhibit, `"basis_line": "(3.1% in the thinnest-staffed stores − 2.6% average) × $1,503M sales = $7.5M"`. Write the inputs, how they combine and the result; it covers the estimates of the slide, and a title number written in it counts as shown (A-01). Leave it out where nothing on the slide is an estimate. On a waterfall the bars already show how the last one adds up: write only how a single bar was estimated (`"1.1M units × $26 = $28.6M"`), never the sum of the bars.
- **`basis` strip** of number cards, only when the title's own number is built on this slide from inputs joined by × or ÷ that the exhibit does not show. At most a fifth of the slides, not on several in a row, and never to repeat the steps of a waterfall or numbers already in the chart: `"basis": {"header": "How we projected it", "terms": [{"point": {...}, "caption": "share of sales, 2025 actual"}, {"op": "+", "point": {...}, "caption": "added in 2026–31: 1.5 pp a year from current co-manufacturers (supplier review) × 6 years"}, {"op": "=", "point": {...}, "caption": "share in 2031"}]}`. Siblings built from the same inputs (every bar of one projection) are covered.
- **`equation` body** (archetype `calculation-bridge`) when how the number is built is the slide's point (if the title compares it with a limit or another number, use a chart of that comparison plus a `basis_line` or strip): `{"kind": "equation", "terms": [...], "assumptions_header": "The estimate rests on four assumptions", "assumptions": [...]}`. Use it when a number would need its own explanation on another slide (B-03). Show the drivers, not one step: 3 or more inputs, with an intermediate `{"op": "="}` where it helps (`38% − 29% = 9 pp × 8% = 0.7 pp`); two inputs, or only + and −, fail (B-13). Keep one in the storyline, for the estimate the decision rests on; show other estimates as a chart with a `basis_line`, or move them to the appendix (more than one warns).
- **`model` body** (archetype `estimate-model`) for an estimate built on 3 or more inputs, to show which ones move it (B-13): `{"kind": "model", "drivers": [{"point": {"data_ref": "upl"}, "label": "Price uplift", "basis": "assumption, peers (4a)"}, ...], "result": {"point": {"data_ref": "pb"}, "label": "Payback, months", "formula": "build cost ÷ monthly gain after AI costs", "threshold": {"point": {"data_ref": "t24"}, "label": "Payback test"}}, "sensitivity_header": "Payback, months, at each driver's low and high"}`. Each driver's data point carries `"range": {"low": 3, "high": 7, "kind": "evidence", "basis": "peer AI add-on prices"}`; the result's `calc` must read every driver (directly or through other calcs). `threshold` (optional, same unit as the result) draws the limit the answer is held against as a line across the tornado. Ranges come from the evidence: a second figure in the sources, a low or high case, a peer spread. Set them before you see the chart; if you change one after, say why in its `basis`. Never go past a value the source calls a ceiling or a floor. Two ranged drivers are enough: a driver the sources give no range for keeps none (the slide shows "—"). If the decision turns on a driver with no sourced range, set one yourself as `"kind": "assumption"` with the reason; the slide marks it and prints the reason. In a deck with an appendix, an estimate on a `calculation-bridge` slide that rests on 3 or more inputs gets one (warn).
- **Row `basis`** in a sidebar: `{"label": "Expected impact if snacks and frozen reach 26%", "basis": "16% of sales × 26% share", "point": {...}}`.
- **Table row `basis`** for an estimate inside a comparison table: `{"label": "Chain-wide at $59", "basis": "1,400 = $70K bike cost ÷ $50 margin", "cells": [...]}` — one short line under the row label; it covers the estimates in that row.

Captions name the source of any input that is not ours.

## Data requirements

```json
{"id": "r2", "description": "Current vs. target operating margin, mid-market accounts, $M",
 "recommended_exhibit": "Waterfall: current margin → 3 levers → target; pricing highlighted",
 "candidate_sources": ["User: account P&L export", "10-K segment note"], "status": "needed"}
```

`status`: `needed`, `found_user`, `found_web`, `not_found`.

## Tables

Row `note`s and a slide `callout` on a table render as the table's **last column** ("Verdict", or `body.verdict_header`), inside the table; the callout row is highlighted and shows the callout header and detail. Row heights come from the text, so keep cells to 2–3 lines. A verdict cell can carry `"status": "pass" | "watch" | "fail"` (optional `status_label`, e.g. "Holds", "Not now"): it draws a green, amber or red chip before the cell text, so the pattern reads before the words. Keep the text to a short reason ("Correlation, not cause"); use chips for tests, claims and options, not for every table.

## Scatter

```json
{"kind": "chart", "chart_type": "scatter", "categories": ["Riverside", "Oak Park", "..."],
 "series": [{"name": "Visits booked online", "points": [...]}, {"name": "No-show rate", "points": [...]}],
 "x_label": "**Visits booked online**, % of visits", "y_label": "**No-show rate**, % of booked visits",
 "x_format": "0%", "value_format": "0%", "highlight": ["Riverside", "Oak Park"],
 "quadrant_labels": ["Low online, high no-shows", "", "", "High online, low no-shows"], "focus_quadrant": "top-left"}
```

A third series makes bubbles (sizes). `reference_lines: "none"` drops the average lines; `trendline: true` adds a dashed linear trend; `label_points: "highlight"` names only highlighted points (default when there are more than 14).

## Heatmap

`table_type: "heatmap"`, every measure cell a `point`. `low_is_better: ["Wait time, minutes"]` inverts that column's shading so darker always means better. A reference row `{"label": "Network median", "benchmark": true, "cells": [...]}` goes first and is not shaded. The row the title names gets `highlight: true`; a slide `callout` on it fills the verdict column.

## Quotes

```json
{"kind": "text", "style": "quotes", "quotes": [
  {"header": "Phone booking loses patients before the visit",
   "text": "I called three times and gave up. **By the time someone answered, I had to get back to work.**",
   "speaker": "Patient, 40s, Riverside", "source_id": "s2", "emphasis": true}]}
```

Quotes are verbatim; never polish or invent them. Without the user's notes yet (flow mode, or drafted), write the quote you need as a placeholder: `{"placeholder": true, "header": "Escalation is the condition for referring", "text": "a physician on what must happen when a patient at home gets worse", "speaker": "Emergency physician, listening session"}`. It renders as a dashed "Quote needed" card, never as a quote.

At most 3 quotes fit with headers on one slide in one row; 4–6 go in two rows of compact cards, so keep them to 1–2 sentences. `speaker` is a role, never a private person's name. `source_id` points at the interview notes or survey (its name appears in the Source line). Put the sample size in the source name ("Patient interviews, n = 18").

## Values the user chose

A target, split or threshold the user picked at a checkpoint is a data point like any other: add an input `{"id": "in-2", "kind": "qa_answer", "label": "Budget split chosen at storyline review", "content": "40/30/20/10"}`, a source `{"id": "s9", "kind": "user_provided", "name": "Budget split chosen by the exec team at storyline review", "input_id": "in-2"}`, and point the data point at it.

## Levers

`body.headers: ["Move", "Why it matters"]` is required when items carry numbers (B-10). If the numbers differ in unit, each item also gets `"metric": "of shoppers say it is hard to find"`, shown under the number.

## Arrows (B-09)

Panels: `"connector": "arrow"` only when the left panel causes the right one; default none. Case: `"connector": "impact_only"` (default) or `"all"`.

## End page

Shows `next_steps` (action, owner, timing). Add `storyline.key_takeaways` only if they say something the exec summary does not (B-05).

## Case example headers

`case` columns default to "Situation" and "Approach". Prefer takeaway headers (B-02): `"situation_header": "Annual tenders locked in rates"`, `"approach_header": "Index pricing, rolled out in a year"`.

## Benchmarks

`body.benchmark: {"label": "US grocery average", "point": {...}}` draws a dashed extra bar on `bar` charts and a dashed horizontal line on `column`, `stacked_column` and `line` charts.

## Sidebar

```json
{"variant": "takeaway_sidebar", "sidebar": {
  "kind": "big_number | bullets | reasons",
  "header": "Digital took share from both other channels",
  "big_number": {"data_ref": "gap"}, "caption": "margin gap to the 2027 target",
  "bullets": ["**Digital:** rose in every period, fastest after self-serve quoting launched",
              "**Broker:** still large on legacy lanes, but lost share every period"],
  "rows": [{"label": "Digital share gain, 2021–25", "point": {"data_ref": "gain"}, "highlight": true}],
  "reasons": [{"header": "Largest prize", "detail": "...", "point": {...}}],
  "note": "Next: confirm spend data before the steering committee",
  "implication": "Start with bank feeds and the close, then extend to invoicing in the same package"}}
```

KPI items show their `drivers` under a thin rule; add `drivers_header` only when a label helps, and not the same one on every KPI slide.

`implication` is what the exhibit means for a decision, drawn at the foot of the sidebar. Use it only when the slide leads to one (where to launch, what to build first, how to price); a slide that reports a finding ends on plain bullets. At most a third of sidebar slides carry one. The renderer rotates four looks in deck order (a dark "bottom-line" box as in the reference decks, a rule with coloured text, a white panel with an accent bar, a circled "!") so neighbouring slides differ; set `implication_style` (`dark`, `rule`, `bar`, `alert`) only to force one look. A sidebar linked to highlighted bars by a line always gets the rule: its accent edge and tint leave no room for a third colour. Use it instead of a last bullet that starts "For us:".

The sidebar itself alternates two looks in deck order: a tinted `box` and an `open` column (no panel, a heavy rule on top, text on the slide background), so the deck does not read as one grey box after another. Set `sidebar.style` only to force one.

`rows` and `big_number` must be **derived from the exhibit** (B-05, B-06), but not as a plain sum or difference: use shares or expected impact. `check.py` fails a repeat and warns on an unrelated number or a plain difference.

## QA (`check.py`)

| Rule | Level |
|---|---|
| schema, unique ids, ghost bodies hold placeholders only, callout target exists | fail |
| B-04 exec summary ↔ slides | fail |
| A-01 title numbers, A-02 highlights, A-04 count word, A-06 unit line, A-07 sources, L3 sticker on placeholders, status `filled` without placeholders | fail |
| B-05 sidebar or callout repeats the body | fail |
| B-08 calc does not recompute, estimate without calc/assumptions, estimate shown without basis | fail |
| B-10 lever numbers without headers, mixed units without metric | fail |
| B-13 `equation` body with two inputs, or only + and −; `model` driver outside the result's calc, value outside its range, fewer than two ranged drivers, `threshold` in another unit; a range without `basis` or `kind`, or an assumed range in compile mode | fail |
| B-13 estimate on 3+ inputs without an `estimate-model` slide (decks with an appendix); more than one `equation` slide in the storyline; `equation` slide whose title compares the result; `model` whose title names a limit but has no `threshold`; table where most rows are formulas; an `evidence` range end that matches no sourced number; a range past the source's own ceiling or floor | warn |
| units: bare "points" after a number | fail |
| units: "pp", "Nx" or "vs." in a sentence | warn |
| B-05 plain sum/difference in a sidebar, key takeaways repeating the exec summary | warn |
| A-03 title length, A-05 two clauses, D8 title period | warn |
| B-06 unrelated sidebar number | warn |
| S3 section divider without an existing section; quote citing an unknown source; scatter without x and y series; heatmap `low_is_better` naming no column | fail |
| A-07 quote without `source_id` | warn |
| V-01 web number without excerpt or not matching it; V-02 foreign-currency excerpt behind a `$` unit; V-03 web source without tier, number from a T4 source | fail |
| V-06 second source missing from sources, the same source, or its value not in its excerpt | fail |
| V-05 excerpt not found or page unreachable on re-check, web numbers not re-checked (`deck_deep`); V-06 dependent second source, values differ without a note, key numbers with one source (`deck_deep`) | warn |
| V-01 excerpt with no figure, user numbers with neither excerpt nor locator; V-02 period not in the excerpt; V-03 T3 without `cites`, title or exec numbers on T3; V-04 source without `published` or 4+ years old | warn |
| P-01 empty decision maker, success criteria, deadline or one-day answer part; T-01 level-1 branches outside 3–5 or not one section each; T-02 missing or duplicate code, prefix that is not its code, slide on a pruned node; T-03 leaf without an evidence slide; T-04 refuted or revised leaf still titled with its hypothesis; L-01 front matter over 4, section without divider or lead slide (`deck_deep`) | fail |
| MK-01 marimekko column cells not matching the rows or not summing to 100%, highlight naming no cell; DN-01 donut value outside 0–100%; LS-01 marked or us name not in a segment; FT-01 from–to row with an empty side | fail |
| LS-01 landscape outside 3–8 segments; VN-01 venn without centre or notes | warn |
| MP-01 map region code not on the map; MP-02 breaks not ascending, choropleth or bubble map without values; MP-03 highlight map without groups; MP-04 bubble values negative or in mixed units | fail |
| MP-03 more than 6 callouts on a map | warn |
| CC-01 cost-curve bar with zero or negative width; CC-03 bracket naming a bar that does not exist; OC-01 org node with an unknown parent, a cycle, or roles pointing at no node; IO-03 one-pager missing its template's blocks | fail |
| CC-02 more than 4 colour groups, mixed grouped and ungrouped bars, over 15 bars; OC-01 more than 6 boxes on a level; OC-02 box label over 6 words; IO-01 one-pager without a code; IO-02 one-pagers of one section in more than one template; IO-03 actions_impact without an impact pill | warn |
| S3 full agenda straight before the first section tracker; L-03 backup without an appendix divider; A-09 one title shape on over a quarter of titles (", so" over a tenth) or three in a row; A-13 one archetype over 30% of a 15+ slide deck, tables over 25% of a 10+ slide deck, a table whose numbers are one measure in two states or run over years | warn |
| P-01 statement without time frame; T-01 label-like hypothesis; T-02 unscored or low leaf, pruned node not in the appendix; T-03 no workplan; T-04 no verdict; L-01 outside 30–60 slides; L-02 section over 20; L-03 appendix share or order; L-04 make it happen not last (`deck_deep`) | warn |
| S3 navigation in a deck with fewer than 10 content slides; section dividers and agenda trackers mixed in one deck | warn |
| A-12 sidebar value rows on more than a third of content slides or on two in a row; B-12 placeholders left in a full deck | warn |
| A-12 density: thin slide, lone chart, thin sidebar, boxes < 3 bullets, KPI without drivers, one conclusion device > 40% or 3 in a row, table callout without row notes, end page without next steps | warn |
