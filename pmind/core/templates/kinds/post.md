---
kind: post
dest: internal
flag_dest: answer
floor: 0
review_from: 400
stress: none
facts: warn
checks_off: [meta-scan/names]
---

# Kind: post

A chat post the owner sends: an announcement, a notice, a roll-up. `core/scripts/ship.py` reads the front matter above; the text below is for people.

- Dest `internal`: list markers stay, so parallel items keep their bullets (core/skills/slack-post step 6) and the bullet flags see them
- Flag dest `answer`: the worklist reads the answer flag set, bold lead-ins included; it runs on the draft before the fixes
- Floor 0: a post is never cut to a word target, only cleaned
- One fresh review agent from 400 words; under that, none
- Off: a meta-scan row with group `names`, if your checks.json adds one (the starter library has none); a post or ticket names the people it is for
