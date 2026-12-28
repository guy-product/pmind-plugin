---
kind: changelog
dest: answer
floor: config
review_from: 400
stress: changelog
facts: warn
checks_off: [meta-scan/names, meta-scan/change]
---

# Kind: changelog

The weekly changelog post. `core/scripts/ship.py` reads the front matter above.

- Dest `answer`: bare lines when PERSONAL.md § Writing taste sets Bare lines: yes
- Floor `config`: config `writing.floorPercent`
- Stress kind `changelog`: the stress skill is the review; de-slop runs once, here, never again after the stress run
- Off: the meta scan's `change` row, and a row with group `names` if your checks.json adds one (the starter library has none); a changelog names people and says what changed
