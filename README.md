# paper-card

A reusable AI agent skill for standardizing research paper reading notes and full-text paper audits into uniform **8-question Markdown cards**, paired with an automated Python validator (`scripts/validate_paper_cards.py`) that prevents broken Markdown tables and dropped citations (`arXiv ID` / `DOI`).

## What's Included

- `SKILL.md` — Skill instructions supporting both:
  - **Migrating/normalizing existing notes** (multi-section notes, messy drafts, or mixed-format literature reviews) into canonical 8-question cards.
  - **Auditing new papers** directly into the 8-question table format with strict citation, metric, and evidence-vs-claim separation.
- `scripts/validate_paper_cards.py` — Zero-dependency Python 3 validator checking:
  - Card count (`--expected-count`) and optional sequential numbering (`--require-numbered`)
  - Presence of the metadata line (`- **Nguồn / Mã:**` or `- **Source / ID:**`)
  - Exact 8-row `| Question | My answer |` schema in canonical order
  - Global Markdown table integrity (catches raw multiline breaks and unescaped `|` characters inside math/text)
  - Before/after preservation of all `arXiv ID`s (including versions) and `DOI`s when `--source` is provided
- `tests/test_validate_paper_cards.py` — Unit tests runnable via `unittest` or `pytest`.

## Installation

### Global skill (available across all workspaces)
```bash
git clone https://github.com/jethzgg/paper-card.git ~/.gemini/config/skills/paper-card
```
*(Or into `~/.agents/skills/paper-card` for cross-runtime discovery.)*

### Project-local skill (single repository)
```bash
git clone https://github.com/jethzgg/paper-card.git .agents/skills/paper-card
```

## Validator Usage

```bash
# Validate a card file
python3 scripts/validate_paper_cards.py path/to/paper-card.md --require-numbered

# Validate migration against a source note file (checks all arXiv IDs & DOIs are preserved)
python3 scripts/validate_paper_cards.py path/to/paper-card.md \
  --source path/to/source-notes.md \
  --expected-count 33 \
  --require-numbered

# Run unit tests
python3 -m unittest discover -s tests -v
```
