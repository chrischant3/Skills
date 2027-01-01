# The revised item

How to lay out a refined work item, and how to mark where each part came from.

## Markers

| Marker | Means | Who clears it |
|---|---|---|
| (none) | The original text, or something the user confirmed in this conversation | Nobody |
| `[Proposal]` or `[Proposal N]` | Your draft, built from the item or the context but not yet confirmed. Number proposals when there are several, so the team can refer to them | The team, by confirming or changing it |
| `[TBC: <question>]` | A fact nobody has given yet. The question says exactly what's missing | The team, by answering it |
| `(source: <file § section>)` | A fact taken from project context. Put it after the line it supports | Nobody. It stays, so the fact can be checked |

Write a `[TBC]` question so that someone could answer it in one line: `[TBC: maximum time to show results on a phone over a slow connection, in seconds?]`, not `[TBC: performance]`.

## Layout

Keep the item's own headings where it has them. Where it doesn't, use these, in this order, and drop any the definition in force doesn't ask for:

```markdown
## Description
<What it is, what it delivers, and why. For a story: As a <who>, I want <what>, so that <why>.>

## Acceptance criteria
1. <A rule that must hold for the item to be accepted, specific and measurable.>
2. ...

## Examples
- **<Name of the example>:** Given <context>, when <action>, then <expected result>.

## Dependencies
- <What it needs, who owns it, and whether that's agreed.> (or "None.")

## Open questions
- <Question>. Blocks starting: yes/no.  (or "None.")

## Verification
- <An artefact that will exist once the item is done, and the acceptance criteria it proves.>

## Out of scope
- <Only if the item or the user said so.>
```

## Verification

Verification is the checklist a reviewer uses to confirm the item is done. Each line names something that will **exist** and can be looked at. A line that only says "tests are added and pass" names no test and no behaviour, so a reviewer can't check it.

Kinds of evidence to consider. Pick the ones that apply to this item and leave out the rest:

| Evidence | Example line |
|---|---|
| Refactoring that supports the change | Code that looks up loans moved out of the counter page, so it can be tested on its own |
| Unit or integration tests, named by behaviour | Integration test: a member with an overdue loan is shown as unable to borrow (AC3) |
| End-to-end or journey test | Journey test: look up a member at the counter and see their loans |
| API contract test | Contract test for `GET /members/:id/loans` updated with the `overdue` field |
| Documentation | `docs/domains/lending.md` records the override decision |
| README or runbook | README "Counter" section explains the overdue marker |
| Screenshots or a recording of the journey | Screenshots of the counter view at tablet width: no loans, one overdue, at the limit |
| Performance or other measurements | Timing of the counter view on a throttled connection, against AC6's limit |
| Sign-off on something specific | Counter lead confirms on the staging tablet that the overdue marker is readable at arm's length |

Tie each line to the acceptance criteria it proves (`(AC3)`), so every criterion has at least one piece of evidence. Evidence that the project's definition of done requires goes in unmarked, with its source. Anything else you suggest is a `[Proposal]`.

## Fixing Independent

`definition-of-ready` judges Independent by vertical slicing: the item ships on its own, through every layer, and someone can use it end to end. When it fails, try these moves in order. The cheapest comes first.

1. **Check whether the dependency already exists.** Search the docs and, to settle the fact, the code (step 2). If it exists, name it in the item: "Uses the existing member search (`lib/members/search.ex`)". The gap was only in what was written. Cite where you found it.
2. **Name what's genuinely missing.** Put it under Dependencies with its owner and whether that's agreed: `[TBC: who owns the member search, and is it due before this?]`. If it must come first, record the order ("after #87") and check that each item still ships on its own.
3. **Re-cut a layer into a slice.** If the item is one layer ("build the loans API"), propose joining it with its sibling items and cutting thinner slices, each through every layer: "show one member's loans at the counter" rather than "loans API" plus "loans screen". Suggest `/slice` for the cut. Don't make it yourself without asking.
4. **Change the axis.** If two items only work together, split along a different line: by workflow step (reserve, then collect), by user (member, then volunteer), or by input (one tool, then several). Never by layer, and never into a "phase one" that ships nothing.
5. **Keep the guardrails in.** Don't make an item look independent by moving its tests, permission checks or data-loss protection to a later item. If the team decides to defer one, record it under Dependencies as a decision, with who agreed it.

Each move changes the item, so mark the result `[Proposal]` until the team agrees it.

## Worked example

Original:

> **Find a tool by name**
> Members should be able to search the catalogue by tool name. Should be fast.

Revised. The user confirmed the "who" and the "why" in the interview, the domain model gave the terms, and the threshold is unknown:

```markdown
## Description
As a member planning a job at home, I want to find a tool by name, so that I can check the library has one free before I travel in.

## Acceptance criteria
1. Searching for a tool by name shows each matching tool and whether it is on loan. (source: docs/domains/lending.md § Language, "Loan")
2. [Proposal 1] A search with no matches shows "No tools found" rather than an empty page.
3. Results appear within [TBC: maximum seconds on a phone over a slow connection?].

## Examples
- **The one with a free tool:** Given the catalogue has a hedge trimmer that isn't on loan, when I search "hedge trimmer", then I see it marked as available.
- [Proposal 2] **The one with a typo:** Given no tool matches "hedge trimer", when I search for it, then I see "No tools found".

## Open questions
- What's the time limit on a slow connection? Blocks starting: no. The search can be built first, and the limit is checked before release.

## Verification
- [Proposal 3] Integration tests: a matching name shows the tool and whether it's on loan (AC1), and a name with no matches shows "No tools found" (AC2).
- [Proposal 4] Journey test: search from the home page on a phone-sized screen and see the tool.
- [Proposal 5] A timing of the search on a throttled connection, recorded against AC3's limit once it's set.
- [Proposal 6] Screenshots of the found and not-found results at phone width.
- [Proposal 7] README "Searching" section updated to cover search by name.
```
