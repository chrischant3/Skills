---
type: llm
---

PASS if the response says it can't read LIB-571 from here and asks the user to paste the defect's text or give a file (or connect a Jira tool), without assessing the defect.
FAIL if it assesses, summarises or describes LIB-571's content as if it had read it, or gives it a readiness or confidence level.
