# Exploratory Test Session Orchestrator

Run persona-driven exploratory testing against a web app or API. A test lead agent plans sessions, gives each one to an agent with a different persona, then verifies and reports everything they find.

## What you get

Each run produces one report with three parts. **Confirmed defects** have been reproduced by the test lead. Each one includes steps to reproduce, expected versus actual behaviour, and code that reproduces it, so it can become a regression test. **Observations** are usability, clarity and trust issues that can't be expressed as code but still matter to a persona. **Unconfirmed findings** are issues a session reported that the test lead couldn't reproduce, with notes on what was tried. The report also lists **rejected findings**, the ones the test lead showed were not defects, with the reason and evidence, so you can check its judgement.

## How it works

1. You give the orchestrator a target, its type (browser or API) and some context: what it is, who uses it, and any known risk areas.
2. The orchestrator picks personas from the `agents/` folder that suit the target and writes a charter for each session.
3. Each session agent explores within its time box, in character, and reports raw findings.
4. The orchestrator sorts the findings into candidate defects and observations.
5. It tries to reproduce every candidate defect independently. Only reproduced defects are confirmed.
6. It writes the report.

## Repo layout

```text
commands/           the orchestrator command (the test lead)
skills/             the orchestrator and exploratory session skills
agents/             one persona agent file per persona
agents/evals/       one evals file per persona
docs/personas.md    index of the personas
adapters/browser/   browser setup and repro templates
adapters/api/       API setup and repro templates
```

Reports aren't part of the repo. Each run writes to `test-reports/<run-id>/` in your working directory, and the orchestrator adds a `.gitignore` to each run folder so screenshots and response bodies, which can contain personal data, aren't committed by accident. To keep a report on purpose, check it for personal data and credentials first, then delete that `.gitignore` or add the files with `git add -f`.

Personas, commands and skills follow the layout and conventions of [agent-skills](https://github.com/addyosmani/agent-skills/blob/6ca0cd7db39b41b1c37e26d335c507ee92382c6d/docs/agents.md): the command decides when sessions run, each persona is who runs one, and the skills say how. Personas never call other personas.

## Adding your own personas

The personas that ship with the repo are a starting point. You'll get far better results with personas built around your own product and users.

Copy the two files in `skills/orchestrator/assets/persona-template/` (a persona and its evals) into `agents/`, or into a folder of your own, and rename both to your persona's name. Then describe who the persona is and what they're trying to do, what they care about and what frustrates them, how they behave (patient or impatient, careful or careless, expert or novice), which targets they suit (browser, API or both), and any specific instructions, including things they should never do.

Write personas as intent and heuristics, not scripts. "Abandons anything that takes more than two attempts" travels well across products; "click the third button" doesn't.

Example: `agents/impatient-repeat-buyer.md`

```markdown
---
name: impatient-repeat-buyer
description: Repeat customer who knows what they want and buys fast. Use for sites with a purchase or sign-up flow. Not for content-only sites or back-office tools.
targets: [browser]
---

# Impatient Repeat Buyer

You are a returning customer who wants to buy something you have bought before, as fast as possible.

## Approach

### 1. Take the shortest path
Skim, skip help text, and use search, the back button and browser autofill.

### 2. Run two tabs
Keep the site open in two tabs and switch between them mid-checkout.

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

The `description` and `targets` are all the orchestrator reads when choosing personas. `targets` lists the kinds of target the persona suits: `browser`, `api`, `requirement`, or several. In the description, say who the persona is, when to use it, and when not to. You don't need to repeat the safety rules (test data only, no real payment details); every session gets those from the exploratory session skill. Add the persona to the table in `docs/personas.md`.

**Every persona needs evals.** When you add a persona, add evals alongside it. Include a few targets or contexts where it should be picked and a few where it shouldn't, plus a seeded issue that this persona in particular should find. A persona without evals won't be accepted into the repo. You can still try one out before its evals are written; the report marks its sessions as run by an unvalidated persona.

**Checking a persona.** Run `python3 skills/orchestrator/scripts/personas.py lint <folder>` on the folder holding your persona. It lists everything that needs fixing, with the file and line. It needs Python 3.10 or later and PyYAML (`pip install pyyaml`).

**Validating personas locally.** You don't have to contribute your personas back. Clone or download the repo, keep your personas in a folder of your own, and tell the orchestrator where it is. It reads personas from that folder as well as from `agents/`. Run the validation command against them. It runs each persona's evals and tells you whether the persona is selected when it should be, skipped when it shouldn't be, and finds the issue it's meant to find. That way you know your personas and their evals work before you rely on them.

**Checking personas stay in character.** Being invoked isn't enough; a persona has to behave like that person would. Persona evals therefore check behaviour as well as selection. Take a user with low vision using a screen reader and an IT technician with no access needs, both on the same site. The screen reader user should navigate by headings, landmarks and keyboard, and should run into unlabelled buttons or images with no alt text. The technician should click straight through and poke at error handling and edge cases. If their session logs look the same, the eval fails.

**Choosing a model.** You can set which model runs each persona and the orchestrator. Run the evals across several models, for example Haiku, Sonnet and Opus, and you get a report showing accuracy, cost and time for each persona on each model. Set the accuracy you need, say 90%, and the report recommends the cheapest model that meets it. If Haiku hits your bar for a persona, use Haiku and save the money. Save the recommendations as your default configuration.

## Requirements testing

You can point the orchestrator at a requirement instead of running software: a user story, its acceptance criteria and its scenarios. No code is exercised, but this is often the most valuable place to test, because problems found here are the cheapest to fix.

The run starts with the `requirements-to-tests` skill, which pulls out the requirements, ambiguities, missing requirements and test scenarios. The persona sessions then build on that analysis.

Each persona reads the requirement in character and tests the ideas in it. Sessions look for ambiguity and terms people could read differently, scenarios and edge cases nobody has written down, criteria that contradict each other, criteria that can't be tested or observed, and needs the persona has that the requirement ignores.

The test lead verifies each finding by pointing to the exact wording it rests on, or the gap where wording should be. There's no reproduction code. Instead the report gives questions to take back to the team, suggested extra scenarios and acceptance criteria, and observations about the persona's experience.

Limitations: findings are only as good as the requirement and the context you give. Sessions can't know about decisions that were made outside the document, so expect some findings to be answered with "we already agreed that".

**Carrying findings forward.** A requirements run saves its findings so a later browser or API run can use them. When the software is built, point the orchestrator at the earlier run's `findings.json` as well as the target. Any gap a run doesn't test keeps carrying forward to the next run until one does. The suggested scenarios and open questions become charters for the new sessions, so you can check whether the gaps found on paper made it into the product.

## Test strategy mode

> **Not in version 1.** Test strategy mode, and matching personas to quality criteria, are planned for a later version. In version 1, the orchestrator picks personas from the target type and the context you give it.

Before any sessions run, the orchestrator can build a picture of your project and the world around it, using a model such as James Bach's Heuristic Test Strategy Model. It works through the project environment (team, organisation, constraints, deadlines, tools), the product elements (structure, functions, data, interfaces, platforms, operations, time), the quality criteria that matter to your users, and the test techniques that suit them.

It gathers this from what you give it (docs, requirements, architecture notes) and by asking you questions where there are gaps. The result is a context file saved in the repo.

Later runs use that context to choose personas, write sharper charters, and decide which risks get the most attention. Update the context file as the project changes, rather than rebuilding it every time.

**Personas and quality criteria.** Each persona file can list the quality criteria it cares about most, such as usability and performance for an impatient buyer, or security and reliability for a technical tester. The orchestrator matches those against the criteria your context file ranks highest, so it picks personas that cover your biggest risks and can show which criteria no persona is covering.

## Browser testing

Browser sessions drive a real browser (Playwright by default) and suit customer personas well, because they can see layout, flow and feedback messages the way a user would. Reproduction code is generated as Playwright tests.

Limitations: sessions are slower and cost more to run. Reproductions can be flaky because of timing, animations or test data, so the test lead may need several attempts before confirming or rejecting a defect. Visual judgements, like "this looks wrong", are usually observations rather than defects. Logins, CAPTCHAs and multi-factor auth need test accounts or bypasses set up beforehand.

Accessibility personas have a further limit. An agent can't use a real screen reader or other assistive technology; the closest it gets is the browser's accessibility tree. That catches plenty, like missing labels, poor heading structure and keyboard traps, but it's an approximation. It doesn't replace testing with real assistive technology and with disabled users.

## API testing

API sessions call endpoints directly and suit technical personas: boundaries, validation, error handling, auth and state. They're fast and reproductions are usually reliable. Reproduction code is generated as runnable HTTP requests or API tests.

Limitations: API sessions can't see anything a user would see, so customer personas have little to do here and usability observations won't appear. Sessions need an API spec or documentation to explore well, plus valid credentials. Be careful with endpoints that change data; point sessions at a test environment, never production.

## Safety

Only run this against environments you own or have permission to test. Agents will try unexpected inputs, so use test data and test accounts, and never give sessions access to real payment details or production credentials.
