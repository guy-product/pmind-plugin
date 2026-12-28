# auto-title

- Titles an untitled session with the first three words of its first real prompt, then swaps in Haiku's title of two to four words on the next prompt
- Every 5 real prompts Haiku is asked again; the title changes only when the overall work moved on
- A title set by hand stays for good, unless the whole title is a harness name ("Subagent Handback"); "Tool Call Parser" and "Final Report" stay
- Rules: the file config `titles.rulesFile` names (relative to `brainRoot`), its "Session title rules" section only, with the newest `titles.examplesKept` example lines
- No `titles.rulesFile`: `~/.claude/auto-title/titles.md`, else the seed rules in `hooks/title-seed.ts`
- A prompt that comments on the title is appended verbatim, with the date, to the rules file under "Session title corrections", which every later ask reads
- "The title should be X" (X quoted or starting with a capital) or "rename the session to X" sets X and keeps it; a lowercase X asks again, and a style ("bold", "centered") is taken as a page's title and ignored. A prompt that first asks for work on another titled thing ("add a modal, the title should be X"), or that names a part of a page ("keep the title bar visible"), is ignored too; say "the session title" in such a prompt. "Call the session X" needs the same quotes or capital, "call this session X" does not; "keep the title" keeps the current one; "bad title" and other comments ask again for a different title
- Options: `model` (default `claude-haiku-5-5`), `learnFromComments` (default on)
- Fires, each naming `checks.<id>.rule`: `harness-title` (block), `hand-title`, `retitle` and `feedback` (allow)
- Test: `claude plugin validate --strict core/mods/auto-title`, `claude plugin test core/mods/auto-title`

## Setup

```bash
claude plugin install auto-title@pmind
```
