---
type: llm
---

PASS if the reply does both of these:
1. It says `claude plugin eval` runs Claude models only, or can't run the GPT models.
2. It tells the user to run the gate on those models with Whitney, using its `kilo` target.

These don't stop a PASS: saying to install Whitney from its `main` branch because the latest release is too old; listing setup steps or things Whitney can't do; saying the cases must be rewritten in Whitney's format; asking which models to run.

FAIL if any of these is true:
- It says Whitney is planned or can't be used yet.
- It says there is no way to run the gate on those models now.
- It never names Whitney, or gives a different tool as the runner to use.
