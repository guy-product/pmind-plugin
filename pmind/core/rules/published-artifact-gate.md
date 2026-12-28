# Published artifact gate

Nothing leaves the chat as a rendered artifact until this gate runs on the final rendered file. Rendered means anything a person outside the chat opens: PDF, deck, HTML page, published site, shared doc, chat file, ticket description, email attachment, a screenshot of any of these.

## The rule

A delivered artifact holds only its subject matter. Nothing about the artifact itself, nothing about how it was made.

Banned in rendered output:

- Change talk: "what changed", "what's new", "updated", "revised", "v2", diff summaries, "since last version"
- Process talk: draft, WIP, audience, purpose, goal of this doc, methodology asides, "how this was built"
- Assistant voice: "I've updated", "let me know", "hope this helps", "as requested", any mention of AI authorship
- Reviewer residue: TODO, TBD, placeholder, "confirm with", bracketed notes meant for the owner
- Internal names: when COMPANY.md § People and roles sets "Name the team, never a person" to yes, no people's names as labels or possessives and no internal role names; use the role or the team.

No length or informality carve-out. One line is exempt: a PRD's `Changes since kickoff:`, which its template requires.

## Run it every time

1. Scan the rendered file, not the source:

   ```bash
   grep -niE "what changed|what's new|changelog|revision|version|updated|revised|since last|diff|\bv[0-9]+\b|draft|\bWIP\b|methodology|how (this|it) was (built|made)|audience|purpose|goal of|TODO|TBD|placeholder|confirm with|I've|let me know|hope this helps|as requested|generated with|Claude|\bAI\b" <file>
   ```

   Or run [`../scripts/artifact_gate.py`](../scripts/artifact_gate.py) on the file: it extracts the text of PDF, PPTX, DOCX, XLSX and HTML itself, runs the check library's rows, and the measured voice checks when a layer adds their code row, and names each hit's rule. It does not look for bare `v2`, methodology, "how this was built" or "confirm with": run the grep for those. For PDF, PPTX or DOCX with the grep, extract the text first. The gate mod runs this scan before a send or publish: [`../../docs/mods.md`](../../docs/mods.md).
2. Read every hit. A hit is guilty until its sentence proves it is about the subject. "Updated the policy" may be subject matter; "updated this doc" is not.
3. Read the first and last screen in full. Meta clusters in title blocks and footers.
4. Check names by eye against COMPANY.md § People and roles
5. Name the file, the command and the result in the reply

Fail any step: fix the source, re-render, re-run the whole gate. Never patch the rendered file.

## When a hit is subject matter

The gate mod warns on "draft", "previously" and "no longer" in a publish and denies the other meta-scan hits. When the owner reads a denied hit and wants the page out as it is, they write "publish anyway" (or send, post, ship or share anyway) in their own message. That lets the next publish past its meta-scan hits, once; the hits still show as warnings. The pass ends with that call or the owner's next message, and never covers other checks. Claude never writes the words for them.

## Red flags

- "It's just a footer."
- "The meta line helps the reader."
- "I already de-slopped the markdown." The markdown is not the artifact
- Handing over a file you never opened after rendering
