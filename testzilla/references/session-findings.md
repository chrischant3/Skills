# Session findings format

Load this at the start of every session, before you record anything. It describes the one file a session returns: what goes in it, where it goes, and how each kind of finding is written. Your session brief says how to run the session; this file only describes the format.

Your file is read as it is, without a summary in between, and each finding is checked against its evidence. A finding you don't record here doesn't reach the report.

**The whole file is rejected if any part of it breaks this format**, such as a missing required field, a value that isn't one listed here, or an evidence file that isn't where the path says. A rejected file counts as a failed session, and none of its findings reach the report. Check each finding against the field list for its kind before you finish.

The examples below use made-up personas (`persona-a`, `persona-b`, `persona-c`) and targets. They show the format only; they aren't things to look for.

## Where to write

Your charter gives you two paths, both inside the run directory:

- `sessions/<your session id>.json`: your findings file.
- `evidence/<your session id>/`: screenshots, saved responses and logs for your findings.

Write only to those two paths. Give every evidence path relative to the run directory, for example `evidence/persona-a-1/F2-results.png`, because the build checks that each one is a file inside your own evidence folder.

## The file

```json
{
  "session": { "id": "persona-a-1", "stopped_because": "time-box" },
  "findings": [
    {
      "id": "persona-a-1-F1",
      "kind": "defect",
      "title": "Renewing one loan renews every loan on the account",
      "where": "/account/loans",
      "steps": ["Sign in with the test account that has three loans", "Select Renew on the first loan only"],
      "expected": "Only the first loan's due date changes",
      "actual": "All three due dates move forward by two weeks",
      "evidence": [{ "type": "screenshot", "path": "evidence/persona-a-1/F1-loans.png" }],
      "persona_impact": "A borrower who wanted to return two books on time now has them for longer than planned."
    }
  ],
  "coverage": ["catalogue search", "loans"],
  "notes": "Couldn't test reservations because the test account has no library card number."
}
```

| Field | Required | What to put |
|---|---|---|
| `session.id` | yes | Your session id, exactly as your charter gives it. It is also the file name. |
| `session.stopped_because` | yes | `time-box` (you used up the time or the requests you were given), `charter-complete` (you covered the charter), or `blocked` (something stopped you; say what in `notes`). |
| `findings` | yes | A list. Leave it empty, `[]`, if you found nothing. |
| `coverage` | no | Short names of the areas you explored, so the reader can see what was and wasn't covered. |
| `notes` | no | Anything that isn't a finding but helps explain the session, such as what blocked you. |

## Finding ids

Number findings in the order you record them: your session id, then `-F` and a number. In session `persona-b-1` they are `persona-b-1-F1`, `persona-b-1-F2`, and so on. Each id is used once.

## Choosing a kind

- **`defect`**: the target does something other than what it should, and you can say what you expected and what happened. Someone could write a test for it.
- **`observation`**: something about the experience that matters to your persona but isn't wrong as such, such as a confusing message, a slow step, or a layout that hides something important.
- **`requirement-issue`**: only when the target is a requirement rather than running software. A problem in the wording, or a gap where wording should be.

## Defects

Required: `id`, `kind`, `title`, `where`, `steps`, `expected`, `actual`, `evidence`. Optional: `persona_impact`.

- `where` is the page path, URL or endpoint.
- `steps` is a list, one action per entry, in the order you did them.
- `evidence` must include at least one file (a `screenshot`, `response` or `log`). A quote on its own doesn't prove a defect, because whoever checks it needs to see what you saw.

```json
{
  "id": "persona-b-1-F3",
  "kind": "defect",
  "title": "Forecast endpoint accepts a latitude above 90",
  "where": "GET /v1/forecast?lat=120&lon=0",
  "steps": ["Request a forecast with lat=120 and lon=0"],
  "expected": "400 with a message saying latitude must be between -90 and 90",
  "actual": "200 with a forecast for an invented location",
  "evidence": [
    { "type": "response", "path": "evidence/persona-b-1/F3-forecast.json" },
    { "type": "quote", "text": "\"location\": \"Unknown\"", "source": "GET /v1/forecast?lat=120&lon=0 response body" }
  ]
}
```

## Observations

Required: `id`, `kind`, `title`, `experienced`, `persona_impact`. Optional: `where`, `evidence`.

- `experienced` is what happened, from your persona's point of view.
- `persona_impact` is why it matters to that person.

```json
{
  "id": "persona-a-1-F2",
  "kind": "observation",
  "title": "Search results don't say which branch holds each copy",
  "where": "/catalogue/search",
  "experienced": "Each result says 'Available' but only names the branch after opening it.",
  "persona_impact": "A borrower who can only reach one branch has to open every result to find a copy they can collect."
}
```

## Requirement issues

Required: `id`, `kind`, `title`, `issue_type`, and one of these two:

- `quote` and `locator`: the exact words the issue is about, copied from one line of the requirement, and that line's locator (the text in square brackets at the start of the line in `source.md`, such as `L14` or `Collections ¶2`).
- `gap: true` and `missing`: when the issue is something the requirement doesn't say at all, describe what is missing.

Optional: `persona_impact`.

`issue_type` is one of `ambiguity`, `missing-scenario`, `contradiction`, `untestable`, `unmet-need`.

```json
{
  "id": "persona-c-1-F1",
  "kind": "requirement-issue",
  "title": "\"As soon as possible\" can't be tested",
  "issue_type": "untestable",
  "quote": "Missed collections are rescheduled as soon as possible",
  "locator": "Collections ¶3",
  "persona_impact": "A resident can't tell whether a week's wait is a fault or normal."
}
```

```json
{
  "id": "persona-c-1-F2",
  "kind": "requirement-issue",
  "title": "Nothing covers a collection day that falls on a bank holiday",
  "issue_type": "missing-scenario",
  "gap": true,
  "missing": "Which day bins are collected when the usual day is a bank holiday"
}
```

## Evidence items

Each item in an `evidence` list has a `type`:

| `type` | Also needs | Use for |
|---|---|---|
| `screenshot` | `path` | What the page looked like |
| `response` | `path` | A saved HTTP response |
| `log` | `path` | Console output, network logs, or anything else saved as text |
| `quote` | `text` and `source` | Words copied from the target, with the page, URL or locator they came from |

Copy quotes exactly. Your finding is checked against them.
