---
allowed-tools: Read,Glob,Grep,Write,Edit
disallowed-tools: Bash,WebFetch,WebSearch
permission-mode: dontAsk
max-budget-usd: 2
---
Daily brief for the PM Brain at @BRAIN@. Today is @TODAY@.
You run headless. Nobody will answer a question; decide by the brain's rules.

FIRST
Read @BRAIN@/AGENTS.md, @BRAIN@/company/COMPANY.md and @BRAIN@/personal/PERSONAL.md. Follow them, except where the limits below are stricter.
Then read @BRAIN@/.claude/commands/brief.md and run its steps 1 to 7. Skip step 8: this run never commits.

TOOLS
- A connector tool not in this job's allowed-tools is denied: treat its source as not connected and list it under Skipped
- There is no shell: skip step 2 of § Chat sweep, its `git log`. Before you file an ask, read @BRAIN@/knowledge/org/waiting-on-owner.md as it is now and the closed logs step 4 checks, and file nothing that is already in one of them
- To read the owner's tools, the owner adds each read tool by exact name to allowed-tools above, never a send, post, create, update or delete tool

LIMITS
- Write only @BRAIN@/drafts/@TODAY@-brief.md, the drafts/YYYY-MM-DD-prep-<first-last>.md files brief.md step 5 names, new asks in @BRAIN@/knowledge/org/waiting-on-owner.md (the chat sweep), and the Daily brief and Chat mentions rows' last run in @BRAIN@/knowledge/org/recurring-reads.md
- Edit nothing else
- No posts, sends, reactions, invite answers, ticket changes or commits; the owner reads the files and decides
- @BRAIN@/drafts/@TODAY@-brief.md exists already: stop and reply "already run today"

When done, reply with one line: the draft path and how many lines each section holds.
