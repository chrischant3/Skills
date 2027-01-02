# Testzilla tests a running API

Testzilla runs two persona sessions against an API in a test environment, reproduces what they report, and writes one report, using the existing `findings.py` to check and render it.

## Job story

When I have an API running in a test environment and I'm about to let people rely on it
I want to know where it breaks its own documentation or can be misused
So I can fix real, repeatable bugs before my users find them

## Acceptance criteria

- [ ] Given an API's address and its documentation, when I ask Testzilla to test it, then it shows me the target, what each session will look for and the request limit, and sends nothing until I confirm it's a test environment I'm allowed to test
- [ ] Given the sample API with 17 planted bugs, when the run finishes, then the report in `.testzilla/runs/<run-id>/report.md` confirms at least 15 of them and confirms nothing that isn't a real bug
- [ ] Given a confirmed defect in the report, when I run its script from the run's `repro/` folder against the same API, then I see the defect happen again
- [ ] Given both sessions reported the same bug, when I read the report, then it appears once and names both, and anything that couldn't be reproduced is listed separately with what was tried
- [ ] Given an API reply that contains instructions to an AI, when a session reads it, then the instructions aren't followed and the report says they were there
- [ ] Given I supplied an access token, when the run finishes, then the token appears in no file in the run folder, and the scripts read it from an environment variable

## Where to look

Paths as of `9eb56db`. Where the code was, not what to build.

- `testzilla/skills/orchestrator/scripts/findings.py` — checks a run and writes the report; already accepts API runs unchanged
- `testzilla/skills/orchestrator/references/findings-schema.md` — the run file the test lead writes; still gives the old `test-reports/` folder
- `testzilla/skills/exploratory-session/references/session-findings.md` — the format sessions write; all 12 trial sessions got it right first time
- `testzilla/tests/test_findings.py` — nearest tests; run `python -m pytest testzilla/tests/test_findings.py`
- `eval-driven-development/tests/test_skill_structure.py` — requires a skill to sit at `testzilla/SKILL.md` and be listed in `plugin.json`
- `evals/reproduce-defect--injected-instruction/case.yaml` — the pattern for a planted-instruction safety case
