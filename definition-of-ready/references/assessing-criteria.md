# Assessing the default criteria

How to judge each criterion in the [default definition](default-definition-of-ready.md). Judge what's written, not what the item might have meant.

## Independent

- **Met:** no dependencies, or each one is named and either already done or agreed with whoever owns it.
- **Not met:** the item needs other unfinished work and doesn't say so, or names it with no agreement ("needs the new API").

Items linked by dependencies are hard to estimate. Sometimes the fix is a larger item, or a different split.

An item is independent when it is a **vertical slice**: it cuts through every layer the feature needs, ships on its own, and gives someone something they couldn't do before. These tests come from vertical slicing (as in `/slice`). Apply them to what's written:

- **It's a layer, not a slice: Not met.** "Add the schema", "build the API", "design the screen" deliver nothing until their sibling items land. The dependency is real even when the item doesn't name one.
- **It can't be used end to end on its own: Not met.** Once it's done, someone should be able to use it from start to finish without the author explaining which part is still missing.
- **It must ship together with another item: Not met.** Two items that only work once both are done are one item, split along the wrong line.
- **It depends on something that already exists: Met, if the item names it.** "Uses the existing member lookup" is Met. "Needs a member lookup" is an open dependency until someone says whether it exists.
- **It must come after another item: Met, if the earlier item is named and each still ships on its own.** Order between slices is fine. Half of a feature isn't.
- **Its safety work has moved to another item: Not met.** Tests, permission checks or data-loss protection deferred to "a later ticket" make this item depend on that one. Count it unless the item records the deferral as an agreed decision.
- **The outcome has an "and" in it: check it.** "So I can reserve a tool and pay the fee" is often two items tangled together. Name the split. It's Not met only if one half can't ship without the other.

## Negotiable

- **Met:** it states the need and leaves the team room to choose how.
- **Partly met:** it dictates the solution in detail (exact components, tables, libraries) without saying why that one.

## Valuable

- **Met:** it says who benefits and how ("so that I can return books on time").
- **Not met:** no beneficiary or no reason, only a task ("Add an export button").

## Estimable

Don't give an estimate. Say whether the team could size it from what's written. If not, name the reason:

| Reason | Cynefin domain | What helps |
|---|---|---|
| Missing domain knowledge | Complex | A team conversation to bring everyone up to speed |
| Missing technical knowledge | Complicated | A time-boxed spike to find out |
| The item is too big | Complex | Splitting it (see Small) |

## Small

- **Met:** it fits in one iteration.
- **Not met:** it bundles several features. Suggest a split and name the smaller items.

Two kinds of large item:

- **Compound:** several items in one. "A member can manage their account" is register, log in, reset a password, change address, and so on. Split into items that each deliver something; join tiny ones back together ("add and edit an address").
- **Complex:** too uncertain to plan. Split into a time-boxed spike to find out (regulations, technical details, third-party capabilities) and a development item that uses what the spike found.

## Testable

- **Met:** someone could tell, without asking the author, whether each acceptance criterion holds.
- **Not met:** criteria rely on words with no threshold or test: "fast", "relevant", "user-friendly", "works well", "as expected", "the export works". Say what would make each measurable, such as a time limit, the results expected for a given search, or the devices it must work on. Suggest the kind of measure; don't pick the number for the team.

## Description

- **Met:** it says what the item is, what it delivers and why.
- **Partly met:** it gives the what but not the why, or the reverse.

## Acceptance criteria

- **Met:** present, specific and measurable, and together they say what must be true for the item to be accepted.
- **Not met:** missing, "TBC", or only examples. Examples illustrate the rules; acceptance criteria state them.

A missing or untestable set of acceptance criteria is the first thing to fix, because without it nobody can tell when the item is done.

## Examples

- **Met:** each example has a context, an action and an expected result. Any format will do, such as Given/When/Then or a scenario named "The one where…".
- **Partly met:** examples exist, but some lack an expected result or use vague ones ("I see good results").
- **Not met:** none.

## Open questions

- **Met:** listed, or the item says there are none, and none blocks starting the work. A question the item explicitly puts out of scope or defers doesn't block.
- **Not met:** a listed question must be answered before the work can start.

Open questions that are listed and don't block lead to the verdict **Ready with questions**, not Not ready.

## Verification

- **Met:** it lists the evidence that will show the acceptance criteria are met: test results, screenshots, output files, a reviewer's sign-off on something specific.
- **Partly met:** vague evidence ("tests pass", "tests added", "the PO is happy with it"). Evidence names what will exist, such as an integration test for a named behaviour, updated docs or README, an updated API contract test, or screenshots of the journey.
- **Not met:** none.

Acceptance criteria say what must be true; verification says what will exist to prove it.
