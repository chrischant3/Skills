# Project Instructions

## Problem Statement

This project builds AI skills that can be shared publicly. Each skill packages a repeatable workflow so that other people can install it and get the same result, without having to rebuild the workflow themselves.

Skills currently in this project:

- **Testzilla** (specs in `SPEC.md`, `SPEC-change-scope.md` and `CAPABILITY-MAP.md`): a code review Claude Code plugin that assesses complexity, reviews the tests' code, analyses a diff or PR, uncovers code that could be affected by the code changes, and assesses the test coverage of any impacted code.
- **requirements-to-tests** (`requirements-to-tests/`): reads a requirements document and produces a traceable analysis of requirements, ambiguities, missing requirements and test scenarios.
- **definition-of-ready** (`definition-of-ready/`, spec in `SPEC-definition-of-ready.md`): judges whether a story, requirement, spec or ticket is ready to start, against the team's own definition or a default built on INVEST. It reports what's missing and doesn't edit the item.
- **refine-to-ready** (`refine-to-ready/`, spec in `SPEC-refine-to-ready.md`): refines a story, spec or GitHub Issue until it meets the definition of ready. It works in a loop with `definition-of-ready`: that skill judges the item and this one fixes the gaps, then hands the revised item back to be judged again. Its tests check exact wording in `definition-of-ready` (the contract is listed in `SPEC-refine-to-ready.md`), so change the two skills together.
- **defect-pattern-analysis** (`defect-pattern-analysis/`, report spec in `SPEC-defect-report.md`): finds the types of defect that keep recurring in Jira, with counts and trends at team and pattern level, never for individuals. With local clones of the linked repos, it can also estimate where defects were introduced.
- **defect-readiness** (`defect-readiness/`, spec in `SPEC-defect-readiness.md`): judges whether one defect or a list gives a reader enough to reproduce the problem and start diagnosing it, with a confidence level, what's missing and how to improve the report. It reads Jira and GitHub Issues but never writes to them. It's separate from defect-pattern-analysis, which anonymises everything and never names a ticket.
- **reproduce-defect** (`reproduce-defect/`, spec in `SPEC-reproduce-defect.md`): follows a defect's steps to reproduce, or works them out when there are none, runs them locally from the project's README and reports one of six outcomes, then offers a failing test that proves the bug. It asks before reaching anything beyond the machine. Until the owner says it can be released, it gives updated steps to paste instead of writing to Jira or GitHub.
- **rules-audit** (`rules-audit/`, security spec in `SPEC-rules-audit-security.md`): audits instructions given to coding agents, such as `AGENTS.md`, `CLAUDE.md` and skills, for prompt engineering practice and security.
- **eval-driven-development** (`eval-driven-development/`, spec in `SPEC-eval-driven-development.md`): builds or changes a skill, prompt or rules file eval-first: write the cases, see them fail, make the change, then gate on the suite and a no-skill baseline.
- **eval-skill** (`eval-skill/`, spec in `SPEC-eval-skill.md`): assesses a skill on two models the user picks and reports what could be improved. It uses rules-audit for its audit, and eval-driven-development for the eval commands and to make improvements, so check it when you change either.
- **verifier** (`verifier/`): checks claims about finished work and writes an evidence-backed Pass, Fail or Inconclusive verdict. It advises and never blocks a merge.
- **Exploratory Test Session Orchestrator** (`test-orchestrator/`, specs in `SPEC.md` and `CAPABILITY-MAP.md`): a test lead agent runs persona-driven exploratory testing sessions against a web app, an API or a requirement, independently verifies what the sessions find, and produces a consolidated report of confirmed defects, observations and unconfirmed findings.

## Primary Users

Members of the public who install the skills. For the current skills, that is software engineers and software testers.

## Success Criteria

A skill is working when someone other than its author can install it, invoke it, and get a useful result. For Testzilla, that result is a report on its findings, suggested resolutions, and an offer to resolve them.

## Technology Stack

Skills are language and framework agnostic.

## Anatomy of a Skill

We follow the example set by agent-skills. See `docs/skill-anatomy.md`.

Testzilla includes these agents:

- **Test Reviewer:** reviews the tests in a diff, PR, or repo, and reports anything that doesn't follow good test automation standards.
- **Mutation Tester:** runs mutation tests on a diff, PR, or repo, and produces a report on the quality of each test it reviewed.

## Deployment Target

Published on the Claude Code plugin marketplace and as a public GitHub repository.

## Additional Context

Follow the patterns and rules in <https://github.com/addyosmani/agent-skills/>. The agent-skills plugin is being used to develop these skills, and this project should be easy to understand for anyone who uses agent-skills.

Because the skills are shared publicly, they must not contain secrets, personal data, or anything specific to the author's own business.

## Development Lifecycle

Follow this process when developing in this project, loading the specified skills for each step.

  1. Define: spec-driven-development
  2. Plan: /slice the story
  3. Pre-Build: Preparatory Refactor - Identify opportunities to introduce a refactor that would make a feature easy to implement.
  4. Build: incremental-implementation + test-driven-development, plus eval-driven-development when the change affects how a model behaves (a skill, prompt or rules file)
  5. Verify: test-driven-development, plus eval-driven-development for model behaviour, plus browser-testing-with-devtools when the change has a web UI
  6. Review before merging: code-review-and-quality + code-simplification + security-and-hardening + performance-optimization
  7. Ship: shipping-and-launch

## Signing Commits

Commits don't need to be signed, by the project owner or by agents. Nothing checks for signatures: changes reach `main` only through a pull request that passes the `Tests` check.

Agents commit with `git commit --no-gpg-sign`, so that a machine set to sign by default doesn't try to. They never load a signing key into `ssh-agent` or save its passphrase.
