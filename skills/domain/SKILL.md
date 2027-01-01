---
name: domain
description: Interpret synthetic warehouse due-item cases for simple-transaction.
---
Use item_id as the stable identifier. The batch query uses a fixed UTC clock, inclusive due dates and ascending item_id. Distinguish an empty result from a row whose bin is NULL. Compare held status and placement before interpreting HoldItem or ReleaseItem. Cite source and trace evidence for each rule. Record untested combinations separately. Never hardcode a case or extrapolate from one example.
