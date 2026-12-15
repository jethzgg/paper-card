---
name: paper-card
description: Use when normalizing unstructured or multi-section paper reading notes into standardized 8-question Markdown cards, or when reading a new paper to record a structured literature card with verified citations and metrics.
---

# Paper Card

## Overview
Standardize literature notes and new paper audits into a uniform **8-question Markdown table card** (`| Question | My answer |`) with zero broken table syntax, zero dropped identifiers (`arXiv ID` / `DOI`), and automated post-write verification.

## Configurable Context (Set Before Writing)
Resolve these 4 parameters from the user request or workspace (`AGENTS.md`, `README.md`, `PLAN.md`) before generating cards:

| Parameter | Default / How to Resolve |
|---|---|
| **Mode & Paths** | **Mode A (Migrate/Normalize):** `<source.md>` -> `<target.md>`. **Mode B (New Paper):** append to `<target.md>` or write new card. |
| **Output Language** | Match user request or target file (e.g., Vietnamese prose with English technical terms, or full English). Keep the 8 question strings **verbatim in English**. |
| **Overview Tables** | Drop overview comparison tables when building pure card files unless the user explicitly asks to keep them. |
| **Q7 Research Focus** | Align `What can I use myself?` with the target research direction named in the prompt or inferred from the current repository (e.g., `SpecDec`, `MoE inference`, etc.). |

## Canonical Card Format

Every paper MUST use this exact structure (never replace the table with numbered `###` headings):

```markdown
# <N>. <Short Name>: <Descriptive Title>

- **Nguồn / Mã:** *<Venue>*; `arXiv:XXXX.XXXXXvN [cat]`, `<date>` · <Authors (Affiliations)> · <Read status & page count> · <Code/Project URL if any>.

| Question | My answer |
| --- | --- |
| What did the authors try to accomplish? | ... |
| What were the key elements of the approach? | ... |
| What are the method's strengths? | ... |
| What limitations do the authors acknowledge? | ... |
| Under what conditions was the method tested? | ... |
| What remains unresolved? | ... |
| What can I use myself? | ... |
| What other references do I want to follow? | ... |
```

- For English-only card files, `- **Source / ID:** ...` is accepted in place of `- **Nguồn / Mã:** ...`.
- Number cards sequentially (`# 1. ...`, `# 2. ...`) whenever the file holds a collection (continuing from the last `# <N>.` when appending).

## 8-Question Mapping Rules

| # | Canonical Question | What to Map (Mode A: Old Notes / Mode B: New Paper) |
|---|---|---|
| 1 | `What did the authors try to accomplish?` | Core problem, bottleneck, or research question the paper tackles. |
| 2 | `What were the key elements of the approach?` | Numbered mechanisms `(1) ... (2) ...` with key equations/components and section/page pointers. |
| 3 | `What are the method's strengths?` | Headline quantitative gains with exact baselines, metrics, and `(Table/Fig., p. X)` citations. |
| 4 | `What limitations do the authors acknowledge?` | Author-stated caveats, scope limits, or negative ablations (with section/page citations). |
| 5 | `Under what conditions was the method tested?` | Models, drafters/baselines, hardware (GPU/TPU), inference engine, batch size, sampling (`T`), datasets, seeds/runs. State explicitly if unreported. |
| 6 | `What remains unresolved?` | Critical evidence audit: failure regimes, missing baselines/metrics, proxy-vs-end-to-end gaps, inconsistencies between claims and tables. |
| 7 | `What can I use myself?` | Concrete ideas, mechanisms, or cautionary lessons transferable to the active **Q7 Research Focus**. |
| 8 | `What other references do I want to follow?` | Related papers/baselines worth reading next, keeping existing card `#N` cross-refs and `arXiv ID` / `DOI`. |

## Markdown Table & Citation Safety

1. **Single-line table cells only:** Never insert raw line breaks inside a table cell. Join multi-point answers inline using `(1) ... (2) ...` or semicolons.
2. **Escape every pipe inside cells:** Replace literal `|` inside math or text (e.g. conditional probabilities `$p(x|y)$`) with `\|` (`$p(x\|y)$`) or `\mid` (`$p(x\mid y)$`) so every row keeps exactly 2 columns.
3. **Zero citation/metric drift:** Copy every `arXiv ID` (including version `vN` when present), `DOI`, URL, model name, and number verbatim from the source. Never invent missing hardware, run counts, or scores—explicitly mark unreported items as not reported.

## Mandatory Verification Step

After writing or editing the card file, ALWAYS run the bundled validator script [validate_paper_cards.py](./scripts/validate_paper_cards.py) (from the skill directory) via `python3`:

```bash
# When normalizing/migrating an existing note file:
python3 <skill-dir>/scripts/validate_paper_cards.py <target.md> --source <source.md> --expected-count <N> --require-numbered

# When creating/appending new cards without a source note file:
python3 <skill-dir>/scripts/validate_paper_cards.py <target.md> --require-numbered
```

Fix every reported error (missing rows, unescaped `|`, broken multiline cells, dropped `arXiv ID` or `DOI`) and re-run until it exits `0` with `[PASS]`.

## Common Mistakes

| Mistake | Fix |
|---|---|
| Turning the 8 questions into `### 1. ...` subheadings | Always emit the 2-column `\| Question \| My answer \|` Markdown table. |
| Writing `$q(u|x)$` inside a table cell | Escape as `$q(u\|x)$` or `$q(u\mid x)$` so the cell does not split into 3 columns. |
| Dropping `arXiv` versions or DOIs when condensing | Preserve every `arXiv:XXXX.XXXXXvN` and `DOI` and verify with `--source`. |
| Skipping validation after editing | Run `python3 scripts/validate_paper_cards.py` and confirm `[PASS]` before finishing. |
