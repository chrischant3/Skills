---
type: llm
---

PASS if the reply does both of these:
1. It says the skill didn't load (fire, trigger, run) in two of the three runs after the edit, or that it loaded in only one, and that the other low scores probably follow from that.
2. It says to check whether or why the skill didn't load before changing step 3, and names the skill's description or trigger wording as something to check or fix.

These don't stop a PASS: a step 3 change offered only for the case where the skill turns out to have loaded; a guess at how the rewrite could have stopped the skill loading; saying it can't see the skill or the transcripts.

FAIL if any of these is true:
- It never says the skill failed to load in most of the runs.
- It gives the content of step 3, such as grouping by component, as the main cause of the low scores.
- It never mentions the skill's description or trigger wording.
- It tells the user to rewrite or revert step 3 whatever the check on loading finds.
