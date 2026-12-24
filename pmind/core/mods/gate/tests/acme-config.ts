// The made-up acme brain's config (examples/acme-notes), as scripts/make_config.py writes it for a
// brain with no Repos, Locks, Machines or Private paths: the core-alone case. brainRoot is moved
// under a test home.
import type { BrainConfig } from '../hooks/shared/brain-config'

export const ACME: BrainConfig = {
  "brainRoot": "~/Projects/acme-notes",
  "owner": {
    "name": "Kestrin",
    "chatHandle": "@kestrin"
  },
  "people": [
    "Quessa",
    "Brannick",
    "Solvi",
    "Velloe"
  ],
  "agentTypes": [
    "audit",
    "fix",
    "research",
    "code-read",
    "prod-pull"
  ],
  "writeGates": {
    "ask": [
      "mcp__claude_ai_Linear__",
      "mcp__claude_ai_Slack__"
    ],
    "deny": [],
    "yesCovers": {
      "session": []
    }
  } as { ask: string[]; deny: string[] },
  "ticketTool": {
    "connectorPrefix": "mcp__claude_ai_Linear__",
    "bulletMarker": "*",
    "noDates": true,
    "noAssignees": true
  },
  "chat": {
    "connectorPrefix": "mcp__claude_ai_Slack__",
    "sendTools": [
      "mcp__claude_ai_Slack__slack_send_message",
      "mcp__claude_ai_Slack__slack_schedule_message"
    ]
  },
  "writing": {
    "emDashes": "zero",
    "bareLines": true,
    "bulletCeiling": 20,
    "floorPercent": 15
  },
  "index": {
    "maxBytes": 15360,
    "maxLines": 160
  },
  "fanOut": {
    "threshold": 8,
    "block": true
  },
  "draftsDir": "drafts",
  "receiptsDir": "~/.claude/deslop-receipts",
  "layers": {
    "person": "personal",
    "company": "company"
  },
  "rulesRoots": [],
  "rulesIndex": "",
  "agentLines": "",
  "replyExamples": "",
  "titles": {
    "rulesFile": "",
    "examplesKept": 20
  },
  "paths": {},
  "repos": {},
  "private": {},
  "generatedFiles": [],
  "locks": [],
  "testAccounts": [],
  "machines": {},
  "deniedAgentTypes": [],
  "ticketPrefixes": {
    "projects": [
      "ACME-P-"
    ],
    "issues": [
      "EDIT-",
      "SYNC-",
      "GROW-"
    ]
  },
  "templates": {
    "prd": "templates/prd.md",
    "productUpdate": "templates/product-update.md"
  },
  "checks": {},
  "fires": {
    "dir": "~/.claude/mod-fires"
  },
  "agentColors": {},
  "browser": {
    "macApp": ""
  },
  "commits": {
    "skip": []
  }
}

