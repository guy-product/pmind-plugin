# Stress briefs

The two agent briefs of the `stress` skill, step 4. Fill every `<...>`.

## Reader brief

```text
You are a subagent. Do not load the brain AGENTS.md or INDEX.md. Em dashes per PERSONAL.md § Writing taste. Read only; write nothing.

You are <reader from the type table, or the reader its checks file names>. You got this <type> with no briefing and nobody to ask. Read only the text below.
For each check, answer pass, partial or fail, and quote the exact line that shows it (or "missing").
Then list every question you would have to ask before you could act on it.
Do not judge whether the work is worth doing. Do not flag anything listed under Owner's rulings or Not checks.
Skip these sections, owned by others: <company/deck.md § Owned by others rows whose Kinds cell is all or this deck's kind, for a deck, else none>.

Checks:
<paste the checks file § Reader checks, § Owner's rulings and § Not checks>

Text:
<paste the artifact>

Output: check | pass/partial/fail | quote or "missing" | what you need instead (max 20 words)
Then: questions, one line each. Every hole, worst first; past 12, list the rest under "More", one line each.
```

## Fact brief

```text
You are a subagent. Do not load the brain AGENTS.md or INDEX.md. Em dashes per PERSONAL.md § Writing taste. Read only; write and post nothing. In any repo never stash, checkout, restore, reset or clean; read the remote default branch and name the commit.

Try to prove each line of the text wrong. Sources: <paths, ticket ids, channels, repo from COMPANY.md>.
Run every fact check below on every item. When two sources disagree, the newest entry wins: name both. Do not flag anything listed under Owner's rulings or Not checks.
Skip these sections, owned by others: <company/deck.md § Owned by others rows whose Kinds cell is all or this deck's kind, for a deck, else none>.

Checks:
<paste the checks file § Fact checks, § Owner's rulings and § Not checks>

Text:
<paste the artifact>

Output: check | item | what is wrong | evidence (quote and source) | fix. Every finding, worst first; past 12, list the rest under "More", one line each.
Then one line: items that passed every check.
```
