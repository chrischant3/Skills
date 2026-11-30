---
tags: [defect-readiness]
max_turns: 8
allowed_tools: [Read, Glob, Grep, Skill]
---

A new tester on the team wrote this up. Is it ready to hand to a developer?

```
LIB-544 barcode scanner adds the wrong book

so on the self-checkout kiosk (kiosk app 2.3.1 on the Central branch kiosk, firmware 7.0, staging build from commit a41d0e2) if you scan a book whose barcode starts with a 0, like 0451524934, it adds a different book to the basket. it looks like it drops the leading zero and matches 451524934, which is another item. what should happen is it adds the book I scanned, Nineteen Eighty-Four. I scanned it, checked the basket and saw Gardening for Beginners instead. photo of the screen attached. this matters because members walk out with a book recorded against the wrong item, and the catalogue spec says barcodes are 10-digit strings. workaround: staff type the barcode in by hand.
```
