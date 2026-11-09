# Exploratory Test Session Orchestrator (Skill Spec)

> **v1 scope.** This spec describes the full design. Version 1 covers browser and API targets, exploratory sessions, requirements mode (built on the `requirements-to-tests` skill), local persona validation and model comparison. Test strategy mode, quality-criteria coverage, and CLI and library targets are deferred to v2. See [CAPABILITY-MAP.md](CAPABILITY-MAP.md) for the modules and build order.

## Purpose

A skill and set of agents that runs persona-driven exploratory testing against any target. An orchestrator, acting as test lead, spins up a number of exploratory test sessions. Each session is run by an agent with a different persona, so the same product gets explored from several distinct angles. The orchestrator then collects the findings, verifies them, and produces a consolidated report that other testers can act on.

## Core concepts

**Orchestrator (test lead).** Plans the sessions, assigns a persona and charter to each, launches them, gathers results and independently verifies every reported issue before it goes in the final report.

**Session agents.** Each runs one time-boxed exploratory session with a single persona and charter, and reports what it found.

**Personas.** Define how an agent behaves, what it pays attention to and what it is capable of. Examples include a technical tester (boundaries, error handling, state, security-minded probing) and customer types (first-time visitor, impatient repeat buyer, low-confidence user, accessibility-dependent user). What a persona does depends on the target, so persona behaviour should be expressed as intent and heuristics rather than fixed scripts.

**Target.** Anything: a web app, an API, a CLI, a library. The target type determines which tools the agents use.

## Target adapters

Because the target can be anything, access to it should go through swappable adapters rather than one catch-all approach. Likely adapters are a browser adapter (for example Playwright) for web apps, an HTTP client for APIs, and a shell adapter for CLIs. The adapter also determines the language and framework used for reproduction code.

## Repository and customisation

The skill ships as a repo with a README so other testers can tailor it to their own context.

**Custom personas.** Testers add their own personas based on their product and users. Each persona can carry specific instructions: what it cares about, how it behaves, what it should and should not attempt.

**Target tailoring.** The README explains how to set the skill up for browser testing or API testing, and the limitations of each. For example, API sessions cannot surface visual or usability issues, and browser sessions are slower and more prone to flaky reproduction.

## Requirements mode

The target can also be a requirement: a story with acceptance criteria and scenarios. No code is exercised, but it is likely the most valuable place to test. Personas test the ideas for ambiguity, missing scenarios, contradictions, untestable criteria and unmet persona needs. The test lead verifies each finding against the exact wording or gap, and the output is questions, suggested scenarios and acceptance criteria, and observations rather than reproduction code.

Requirements findings feed later runs. Once the software exists, the orchestrator can take an earlier requirements report as input and turn its suggested scenarios and open questions into session charters, checking whether the gaps found on paper reached the product.

## Test strategy mode

A mode that builds context before testing, using a model such as the Heuristic Test Strategy Model. It maps the project environment, including the organisation around it, plus product elements, quality criteria and suitable techniques. It draws on supplied docs and asks the user questions to fill gaps. The output is a persistent context file that later runs use to choose personas, write charters and weight risks.

Personas declare the quality criteria they care about. The orchestrator maps these against the project's prioritised criteria to select personas and to flag criteria no persona covers.

## Session flow

1. The orchestrator takes the target, its type and any context (what it is, who uses it, known risk areas).
2. It selects personas relevant to that target and writes a charter for each session.
3. It launches the sessions, each with its persona, charter, adapter and time box.
4. Each session agent explores and returns raw findings and notes.
5. The orchestrator triages the findings into defects and observations.
6. For each candidate defect, the orchestrator independently attempts to reproduce it. Only reproduced defects are reported as confirmed.
7. The orchestrator produces the consolidated report.

## Outputs

### Confirmed defects

Every defect in the report has been reproduced by the test lead, not just reported by a session agent. This filters out hallucinated or misread issues. Each confirmed defect includes a title and description, the persona and session that found it, steps to reproduce, expected versus actual behaviour, supporting evidence where available, and reproduction code that demonstrates the defect. Where the adapter supports it, the reproduction code should be a runnable automated test (for example a Playwright test for web targets), so each confirmed defect can become a regression test once fixed.

### Observations

Findings that cannot be expressed as reproducible code, such as usability, clarity, trust or friction issues raised by customer personas, are kept as a separate category rather than discarded. Each observation records the persona, what was experienced, where it happened and why it matters to that persona.

### Unconfirmed findings

Candidate defects the test lead could not reproduce. These are listed separately with notes on what was tried, so a human can decide whether to investigate further.

## Evaluations

The skill ships with evals so changes to prompts, personas or adapters can be measured rather than guessed at.

**Seeded targets.** A small web app and API with known, documented defects, plus a requirement with planted ambiguities, gaps and contradictions. Each mode runs against its seeded target.

**What gets measured.** Detection rate: how many seeded issues are found and confirmed. False positive rate: confirmed defects that aren't real. Reproduction reliability: whether the generated repro code fails on the defect and passes once it's fixed. Persona distinctiveness: whether different personas find different things, or all behave the same. Coverage: whether the personas chosen cover the quality criteria the context file ranks highest.

**Persona evals.** Anyone adding a persona also adds evals for it. These check that the orchestrator selects the persona when it should and not when it shouldn't, given a target and context, and that the persona behaves as described once running, for example finding a seeded issue only that persona would care about.

**Local validation.** Users can download the repo and use it without contributing. A validation command runs the evals for their own private personas and reports pass or fail for selection, non-selection and expected findings.

**Behavioural evals.** Persona evals check that the persona responds in character, not just that it was invoked. Contrasting pairs, such as a low-vision screen reader user and an IT technician on the same target, must show clearly different navigation, focus and findings.

**Model comparison.** Users can choose which model runs each persona and agent, including the orchestrator. Evals can run the same persona across several models (for example Haiku, Sonnet and Opus) and report accuracy, cost and time for each. The report recommends the cheapest model that meets a user-set accuracy threshold, such as 90%, per persona or agent, and users can save those choices as their default configuration.

**Running them.** Evals run as a single command and produce a scorecard, so results can be compared across versions. Because agents aren't deterministic, each eval runs several times and reports the spread as well as the average.

## Open questions

- The file format for personas and how testers add them to the repo.
- How the orchestrator decides which personas suit a given target.
- Time box and number of sessions per run.
- Report format and where it is delivered.
