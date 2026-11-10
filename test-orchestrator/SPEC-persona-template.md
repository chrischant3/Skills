# Spec: persona-template

Module id: `persona-template` · Depends on: — · Status: approved 2026-11-09

## Objective

Personas are the part of this skill other people write. `persona-template` defines what a persona file and its evals file must look like, and gives authors a linter that says exactly what's wrong, so a persona written by someone else works with the orchestrator the first time. It also gives the test lead a short summary of every persona, so it can choose without loading the full files (PD-6).

This spec covers the files' shape. How the orchestrator chooses between personas belongs to the `orchestrator` spec, and how evals are run and graded belongs to `eval-harness`.

**Acceptance criteria**

- Given one or more persona folders, `lint` lists every violation with its rule id and file, and the line where there is one, and exits non-zero if any is an error.
- Given one or more folders, `list` prints a JSON summary of the usable personas and of the ones it skipped, with the reason for each.
- A folder path that doesn't exist is an error in both commands, never an empty result.
- The shipped template folder passes `lint` as it stands, and the README's example persona passes the persona file rules.
- Shipped personas and private personas in a folder of the user's own follow the same layout and go through the same commands.

## Persona Folder Layout

A persona folder is any folder with this layout. The shipped one is the plugin's `agents/`; a private one can be anywhere.

```text
<folder>/
  impatient-repeat-buyer.md           the persona
  evals/impatient-repeat-buyer.json   its evals
```

- A `.md` file directly in the folder is a persona if its first line is `---`. Other `.md` files, such as notes, are left alone and reported as a warning, except `README.md` (in any letter case), which is ignored silently.
- A persona's identity is its file name without `.md`. PT-2 makes the frontmatter `name` match it.
- Claude Code discovers agents from `.md` files in `agents/`, so the `.json` files in `agents/evals/` are not picked up as agents.

**Who loads what**

| File | Loaded by | When |
|---|---|---|
| `list` output (name, description, targets) | Test lead | During persona selection |
| Persona file | One session agent | When its session starts |
| Evals file | Eval harness only | When running that persona's evals |
| Template folder | Persona authors | When writing a persona |

The orchestrator and session agents never read `evals/`. Behaviour evals describe what a persona should find, which is an answer key.

## Persona File

The structure follows agent-skills' persona files, as set out in [SPEC.md](SPEC.md#persona-template).

```markdown
---
name: impatient-repeat-buyer
description: Repeat customer who knows what they want and buys fast. Use for sites with a purchase or sign-up flow. Not for content-only sites or back-office tools.
targets: [browser]
model: sonnet
---

# Impatient Repeat Buyer

You are a returning customer who wants to buy something you have bought before, as fast as possible.

## Approach

### 1. Take the shortest path
Skim, skip help text, and use search, the back button and browser autofill.

## What you care about
Speed, saved details, and a clear order confirmation.

## Output Format
Follow the `exploratory-session` skill. It sets the safety limits and the format for recording findings.

## Rules
1. Give up after two failed attempts at the same step, and record where you gave up, because that is where real customers leave.

## Composition
- **Invoke via:** the orchestrator command, as one session in a fan-out.
- **Invoke directly when:** you want one session from this persona's point of view.
- **Do not invoke from another persona.**
```

### Frontmatter

The frontmatter is the YAML between the first line, `---`, and the next `---` line. The linter reads it with a real YAML parser (PyYAML's safe loader) and then checks the type of each field it cares about. Authors write ordinary YAML, including quoted and multi-line values, and the host's own fields pass through untouched.

| Field | Required | Value |
|---|---|---|
| `name` | yes | Text. See [Names](#names). Same as the file name without `.md`. |
| `description` | yes | Text, at most 500 characters once read: who the persona is, when to use it, and when not to. |
| `targets` | yes | A list of one or more of `browser`, `api`, `requirement`, each at most once. |
| `model` | no | Text: a model alias or id. The orchestrator's order of precedence is in SPEC.md. |
| `tools` and any other field | no | As the host defines it. Not checked. |

- **Type checks catch YAML surprises.** YAML reads `name: on` as true, `description: 123` as a number and `2026-11-09` as a date. Each fails its field's rule with a message saying the value must be text and should be put in quotes. PyYAML follows the older YAML 1.1 rules, which treat more words as special than most hosts do, so the linter is at least as strict as the host.
- **`targets`** is a field of ours, not the host's. It lets the orchestrator rule personas in or out by target type exactly, before it judges descriptions, and lets the linter check the evals against it. agent-skills notes that plugin agents silently ignore some frontmatter fields they don't support, which suggests an extra field is harmless, but that isn't proof. Success criterion 4 tests it, and if a host refuses the field this decision is reopened.
- **`description`** is short because the test lead reads every persona's description during selection.

### Names

A name becomes part of session ids (`<persona>-<n>`), file names and folder names. It is one or more parts joined by single hyphens; each part starts with a lowercase letter and continues with lowercase letters or digits; the whole name is at most 40 characters.

- Because no part can start with a digit, a name can't end in `-2`, so session `buyer-2` always belongs to persona `buyer`.
- `baseline` and `test-lead` are reserved (see `findings-contract`).

### Body

The body is everything after the frontmatter. Files are read as UTF-8, and Windows line endings are accepted.

- **Headings** are lines that start with one to six `#` characters and then a space, outside fenced code blocks. A fenced code block starts at a line beginning with three or more backticks or tildes, and ends at a line of the same character at least as long.
- **Structure.** The first non-blank line is the only H1. Then comes an opening paragraph: at least one non-blank line that isn't a heading. Then exactly these H2 sections, in this order: `Approach`, `What you care about`, `Output Format`, `Rules`, `Composition`. Section names are matched exactly apart from letter case. Each section has at least one non-blank line before the next H2; an H3 counts. Other H2 sections aren't allowed, so every persona reads the same way.
- The section names are fixed in English. Everything else can be in any language.
- **Output Format** names the `exploratory-session` skill and doesn't define a format of its own (PE-4). The skill holds the safety limits every session shares, so a persona someone invokes directly still gets them. `exploratory-session` is that module's stable id and the name the skill will have.
- **Rules** holds this persona's own behaviour and limits.
- A persona is loaded in full into its session, so it should stay short. A body over 150 lines is a warning.

## Evals File

One JSON file per persona. Like skill-creator's evals, each case lists expectations as plain statements a grader checks. The file's shape is our own; `eval-harness` turns each case into runs and grading files in skill-creator's formats.

```json
{
  "persona": "impatient-repeat-buyer",
  "selection": [
    { "id": "select-1", "target": { "type": "browser", "ref": "online shop" }, "context": "Checkout was rebuilt last sprint; most revenue is repeat customers.", "should_select": true },
    { "id": "select-2", "target": { "type": "browser", "ref": "ticket booking site" }, "context": "Returning visitors book the same route weekly.", "should_select": true },
    { "id": "skip-1", "target": { "type": "browser", "ref": "public documentation site" }, "context": "Read-only content, no accounts or purchases.", "should_select": false },
    { "id": "skip-2", "target": { "type": "browser", "ref": "internal admin console" }, "context": "Used by trained staff to manage stock; no customers.", "should_select": false }
  ],
  "behaviour": [
    {
      "id": "behaviour-1",
      "target": { "type": "browser", "ref": "seeded:shop" },
      "charter": "Buy a previously bought item using saved details.",
      "expectations": [
        "Reports that an address edited in one tab is ignored when the order is submitted from another",
        "Stops retrying a failing step after two attempts and records where it gave up"
      ]
    }
  ]
}
```

| Object | Required fields |
|---|---|
| top level | `persona` (the persona's name), `selection` (list), `behaviour` (list) |
| selection case | `id`, `target.type`, `target.ref` (text), `context` (non-empty text), `should_select` (`true` or `false`, not text) |
| behaviour case | `id`, `target.type`, `target.ref` (text), `charter` (non-empty text), `expectations` (list of one or more non-empty texts) |

- **`id`** uses lowercase letters, digits and single hyphens, is at most 40 characters, and is unique across the whole file. Ids are likely to become folder names in the eval harness.
- **`target.type`** is `browser`, `api` or `requirement`, and one the persona lists in `targets`. A selection case with any other type would be decided by the `targets` filter alone and would test nothing.
- **`should_select`** means: given this target and context, is this persona a suitable one to run? It is judged for this persona on its own, before any limit on the number of sessions, so adding an unrelated persona to the folder can't flip the answer. The `orchestrator` spec must make that suitability judgement something the eval harness can observe.
- The cases that shouldn't select are meant to be near-misses: right target type, wrong situation. The linter can check the type, not how near the miss is.
- **`behaviour`** cases run the persona on a target with a charter. At least one expectation should be something this persona in particular would find or do.
- **`target.ref`** in a behaviour case is `seeded:<name>` for a shipped seeded target, or anything else for a target of the author's own. How a ref is resolved is for `eval-harness` and `persona-validation` to define; the linter doesn't check it.
- The minimum (two that select, two that don't, one behaviour case) is what the linter enforces. Holding cases back when tuning descriptions needs more cases than that, and is the eval harness's concern.

## Lint Rules

Errors make `lint` exit non-zero. Warnings are printed but don't. Each check belongs to exactly one rule, so a fault is reported once.

**Input**

| Id | Level | Rule |
|---|---|---|
| PT-0 | error | Every folder given exists and is a folder, and every persona and evals file in it can be read as UTF-8. For `lint`, the folders hold at least one persona between them. |

**Persona file**

| Id | Level | Rule |
|---|---|---|
| PT-1 | error | The frontmatter has a closing `---` and parses as a YAML mapping. The parser's line number is reported. It is at most 10,000 characters, uses no anchors (`&`) or aliases (`*`), and nests at most 10 levels deep, because each of these can make a file very slow to load. A value YAML reads but Python can't build, such as the date 2026-02-30, also fails PT-1. |
| PT-2 | error | `name` is present, is text, follows [Names](#names) and matches the file name. |
| PT-3 | error | `targets` is present and is a non-empty list containing only `browser`, `api` and `requirement`, each at most once. |
| PT-4 | error | `description` is present, is text, is not blank, and is at most 500 characters. `model`, if present, is text. |
| PT-5 | error | The body follows [Body](#body), and the Output Format section names `exploratory-session`. |

**Evals file**

| Id | Level | Rule |
|---|---|---|
| PT-6 | error | `evals/<name>.json` exists beside the persona and parses as a JSON object. |
| PT-7 | error | The evals have the required fields, types and id format in the table above; `persona` matches the persona's name; there are at least two selection cases with `should_select: true`, at least two with `false`, and at least one behaviour case. |
| PT-8 | error | Every case's `target.type` is one the persona lists in `targets`. |

**Folders and warnings**

| Id | Level | Rule |
|---|---|---|
| PT-9 | error | No two personas across the folders given have the same file name. Folders are compared by their real path, so one given twice, or through a symlink, is counted once. |
| PT-10 | warning | The body is over 150 lines. |
| PT-11 | warning | The Output Format section contains a fenced code block. It should point to the shared format, not define one. |
| PT-12 | warning | The persona lists a target type that none of its selection cases use. |
| PT-13 | warning | `evals/` holds a `.json` file with no matching persona. |
| PT-14 | warning | The folder holds a `.md` file that isn't a persona (its first line isn't `---`) and isn't `README.md`. |

**What runs when something fails**

- If PT-1 fails, PT-2, PT-3 and PT-4 are skipped, because there are no fields to check. PT-5 still runs when the closing `---` was found, and is skipped when it wasn't, because the body's start is unknown.
- If PT-6 fails, PT-7, PT-8 and PT-12 are skipped.
- PT-8 and PT-12 are skipped when PT-3 fails. PT-8 ignores a case whose `target.type` isn't one of the three allowed values; that is a PT-7 fault.
- Everything else always runs, so one pass reports all the faults that can be known.

## Commands

```text
python3 skills/orchestrator/scripts/personas.py lint [--json] <folder> [<folder> ...]
python3 skills/orchestrator/scripts/personas.py list [--skip-evals] <folder> [<folder> ...]
python3 -m pytest tests/test_personas.py
```

Paths are relative to `test-orchestrator/`. Both commands need PyYAML. If it's missing, they print `pip install pyyaml` and exit non-zero without doing anything else.

- **`lint`** applies every rule to every persona in the folders. It is what a contributor runs, and what CI runs on `agents/`. It prints one line per issue, as `<level> <rule> <path>: <message>`, or the list of issues as JSON with `--json`.
- **`list`** is what the orchestrator runs. It prints the summary below and exits 0, with two exceptions:
  - If a folder doesn't exist (PT-0) or two personas share a name (PT-9), it prints the error and no summary, and exits non-zero. A mistyped folder path, or two personas the orchestrator can't tell apart, must stop the run rather than quietly change which personas are used. PT-9 applies to every persona file, whether or not it passes the other rules.
  - Otherwise a persona that fails any of PT-1 to PT-5 goes under `skipped` with its issues, so one broken private persona doesn't stop a run.
- **Personas without evals can be listed.** `evals` is `ok`, `missing` (no evals file) or `invalid` (PT-6 to PT-8 failed), so someone can try a persona before writing its evals. The orchestrator records such a session as unvalidated in the run file, and the report shows it.
- **`--skip-evals`** sets `evals` to `not-checked` for every persona and never reads `evals/`. The eval harness uses it when it gives the orchestrator a copy of the persona folder without the answer key.

```json
{
  "personas": [
    { "name": "impatient-repeat-buyer", "description": "…", "targets": ["browser"], "model": "sonnet", "tools": null, "evals": "ok", "path": "/abs/path/agents/impatient-repeat-buyer.md" }
  ],
  "skipped": [
    { "path": "/abs/path/my-personas/draft.md", "issues": [{ "rule": "PT-5", "path": "/abs/path/my-personas/draft.md", "message": "Missing section: Rules", "level": "error" }] }
  ]
}
```

Paths in the output are absolute. `model` and `tools` are `null` when the persona doesn't set them; `tools` is passed through as the persona wrote it, so the orchestrator can apply it when it launches the session.

## Implementation Shape

- `skills/orchestrator/scripts/personas.py`: Python 3.10+ and PyYAML. Pure functions `lint_persona_text(text, path)` for PT-1 to PT-5, `lint_evals(data, persona, path)` for PT-7 and PT-8, and `lint_folders(folders)` for the rest, plus the CLI. Like `findings.py`, it returns issues rather than raising.
- `skills/orchestrator/assets/persona-template/`: a complete persona folder with `example-persona.md` and `evals/example-persona.json`. Authors copy both files and rename them. Because it is a real persona folder, it passes `lint` as it stands. It lives outside `agents/` so the host doesn't load it as an agent.

The index of shipped personas, `docs/personas.md`, belongs to `starter-personas`. The steps for adding a persona are in the README. The folder name `skills/orchestrator/` is a working name, as in `findings-contract`.

## Code Style

```python
@dataclass(frozen=True)
class Persona:
    """A parsed persona file: the frontmatter fields the orchestrator uses, and the body's H2 sections."""
    name: str
    description: str
    targets: tuple[str, ...]
    model: str | None
    tools: object | None
    sections: dict[str, str]


def lint_persona_text(text: str, path: Path) -> list[Issue]:
    """Check a persona file's text against rules PT-1 to PT-5.

    path is used for the expected name and in each issue. Returns every violation found.
    """
```

`Issue` has the same four fields as in `findings.py`: rule, path, message, level. Here `path` is the file, followed by `:<line>` for a fault on a line of the persona file, or by `#<json path>` for a fault in the evals file.

## Testing Strategy

- **Unit (pytest):** at least one test per rule (PT-0 to PT-14), each with a minimal fixture that triggers only that rule.
- **YAML surprises (PT-1 to PT-4):** `name: on`, `name: null`, `description: 123`, `description: 2026-11-09` and `model: 4.5` each fail their field's rule with the "must be text" message. `description: Use for these sites:` fails PT-1 with a line number. A quoted description and a multi-line one both pass.
- **Names (PT-2):** `buyer-2`, `-x`, `x--y`, `baseline`, and a 41-character name fail.
- **Body (PT-5):** a heading inside a backtick fence and inside a tilde fence is not counted; `#hashtag` is not a heading; `## Rules:` is reported as a wrong section name; a section holding only an H3 has content.
- **Evals (PT-7, PT-8):** `"should_select": "false"` as text; an id of `../x`; a `target.type` of `cli` is PT-7 and not PT-8; a valid type outside `targets` is PT-8.
- **Folders (PT-0, PT-9):** a folder that doesn't exist; the same name in two folders; the same folder given twice and through a symlink is not a duplicate.
- **Skipping:** a file that fails PT-1 reports no PT-2 to PT-4 issues; a persona with no evals file reports PT-6 only.
- **Shipped files:** the template folder passes `lint`. The README's example persona is read out of the README and passes `lint_persona_text`, so the README can't drift from the rules.
- **CLI:** `lint` exits 0 on a valid fixture folder and non-zero on each invalid one. `list` on a folder with one valid persona, one broken one and one without evals prints the first and third, marks the third `"evals": "missing"`, lists the second under `skipped`, and exits 0. `list` with a folder that doesn't exist exits non-zero and prints no summary. `list --skip-evals` on a folder with no `evals/` marks every persona `not-checked`.
- **Prompt files:** the template persona goes through the [Prompt design](SPEC.md#prompt-design) review.

## Boundaries

- **Always:** Report every violation that can be known in one pass. Treat shipped and private folders the same way. Load YAML with the safe loader only.
- **Ask first:** Changing the required sections or frontmatter fields once personas exist. Adding a dependency beyond PyYAML.
- **Never:** Edit a persona or evals file. Run a persona, or anything a persona file names. Make network calls.

## Success Criteria

1. Every rule has a fixture test, and all tests pass.
2. The template folder passes `lint`, and the README example passes the persona file rules.
3. `list` on the fixture folder prints JSON with the usable and skipped personas described in Testing Strategy.
4. The `targets` field doesn't stop a persona loading. Manual check: copy the template persona into a scratch project's `.claude/agents/`, start Claude Code there, and run it as a subagent with a short prompt. The result and the Claude Code version are recorded under Resolved Decisions.
5. The template persona passes the prompt design review.

## Resolved Decisions

- Target types are a `targets` frontmatter field, not wording in the description.
- The host accepts `targets`. Checked on 2026-11-09 with Claude Code 2.1.321 (success criterion 4): the template persona, with `targets: [browser]` and `model: sonnet`, was put in a scratch project's `.claude/agents/` and run headless with `claude -p`. It appeared in the session's agent list, ran as a subagent when asked, and answered in character, applying its two-attempts rule. Other hosts are unchecked.
- Evals sit beside the persona, in `evals/<name>.json`, for shipped and private personas alike.
- `lint` requires two selection cases that should select, two that shouldn't, and one behaviour case.
- A persona can be run without evals, but is reported as unvalidated. Evals are required to pass `lint`, and so to be contributed.
- Frontmatter is read with PyYAML. A hand-written parser for a subset of YAML was tried in two drafts, and each review found values it read differently from a real parser. The cost is one third-party package that users install, as `requirements-to-tests` already asks for `openpyxl`.
- Duplicate persona names and missing folders stop `list`. A private persona can't silently replace a shipped one.

## Trade-offs Accepted

- **Evals sit in a folder the orchestrator also reads personas from.** The orchestrator and sessions are told not to read `evals/`, but nothing stops them. During eval runs, `eval-harness` gives the orchestrator a copy of the persona folder without `evals/` and runs `list --skip-evals`.
- **The linter can't judge quality.** A one-word description, or selection cases that aren't near-misses, pass. The persona's evals are what show whether it gets picked correctly.
- **Section names are English only.**
- **The linter is stricter than some hosts about YAML.** A value such as `on` must be quoted even where the host would read it as text.

## Out of Scope

- A machine-readable list of the quality criteria a persona cares about. It is needed by `criteria-coverage` in v2 and will be an added frontmatter field. Until then "What you care about" is prose.
- Evals that compare two personas on the same target (contrasting pairs). They span personas, so they don't fit a per-persona file. `eval-harness` decides where they live.
- Checking that a persona stays in character. That is what its behaviour evals are for.
- Checking the host's own fields, such as `tools`.

## Open Questions

None blocking.
