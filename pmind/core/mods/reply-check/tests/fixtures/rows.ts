// A sample checks.json for the reply-check tests: reply and ask rows with made-up names. Data only.
export default {
 "version": 1,
 "about": "Sample rows for the reply-check tests: reply and ask rows, names made up.",
 "checks": [
  {
   "id": "em-dash",
   "group": "reply",
   "tiers": {
    "reply": "block"
   },
   "match": "pattern",
   "patterns": [
    "—"
   ],
   "scope": "nocode",
   "message": "an em dash: rewrite the sentence without it",
   "rule": "company/CLAUDE.md § Writing",
   "source": "reply-check fixture row"
  },
  {
   "id": "em-dash",
   "group": "spaced-hyphen",
   "tiers": {
    "reply": "block",
    "ship": "block",
    "send": "block"
   },
   "match": "pattern",
   "patterns": [
    "(?:(?<=[A-Za-z])|(?<=[A-Za-z][)\"'\\]]))[ \\t]+-[ \\t]+(?=[\"'(\\[]?[A-Za-z])"
   ],
   "scope": "plain",
   "unlessLine": "^\\s*\\|",
   "message": "a spaced hyphen used as a dash: rewrite the sentence without it",
   "rule": "company/CLAUDE.md § Writing",
   "source": "reply-check fixture row"
  },
  {
   "id": "vocab-ruled-out",
   "group": "spine",
   "tiers": {
    "reply": "block",
    "ship": "block"
   },
   "match": "pattern",
   "patterns": [
    "\\bspines?\\b"
   ],
   "flags": "i",
   "scope": "nocode",
   "message": "\"{match}\" is a word the owner ruled out: the plain thing",
   "rule": "person/rules/writing/words-and-names.md § No invented words",
   "source": "reply-check fixture row"
  },
  {
   "id": "vocab-ruled-out",
   "group": "mint",
   "tiers": {
    "reply": "warn",
    "ship": "warn"
   },
   "match": "pattern",
   "patterns": [
    "(?<![\\w/.`\\[#-])mint(s|ed|ing)?(?![\\w/`\\]-]|\\.\\w)"
   ],
   "flags": "i",
   "scope": "nocode",
   "message": "\"{match}\" is a word the owner ruled out: create, and recast the sentence",
   "rule": "person/rules/writing/words-and-names.md § No invented words",
   "source": "reply-check fixture row"
  },
  {
   "id": "vocab-ruled-out",
   "group": "parked",
   "tiers": {
    "reply": "warn",
    "ship": "warn"
   },
   "match": "pattern",
   "patterns": [
    "(?<![\\w/.`\\[#-])park(?:ed|ing)(?![\\w/`\\]-]|\\.\\w)"
   ],
   "flags": "i",
   "scope": "nocode",
   "message": "\"{match}\" is a word the owner ruled out: name the action and its trigger: reopens on <date>",
   "rule": "person/rules/writing/words-and-names.md § No invented words",
   "source": "reply-check fixture row"
  },
  {
   "id": "vocab-ruled-out",
   "group": "fast lane",
   "tiers": {
    "reply": "warn",
    "ship": "warn"
   },
   "match": "pattern",
   "patterns": [
    "(?<![\\w/.`\\[#-])(?!(?-i:Fast\\s+Lanes?)(?![\\w/`\\]-]|\\.\\w))fast\\s+lanes?(?![\\w/`\\]-]|\\.\\w)"
   ],
   "flags": "i",
   "scope": "plain",
   "message": "\"{match}\" is a word the owner ruled out: priority booking",
   "rule": "person/rules/writing/words-and-names.md § No invented words",
   "source": "reply-check fixture row"
  },
  {
   "id": "vocab-ruled-out",
   "group": "Demo build",
   "tiers": {
    "reply": "warn",
    "ship": "warn"
   },
   "match": "pattern",
   "patterns": [
    "^[ \\t]*\\|.*(?<![\\w/.`\\[#-])Demo\\s+builds?(?![\\w/`\\]-]|\\.\\w)",
    "\\b(?:roles?|columns?|owners?|seats?|titles?|position|as(?:\\s+the)?|by)\\s*[:=]?\\s*[\"'*]*Demo\\s+builds?(?![\\w/`\\]-]|\\.\\w)",
    "(?<![\\w/.`\\[#-])Demo\\s+builds?[\"'*]*\\s*(?:roles?|columns?|leads?|seats?|titles?)\\b",
    "(?<![\\w/.`\\[#-])Demo\\s+builds?[\"'*]*\\s*[:=]\\s*(?-i:[A-Z][a-z]+)(?:\\s+(?-i:[A-Z][a-z]+))?\\s*(?:[,;.)]|$)"
   ],
   "flags": "i",
   "scope": "nocode",
   "message": "\"{match}\" is a word the owner ruled out: Developer",
   "rule": "person/rules/writing/words-and-names.md § No invented words",
   "source": "reply-check fixture row"
  },
  {
   "id": "vocab-unknown",
   "tiers": {
    "reply": "warn",
    "ship": "warn"
   },
   "match": "code",
   "in": "mods/reply-check, scripts/ship.py",
   "message": "a capitalized or hyphenated term in none of the owner's messages, the terms file or the cited source",
   "rule": "person/rules/writing/words-and-names.md § No invented words",
   "source": "reply-check fixture row"
  },
  {
   "id": "bullet-words",
   "group": "reply",
   "tiers": {
    "reply": "warn"
   },
   "match": "logic",
   "logic": "bulletWords",
   "minWords": 150,
   "message": "a bullet of {match}, over the ceiling: split or cut it",
   "rule": "person/rules/writing/voice.md § Tightening",
   "source": "reply-check fixture row"
  },
  {
   "id": "joined-bullet",
   "group": "reply",
   "tiers": {
    "reply": "warn"
   },
   "match": "pattern",
   "patterns": [
    "^[^,]*, (?:and|so|which|because) "
   ],
   "scope": "bullets",
   "minWords": 150,
   "message": "a bullet joined by \"{match}\": two facts, two bullets",
   "rule": "person/rules/writing/voice.md § Tightening",
   "source": "reply-check fixture row"
  },
  {
   "id": "word-count",
   "tiers": {
    "ship": "report",
    "reply": "warn"
   },
   "match": "code",
   "in": "scripts/ship.py, mods/reply-check",
   "message": "a tighten pass with no word counts before and after",
   "rule": "person/rules/writing/voice.md § Tightening",
   "source": "reply-check fixture row"
  },
  {
   "id": "draft-receipt",
   "tiers": {
    "reply": "block"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "the reply shows draft text, or offers text for a pick, with no ship receipt for its current sha",
   "rule": "person/rules/writing/voice.md § De-slop",
   "source": "reply-check fixture row"
  },
  {
   "id": "line-cite",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a brain markdown file cited by line number: cite it by section",
   "rule": null,
   "source": "reply-check fixture row",
   "noHome": "no rules file section holds this rule yet",
   "params": {
    "alsoBrain": [
     "shared/notes/"
    ]
   }
  },
  {
   "id": "bare-ticket-id",
   "tiers": {
    "reply": "block"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a ticket id with no title: give its title",
   "rule": "person/rules/writing/words-and-names.md § No invented words",
   "source": "reply-check fixture row"
  },
  {
   "id": "a-or-b",
   "tiers": {
    "reply": "warn",
    "ask": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a question with no named options or no Other line",
   "rule": "person/rules/replies/replies.md § Questions as A or B",
   "source": "reply-check fixture row"
  },
  {
   "id": "yes-no-ask",
   "tiers": {
    "reply": "warn",
    "ask": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a Yes/No question with no named options",
   "rule": "person/rules/replies/replies.md § Questions as A or B",
   "source": "reply-check fixture row"
  },
  {
   "id": "colorful",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a reply over 40 words with no heading, code span or fence",
   "rule": "person/rules/replies/replies.md § Reply formatting",
   "source": "reply-check fixture row"
  },
  {
   "id": "clipboard",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "paste-ready text with no clipboard call",
   "rule": "person/rules/replies/replies.md § Paste-ready text",
   "source": "reply-check fixture row"
  },
  {
   "id": "draft-only",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a deck, ticket or post claimed changed with no write call",
   "rule": "person/rules/replies/replies.md § Drafts stay in the brain",
   "source": "reply-check fixture row"
  },
  {
   "id": "loop-in",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a teammate's sign-off proposed as a step the owner did not ask for",
   "rule": "person/rules/general/permissions.md § The owner sends",
   "source": "reply-check fixture row"
  },
  {
   "id": "personal-work",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a personal ask read a work calendar, the ticket tool, meeting notes, chat or the brain",
   "rule": "person/rules/personal/personal.md § Personal asks",
   "source": "reply-check fixture row",
   "params": {
    "personal": "\\b(trip|flights?|hotels?|vacation|holiday|airbnb|itinerary|restaurants?)\\b",
    "work": "\\b(acme|customers?|workspaces?|trials?|linear|prd|offsite|conference|sales|demo)\\b",
    "workTools": "calendar|linear|granola|slack"
   }
  },
  {
   "id": "agent-scope",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "an agent brief edits a deck, slides or a PRD and names nothing out of scope",
   "rule": "person/rules/general/owner-text.md § Match the original",
   "source": "reply-check fixture row"
  },
  {
   "id": "own-label",
   "tiers": {
    "reply": "warn"
   },
   "match": "pattern",
   "patterns": [
    "\\b(?:[Dd]ecks?|[Ll]ists?|[Pp]osts?|[Ww]eeks?)\\s+[A-C]\\b(?![-\\w])"
   ],
   "scope": "prose",
   "message": "it called something \"{match}\": use its real title (the Drive title, the post date)",
   "rule": "company/rules/decks/decks.md § Steps",
   "source": "reply-check fixture row"
  },
  {
   "id": "hedge-quote",
   "tiers": {
    "reply": "warn"
   },
   "match": "pattern",
   "flags": "i",
   "patterns": [
    "\\bin so many words\\b|\\b(?:never|doesn'?t|didn'?t|does not|did not) (?:actually |explicitly |directly |quite )?(?:say|says|said)\\b"
   ],
   "whenPrompt": "\\bquotes?\\b|\\bexact words\\b|\\b(?:where|when|what|which (?:line|call|meeting|thread))\\b[^.?!\\n]{0,40}\\b(?:said|says|mentioned|told|wrote)\\b|\\b(?:find|show|pull|give|get)\\b[^.?!\\n]{0,30}\\b(?:the line|the words|where \\w+ (?:said|says|say|mentioned|wrote))\\b|\\bdid \\w+ (?:say|mention|tell)\\b",
   "scope": "prose",
   "message": "it hedged with \"{match}\" on a quote the owner asked for: lead with the named speaker's line",
   "rule": "person/rules/general/owner-text.md § The owner recalls the quote",
   "source": "reply-check fixture row"
  },
  {
   "id": "typo-guess",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "the owner's word read as a typo with no brain-name check this turn",
   "rule": "person/rules/general/how-i-work.md § Odd words are names first",
   "source": "reply-check fixture row",
   "params": {
    "nameCheck": "competitors|prospects|slack_search_channels|channels?\\.md"
   }
  },
  {
   "id": "task-each",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "\"a task for each\" with fewer than 2 agents launched",
   "rule": "person/rules/general/operating.md § One agent per item or source",
   "source": "reply-check fixture row"
  },
  {
   "id": "memory-first",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "on a correction turn, memory was written before the fix agents launched",
   "rule": "person/rules/general/how-i-work.md § Fix the class",
   "source": "reply-check fixture row"
  },
  {
   "id": "pane-width",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a size change on a pane edited with no columns or width change",
   "rule": "person/rules/general/mods.md § Pane size means width",
   "source": "reply-check fixture row"
  },
  {
   "id": "config-claim",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a shortcut, menu path or after-restart promise with no look at this machine's settings",
   "rule": null,
   "source": "reply-check fixture row",
   "noHome": "no rules file section holds this rule yet",
   "params": {
    "looked": "acmeterm\\.json"
   }
  },
  {
   "id": "read-order-owner",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "an owner question answered from git authors with no team-file or ticket-tool read",
   "rule": "company/rules/tickets/tickets.md § Who owns what",
   "source": "reply-check fixture row",
   "params": {
    "areaFiles": "team\\.md",
    "areaTools": "sheets|linear"
   }
  },
  {
   "id": "read-order-brain",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a number question pulled data before any brain or past-session search",
   "rule": "person/rules/general/how-i-work.md § Check the brain before re-pulling data",
   "source": "reply-check fixture row",
   "params": {
    "dataTools": "query_bookings|bookinglog__(search|fetch)",
    "dataAgents": [
     "prod-pull",
     "code-read"
    ]
   }
  },
  {
   "id": "read-order-customer",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a customer-ask question read meeting notes before any chat search",
   "rule": null,
   "source": "reply-check fixture row",
   "noHome": "no rules file section holds this rule yet"
  },
  {
   "id": "read-order-dev-prep",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a dev prep ask with no live ticket-tool project read",
   "rule": "company/rules/tickets/tickets.md § Dev prep",
   "source": "reply-check fixture row"
  },
  {
   "id": "learning-first",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a data summary that opens with a table",
   "rule": "company/rules/data/data.md § Data summary = learnings",
   "source": "reply-check fixture row",
   "params": {
    "dataWords": "\\b(usage|sessions?|data|pull|db|workspaces?)\\b"
   }
  },
  {
   "id": "agenda-minutes",
   "tiers": {
    "reply": "warn"
   },
   "match": "pattern",
   "flags": "i",
   "patterns": [
    "^(?=.*\\b(?:minutes?|mins?|time slot|timebox)\\b).*\\?[ \\t]*$"
   ],
   "whenPrompt": "\\bagenda\\b",
   "scope": "prose",
   "message": "it asked about agenda time (\"{match}\"): leave the minutes as they fall",
   "rule": "company/rules/discovery/meetings.md § Agenda time: never ask",
   "source": "reply-check fixture row"
  },
  {
   "id": "restart-ask",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a resume or restart handed to the owner as their step",
   "rule": "person/rules/general/how-i-work.md § Permission blocks: park and continue",
   "source": "reply-check fixture row"
  },
  {
   "id": "retry-denied",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a denied call sent again unchanged",
   "rule": "person/rules/general/how-i-work.md § Permission blocks: park and continue",
   "source": "reply-check fixture row"
  },
  {
   "id": "save-offer",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a save offered instead of run",
   "rule": "person/rules/general/how-i-work.md § Commit without asking",
   "source": "reply-check fixture row"
  },
  {
   "id": "no-push",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a brain edit this turn with no git push",
   "rule": "person/rules/general/how-i-work.md § Commit without asking",
   "source": "reply-check fixture row",
   "params": {
    "pullBatch": "\\b(batch-pull\\.sh|run-queue\\.sh)\\b"
   }
  },
  {
   "id": "other-threads",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a \"still open\" tail from another thread, or the previous closing question again",
   "rule": "person/rules/replies/replies.md § Stay in the thread",
   "source": "reply-check fixture row"
  },
  {
   "id": "asked-already",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a suggestion to ask a named person with no chat read this turn",
   "rule": "person/rules/replies/replies.md § Check open asks before suggesting one",
   "source": "reply-check fixture row"
  },
  {
   "id": "reask",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a \"push to the tracker\" ask with no write, or a yes re-asked",
   "rule": "person/rules/general/how-i-work.md § Keep working, ask at the end",
   "source": "reply-check fixture row"
  },
  {
   "id": "greeting",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "message text that opens with a greeting by name",
   "rule": "person/rules/writing/voice.md § Tightening",
   "source": "reply-check fixture row"
  },
  {
   "id": "show-text",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a drafts edit with no fenced block in the reply",
   "rule": "person/rules/replies/replies.md § Paste-ready text",
   "source": "reply-check fixture row"
  },
  {
   "id": "bare-lines",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "paste-ready text as a blockquote, or with markers or closing periods",
   "rule": "person/rules/replies/replies.md § Paste-ready text",
   "source": "reply-check fixture row"
  },
  {
   "id": "md-fence",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a markdown fence with ## lines",
   "rule": "person/rules/replies/replies.md § Reply formatting",
   "source": "reply-check fixture row"
  },
  {
   "id": "second-ask",
   "tiers": {
    "ask": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a second question dialog this turn after one with fewer than 4 questions",
   "rule": "person/rules/general/how-i-work.md § Keep working, ask at the end",
   "source": "reply-check fixture row"
  },
  {
   "id": "ask-names",
   "tiers": {
    "ask": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "file paths or bare ticket ids in a question",
   "rule": "person/rules/replies/replies.md § Questions as A or B",
   "source": "reply-check fixture row"
  },
  {
   "id": "recommendation-log",
   "tiers": {
    "ask": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a question answered with no recommendation log write that turn",
   "rule": "person/rules/replies/replies.md § Recommendation log",
   "source": "reply-check fixture row"
  },
  {
   "id": "deslop-mechanics",
   "group": "reply",
   "tiers": {
    "reply": "warn"
   },
   "match": "pattern",
   "patterns": [
    "\\bdeslop_verify\\b|\\breview rounds?\\b|\\brejected (?:review )?flags?\\b|\\bstage [0-5]\\b|\\b\\d+ ?% cut\\b"
   ],
   "flags": "i",
   "scope": "plain",
   "message": "de-slop mechanics (\"{match}\"): give the final text only; the words N -> M line is the one number shown",
   "rule": "person/rules/writing/voice.md § De-slop",
   "source": "reply-check fixture row"
  },
  {
   "id": "deslop-mechanics",
   "group": "receipt",
   "tiers": {
    "reply": "warn"
   },
   "match": "pattern",
   "patterns": [
    "\\breceipts?\\b"
   ],
   "flags": "i",
   "scope": "plain",
   "unlessPrompt": "\\bde-?slop\\w*|\\bdelsop\\w*",
   "message": "de-slop mechanics (\"{match}\"): give the final text only; the words N -> M line is the one number shown",
   "rule": "person/rules/writing/voice.md § De-slop",
   "source": "reply-check fixture row"
  },
  {
   "id": "another-tab",
   "group": "reply",
   "tiers": {
    "reply": "warn"
   },
   "match": "pattern",
   "patterns": [
    "\\bin (?:another|the other) tab\\b"
   ],
   "flags": "i",
   "scope": "plain",
   "message": "\"{match}\": list the item here with its checkpoint",
   "rule": "company/rules/open-items/open-items.md § Open lists",
   "source": "reply-check fixture row"
  },
  {
   "id": "which-channel",
   "group": "reply",
   "tiers": {
    "reply": "warn"
   },
   "match": "pattern",
   "patterns": [
    "\\bwhich channel\\b"
   ],
   "flags": "i",
   "scope": "plain",
   "message": "\"{match}\": the owner picks the channel; do not ask or name one",
   "rule": "company/rules/slack/posts.md § The owner picks the channel",
   "source": "reply-check fixture row"
  },
  {
   "id": "pick-vs-owner",
   "group": "reply",
   "tiers": {
    "reply": "warn"
   },
   "match": "pattern",
   "patterns": [
    "\\bagainst my (?:recommendation|pick)\\b|\\b\\d+ of \\d+ matched\\b"
   ],
   "flags": "i",
   "scope": "plain",
   "message": "\"{match}\": my pick vs the owner's goes in the recommendation log only",
   "rule": "person/rules/replies/replies.md § Recommendation log",
   "source": "reply-check fixture row"
  },
  {
   "id": "memory-name",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "a memory file name in a reply",
   "rule": "person/rules/writing/words-and-names.md § No invented words",
   "source": "reply-check fixture row",
   "params": {
    "copies": [
     "../shared/notes"
    ]
   }
  },
  {
   "id": "two-names",
   "tiers": {
    "reply": "warn"
   },
   "match": "code",
   "in": "mods/reply-check",
   "message": "one thing called by two names",
   "rule": "person/rules/writing/voice.md § The stages",
   "source": "reply-check fixture row",
   "params": {
    "script": "scripts/deslop_names.py"
   }
  }
 ]
}
