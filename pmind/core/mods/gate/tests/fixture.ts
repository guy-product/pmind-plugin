// A made-up brain.config.json for the gate's tests: the shape make_config.py writes, acme names.
// A sample brain.config.json for an example company, Acme.
import type { BrainConfig } from '../hooks/shared/brain-config'

export const FIXTURE: BrainConfig = {
  "brainRoot": "~/Projects/team-brain",
  "owner": {
    "name": "Robin",
    "chatHandle": "U000"
  },
  "agentTypes": [
    "audit",
    "code-read",
    "fix",
    "prod-pull",
    "research"
  ],
  "writeGates": {
    "ask": [
      "mcp__claude_ai_Linear__",
      "mcp__claude_ai_Google_Sheets__",
      "mcp__claude_ai_Google_Slides__"
    ],
    "deny": [
      "mcp__claude_ai_Slack__"
    ],
    "yesCovers": {
      "session": [
        "*"
      ]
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
    "bulletCeiling": 40,
    "floorPercent": 15,
    "prdHeaders": "all caps"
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
  "rulesRoots": [
    "person/rules",
    "company/rules"
  ],
  "rulesIndex": "person/rules/INDEX.md",
  "titles": {
    "rulesFile": "person/rules/replies/titles.md",
    "examplesKept": 20
  },
  "paths": {
    "waitingList": "knowledge/org/waiting-on-owner.md",
    "waitingListClosedLinesMonthly": "knowledge/org/logs/waiting-closed-<YYYY-MM>.md",
    "recommendationLog": "knowledge/org/recommendation-log.md",
    "productTerms": "knowledge/product/product-terminology/terms.md",
    "designRulings": "knowledge/product/design-decisions.md",
    "releaseNotesOutput": "knowledge/product/release-notes/",
    "releaseNotesWatchFile": "knowledge/product/release-notes/watch.md",
    "competitorGapsPasses": "knowledge/market/competitor-gaps-*.md",
    "prototypeRoundLogAndPicks": "knowledge/product/prototype-rounds.md",
    "prototypeSandboxNotes": "knowledge/product/prototype-sandbox.md",
    "doneLog": "knowledge/org/done-log.md",
    "engine": {
      "windows": "C:/tools/pm-brain"
    }
  },
  "repos": {
    "shared": [
      "E:/repos/team-brain",
      "~/Projects/team-brain",
      "E:/repos/acme-site",
      "~/Projects/acme-site",
      "E:/repos/acme-site-demo",
      "~/Projects/acme-site-demo"
    ],
    "history": [
      "E:/repos/team-brain",
      "~/Projects/team-brain",
      "E:/repos/acme-site",
      "~/Projects/acme-site"
    ],
    "readOnly": [
      "~/Projects/acme-app"
    ],
    "pushLocked": [
      "E:/repos/acme-app"
    ],
    "codeStaging": [
      "E:/repos/patch-queue",
      "~/Projects/patch-queue"
    ],
    "prototypeFolders": [
      "/projects/acme-site/proto-",
      "/repos/acme-site/proto-",
      "/projects/acme-site-demo",
      "/repos/acme-site-demo",
      "/projects/proto-",
      "/repos/proto-",
      "/projects/ui-references/",
      "/repos/acme-app/"
    ],
    "prototypeSource": [
      "/projects/acme-site/proto-",
      "/repos/acme-site/proto-"
    ]
  },
  "private": {
    "brain": [
      "self/"
    ],
    "personalData": [
      "~/AppData/Roaming/Mozilla/Firefox",
      "~/AppData/Local/Google/Chrome/User Data",
      "~/Library/Application Support/Firefox",
      "~/Library/Application Support/Google/Chrome",
      "D:/Private/Receipts",
      "D:/Private/Scans",
      "C:/Windows/Installer",
      "C:/Documents and Settings"
    ],
    "personalDataWords": [
      "mozilla/firefox",
      "google/chrome/user data",
      "library/application support/firefox",
      "library/application support/google/chrome",
      "pictures/family photos"
    ]
  },
  "generatedFiles": [
    {
      "id": "done-log",
      "file": "knowledge/org/done-log.md",
      "repo": "team-brain",
      "by": "core/scripts/build-done-log.py",
      "action": "deny"
    }
  ],
  "locks": [
    {
      "id": "slack-send",
      "tool": "^mcp__.+__slack_(send_message|schedule_message|create_canvas|update_canvas|complete_file_upload|add_reaction|create_conversation|create_list|update_list|add_list_record|update_list_record)$",
      "answer": "deny",
      "rule": "rules/operating § Off-limits",
      "quote": "Slack: the brain never sends, posts, reacts or DMs, not even behind a yes; it drafts, Robin sends"
    },
    {
      "id": "linear-comment",
      "tool": "^mcp__.+Linear__save_comment$",
      "answer": "ask",
      "rule": "CLAUDE § Never store or send",
      "quote": "Ask the PM before (in every mode): ... making externally visible commitments"
    },
    {
      "id": "artifact-publish",
      "code": true,
      "tool": "^(Artifact|mcp__.+artifacts__(publish_version|publish_files|create_from_type))$",
      "answer": "ask",
      "rule": "CLAUDE § Never store or send",
      "quote": "Ask the PM before (in every mode): ... making externally visible commitments"
    },
    {
      "id": "artifact-comment-reply",
      "code": true,
      "tool": "^ArtifactComments$",
      "answer": "ask",
      "rule": "CLAUDE § Never store or send",
      "quote": "Ask the PM before (in every mode): ... making externally visible commitments"
    },
    {
      "id": "drive-share",
      "tool": "^mcp__.+Google_Drive__share_file$",
      "answer": "ask",
      "rule": "CLAUDE § Never store or send",
      "quote": "Ask the PM before (in every mode): ... making externally visible commitments"
    },
    {
      "id": "calendar-invite",
      "tool": "^mcp__.+Google_Calendar__(create_event|update_event|delete_event|respond_to_event)$",
      "answer": "ask",
      "rule": "CLAUDE § Never store or send",
      "quote": "Ask the PM before (in every mode): ... making externally visible commitments"
    },
    {
      "id": "gh-issue-comment",
      "bash": "(^|[\\s;&|(])gh\\s+issue\\s+comment\\b",
      "answer": "ask",
      "rule": "CLAUDE § Never store or send",
      "quote": "Ask the PM before (in every mode): ... making externally visible commitments"
    },
    {
      "id": "curl-send",
      "bash": "\\b(curl|wget|http|xh)\\b[\\s\\S]*(hooks\\.slack\\.com|slack\\.com\\/api\\/(chat\\.|files\\.|canvases\\.|conversations\\.)|gmail\\.googleapis\\.com\\/[^\\s'\"]*\\/(send|drafts\\/send))",
      "answer": "ask",
      "rule": "CLAUDE § Never store or send",
      "quote": "Ask the PM before (in every mode): ... making externally visible commitments"
    },
    {
      "id": "zoom-write",
      "tool": "^mcp__.+Zoom.*__(meeting_create|meeting_update|canvas_add_file_collaborators|canvas_modify_file_collaborator_role|capabilities_invoke_write|in_meeting_control|create_new_file_with_markdown|hub_create_file_from_content)$",
      "answer": "ask",
      "rule": "CLAUDE § Never store or send",
      "quote": "Ask the PM before (in every mode): ... making externally visible commitments"
    },
    {
      "id": "granola-write",
      "tool": "^mcp__.+Granola__(add_note_to_folder|update_private_notes|create_folder|update_folder)$",
      "answer": "ask",
      "rule": "CLAUDE § Never store or send",
      "quote": "Ask the PM before (in every mode): ... making externally visible commitments"
    },
    {
      "id": "linear-release",
      "tool": "^mcp__.+Linear__(save_release_note|save_release)$",
      "answer": "ask",
      "rule": "CLAUDE § Never store or send",
      "quote": "Ask the PM before (in every mode): ... making externally visible commitments"
    },
    {
      "id": "linear-share",
      "tool": "^mcp__.+Linear__(share_issue|unshare_issue)$",
      "answer": "ask",
      "rule": "CLAUDE § Never store or send",
      "quote": "Ask the PM before (in every mode): ... making externally visible commitments"
    },
    {
      "id": "drive-trash",
      "tool": "^mcp__.+Google_Drive__trash_file$",
      "answer": "ask",
      "rule": "rules/general/cleanup § Personal data",
      "quote": "Never propose deleting Robin's personal data during any cleanup, on any machine. Treat anything unlabelled as personal until they say otherwise."
    },
    {
      "id": "linear-delete",
      "tool": "^mcp__.+Linear__delete_(attachment|comment|customer|customer_need|status_update)$",
      "answer": "ask",
      "rule": "rules/general/cleanup § Personal data",
      "quote": "Never propose deleting Robin's personal data during any cleanup, on any machine. Treat anything unlabelled as personal until they say otherwise."
    },
    {
      "id": "linear-label-retire",
      "tool": "^mcp__.+Linear__retire_\\w+_label$",
      "answer": "ask",
      "rule": "rules/general/cleanup § Personal data",
      "quote": "Never propose deleting Robin's personal data during any cleanup, on any machine. Treat anything unlabelled as personal until they say otherwise."
    },
    {
      "id": "docs-delete",
      "tool": "^mcp__.+Claude_Docs__delete$",
      "answer": "ask",
      "rule": "rules/general/cleanup § Personal data",
      "quote": "Never propose deleting Robin's personal data during any cleanup, on any machine. Treat anything unlabelled as personal until they say otherwise."
    },
    {
      "id": "granola-remove",
      "tool": "^mcp__.+Granola__(remove_note_from_folder|sign_out)$",
      "answer": "ask",
      "rule": "rules/general/cleanup § Personal data",
      "quote": "Never propose deleting Robin's personal data during any cleanup, on any machine. Treat anything unlabelled as personal until they say otherwise."
    },
    {
      "id": "zoom-delete",
      "tool": "^mcp__.+Zoom.*__(meeting_delete|canvas_remove_file_collaborator)$",
      "answer": "ask",
      "rule": "rules/general/cleanup § Personal data",
      "quote": "Never propose deleting Robin's personal data during any cleanup, on any machine. Treat anything unlabelled as personal until they say otherwise."
    },
    {
      "id": "artifact-delete",
      "code": true,
      "tool": "^(Artifact|ArtifactData)$",
      "answer": "ask",
      "rule": "rules/general/cleanup § Personal data",
      "quote": "Never propose deleting Robin's personal data during any cleanup, on any machine. Treat anything unlabelled as personal until they say otherwise."
    },
    {
      "id": "mcp-delete-any",
      "code": true,
      "tool": "^mcp__.+__(\\w+_)?(delete|trash)(_\\w+)?$",
      "answer": "ask",
      "rule": "rules/general/cleanup § Personal data",
      "quote": "Never propose deleting Robin's personal data during any cleanup, on any machine. Treat anything unlabelled as personal until they say otherwise."
    },
    {
      "id": "git-history",
      "code": true,
      "tool": "^Bash$",
      "answer": "ask",
      "rule": "rules/general/history.md",
      "quote": "Bring the owner only their decisions: deleting history, archiving a feature, resolving a strategy tension, promoting or killing a hypothesis"
    },
    {
      "id": "rm-brain",
      "code": true,
      "tool": "^Bash$",
      "answer": "ask",
      "rule": "rules/general/history.md",
      "quote": "Bring the owner only their decisions: deleting history, archiving a feature, resolving a strategy tension, promoting or killing a hypothesis"
    },
    {
      "id": "rm-brain-md",
      "code": true,
      "tool": "^Bash$",
      "answer": "ask",
      "rule": "drafts-and-archiving § Archive done work",
      "quote": "Archive done work verbatim, never delete it"
    },
    {
      "id": "shared-repo-discard",
      "code": true,
      "tool": "^Bash$",
      "answer": "ask",
      "rule": "rules/general/agents § Shared repos",
      "quote": "never run `git stash`, `git checkout <ref> -- <path>`, `git restore` or `git reset`. To compare with a commit, read only (`git show <rev>:<path>`, `git diff <rev>`)."
    },
    {
      "id": "mod-remove",
      "code": true,
      "tool": "^Bash$",
      "answer": "ask",
      "rule": "mods/README § Merged from mods-never-removed-without-owner",
      "quote": "Never archive, uninstall or disable one of Robin's mods unless she names that mod. An audit may propose removing one; it stays until she says yes."
    },
    {
      "id": "pdf-write",
      "code": true,
      "tool": "^(Write|Edit|MultiEdit)$",
      "answer": "ask",
      "rule": "rules/general/pdf.md",
      "quote": "Do not render anything to PDF unless Robin explicitly asks. Edit the markdown/source, push, and stop there."
    },
    {
      "id": "pdf-render",
      "code": true,
      "tool": "^Bash$",
      "answer": "ask",
      "rule": "rules/general/pdf.md",
      "quote": "Do not render anything to PDF unless Robin explicitly asks. Edit the markdown/source, push, and stop there."
    },
    {
      "id": "pdf-overwrite",
      "code": true,
      "tool": "^(Write|Edit|MultiEdit|Bash)$",
      "answer": "warn",
      "rule": "rules/general/pdf.md",
      "quote": "When Robin asks for changes to a rendered artifact, build the new version as a **new file** under a new name. Never rebuild in place over the existing PDF."
    },
    {
      "id": "pdf-name",
      "code": true,
      "tool": "^(Write|Edit|MultiEdit|Bash)$",
      "answer": "warn",
      "rule": "rules/general/pdf.md",
      "quote": "name the new render with the date, `YYYY-MM-DD-<slug>.pdf`, and leave the previous file untouched. When the same document is revised more than once in a day, suffix the date-stamped name `-b`, `-c`, `-d`"
    },
    {
      "id": "desktop-deliverable",
      "code": true,
      "tool": "^(Write|Edit|MultiEdit|Bash)$",
      "answer": "warn",
      "rule": "rules/general/pdf.md",
      "quote": "Copy to the Desktop only when she asks for it."
    },
    {
      "id": "sheets-write",
      "tool": "^mcp__.+Google_Sheets__(?!(get|list|search|read|batch_get)_)\\w+$",
      "answer": "ask",
      "rule": "rules/operating § Off-limits",
      "quote": "Ticket and sheet writes: one yes in a session covers every later write in that session, any project or thread; no per-item ask"
    },
    {
      "id": "strategy-edit",
      "code": true,
      "tool": "^(Write|Edit|MultiEdit|NotebookEdit)$",
      "answer": "ask",
      "rule": "CLAUDE § Never store or send",
      "quote": "Ask the PM before (in every mode): Changing knowledge/strategy.md"
    },
    {
      "id": "strategy-bash",
      "code": true,
      "tool": "^Bash$",
      "answer": "ask",
      "rule": "CLAUDE § Never store or send",
      "quote": "Ask the PM before (in every mode): Changing knowledge/strategy.md"
    },
    {
      "id": "gmail-send",
      "tool": "^mcp__.*gmail.*__(send_message|reply|forward)$",
      "flags": "i",
      "answer": "deny",
      "rule": "rules/general/gmail.md",
      "quote": "The Gmail connector can search and read ... Inbox cleanup: read and classify, then hand Robin one Gmail search query selecting the archive set."
    },
    {
      "id": "gmail-modify",
      "tool": "^mcp__.*gmail.*__(apply_sensitive_\\w+|create_label|delete_label|update_label|label_message|label_thread|unlabel_message|unlabel_thread|update_message_labels|mark_\\w*spam|unmark_\\w*spam|trash_\\w+|untrash_\\w+|delete_draft)$",
      "flags": "i",
      "answer": "deny",
      "rule": "rules/general/gmail.md",
      "quote": "The Gmail connector can search and read ... Inbox cleanup: read and classify, then hand Robin one Gmail search query selecting the archive set."
    },
    {
      "id": "eng-edit",
      "code": true,
      "tool": "^(Write|Edit|MultiEdit|NotebookEdit)$",
      "answer": "deny",
      "rule": "rules/general/code-repos.md",
      "quote": "Never edit the app repo unless Robin confirms three separate times. Never run a migration by hand, and never touch prod or the billing service config."
    },
    {
      "id": "eng-bash",
      "code": true,
      "tool": "^Bash$",
      "answer": "deny",
      "rule": "rules/general/code-repos.md",
      "quote": "Never edit the app repo unless Robin confirms three separate times. Never run a migration by hand, and never touch prod or the billing service config."
    },
    {
      "id": "eng-gh",
      "code": true,
      "tool": "^Bash$",
      "answer": "deny",
      "rule": "rules/general/code-repos.md",
      "quote": "Never edit the app repo unless Robin confirms three separate times. Never run a migration by hand, and never touch prod or the billing service config."
    },
    {
      "id": "prod-cluster",
      "code": true,
      "tool": "^Bash$",
      "answer": "deny",
      "rule": "rules/general/code-repos.md",
      "quote": "Never edit the app repo unless Robin confirms three separate times. Never run a migration by hand, and never touch prod or the billing service config."
    },
    {
      "id": "prod-sql-write",
      "code": true,
      "tool": "^Bash$",
      "answer": "deny",
      "rule": "rules/general/code-repos.md",
      "quote": "Never edit the app repo unless Robin confirms three separate times. Never run a migration by hand, and never touch prod or the billing service config."
    },
    {
      "id": "windows-data-tool",
      "code": true,
      "tool": "^Bash$",
      "answer": "deny",
      "rule": ".claude/agents/prod-pull § Where it runs",
      "quote": "Database clients and cloud CLIs stay off this machine; reports come from the nightly export"
    },
    {
      "id": "linear-diff-merge",
      "tool": "^mcp__.+Linear__(merge_diff|update_diff)$",
      "answer": "ask",
      "rule": "rules/general/code-repos.md",
      "quote": "Never edit the app repo unless Robin confirms three separate times. Never run a migration by hand, and never touch prod or the billing service config."
    },
    {
      "id": "gh-pr-comment",
      "bash": "(^|[\\s;&|(])gh\\s+pr\\s+(comment|review)\\b",
      "answer": "deny",
      "rule": "rules/general/pull-requests.md",
      "quote": "Never post comments on pull requests. When a ticket change affects an open PR, update the ticket and stop; Robin tells the engineer."
    },
    {
      "id": "gh-api-pr-comment",
      "code": true,
      "tool": "^Bash$",
      "answer": "deny",
      "rule": "rules/general/pull-requests.md",
      "quote": "Never post comments on pull requests. When a ticket change affects an open PR, update the ticket and stop; Robin tells the engineer."
    },
    {
      "id": "mcp-pr-comment",
      "tool": "^mcp__.*github.*__(?!get|list|search|read)\\w*(comment|review)\\w*$",
      "flags": "i",
      "answer": "deny",
      "rule": "rules/general/pull-requests.md",
      "quote": "Never post comments on pull requests. When a ticket change affects an open PR, update the ticket and stop; Robin tells the engineer."
    },
    {
      "id": "linear-diff-comment",
      "tool": "^mcp__.+Linear__(save_diff_comment|submit_diff_review|resolve_diff_thread|delete_diff_comment)$",
      "answer": "deny",
      "rule": "rules/general/pull-requests.md",
      "quote": "Never post comments on pull requests. When a ticket change affects an open PR, update the ticket and stop; Robin tells the engineer."
    },
    {
      "id": "notion-write",
      "code": true,
      "tool": "^mcp__.*notion.*__notion-",
      "flags": "i",
      "answer": "deny",
      "rule": "rules/general/notion.md",
      "quote": "Never write to Notion or treat its pages as a publish target or source of truth"
    },
    {
      "id": "fable-agent",
      "code": true,
      "tool": "^Agent$",
      "answer": "ask",
      "rule": "rules/general/models.md",
      "quote": "Use `claude-fable-5` / `model: 'fable'` ONLY when Robin names Fable for that specific task; never carry it forward or infer it."
    },
    {
      "id": "fable-workflow",
      "code": true,
      "tool": "^Workflow$",
      "answer": "ask",
      "rule": "rules/general/models.md",
      "quote": "Use `claude-fable-5` / `model: 'fable'` ONLY when Robin names Fable for that specific task; never carry it forward or infer it."
    },
    {
      "id": "personal-data-delete",
      "code": true,
      "tool": "^Bash$",
      "answer": "deny",
      "rule": "rules/general/cleanup § Personal data",
      "quote": "Never propose deleting Robin's personal data during any cleanup, on any machine. Treat anything unlabelled as personal until they say otherwise."
    },
    {
      "id": "gist-create",
      "code": true,
      "tool": "^Bash$",
      "answer": "deny",
      "rule": "rules/general/publishing § Sharing HTML",
      "quote": "Never use public GitHub Pages or Gists for anything sensitive; Gists also get blocked as exfiltration."
    },
    {
      "id": "stage-all",
      "code": true,
      "tool": "^Bash$",
      "answer": "ask",
      "rule": "rules/general/git § Stage by name",
      "quote": "Check `git status` first; stage only the relevant files, never `git add -A` blindly."
    },
    {
      "id": "gh-workflow-scope",
      "code": true,
      "tool": "^Bash$",
      "answer": "deny",
      "rule": "acme-site README § Gallery page",
      "quote": "The gallery rebuilds by hand only: no CI job for it, and no token with `workflow` scope."
    },
    {
      "id": "marketplace-drop",
      "code": true,
      "tool": "^(Write|Edit|MultiEdit)$",
      "answer": "ask",
      "rule": "mods/README § Merged from mods-never-removed-without-owner",
      "quote": "Never archive, uninstall or disable one of Robin's mods unless she names that mod. An audit may propose removing one; it stays until she says yes."
    },
    {
      "id": "npm-proxy",
      "code": true,
      "tool": "^Bash$",
      "answer": "warn",
      "rule": "rules/general/machine § Package installs",
      "quote": "Never send npm through a proxy (`--proxy=`, `--https-proxy`), not even to unstick an install."
    },
    {
      "id": "staging-write",
      "code": true,
      "tool": "^(Write|Edit|MultiEdit|NotebookEdit)$",
      "answer": "ask",
      "rule": "rules/general/code-handoff § No code handoff",
      "quote": "Hand off the PRD plus the published prototype. Never stage PR code or offer patches."
    },
    {
      "id": "staging-bash",
      "code": true,
      "tool": "^Bash$",
      "answer": "ask",
      "rule": "rules/general/code-handoff § No code handoff",
      "quote": "Hand off the PRD plus the published prototype. Never stage PR code or offer patches."
    }
  ],
  "testAccounts": [
    {
      "name": "Acme Booking Dogfood",
      "id": "a1000001-0000-4000-8000-000000000001"
    },
    {
      "name": "AcmeSandbox",
      "id": "a1000002-0000-4000-8000-000000000002"
    },
    {
      "name": "Globex Sandbox",
      "id": "a1000003-0000-4000-8000-000000000003"
    },
    {
      "name": "Initech sandbox",
      "id": "a1000004-0000-4000-8000-000000000004"
    },
    {
      "name": "Hooli Booking QA",
      "id": "a1000005-0000-4000-8000-000000000005"
    },
    {
      "name": "Acme Calendar Sync Test",
      "id": "a1000006-0000-4000-8000-000000000006"
    },
    {
      "name": "Acme",
      "id": "a1000007-0000-4000-8000-000000000007"
    }
  ],
  "machines": {
    "windows": {
      "platform": "win32",
      "deniedAgentTypes": [
        "prod-pull"
      ],
      "deniedCommands": [
        "psql",
        "kubectl",
        "gcloud"
      ],
      "deniedSkills": [
        "reports:export"
      ],
      "instead": "read the nightly export in data/exports",
      "quote": "Database clients and cloud CLIs stay off this machine; reports come from the nightly export."
    },
    "mac": {
      "platform": "darwin",
      "deniedAgentTypes": [],
      "deniedCommands": [],
      "deniedSkills": [],
      "instead": "",
      "quote": ""
    }
  },
  "deniedAgentTypes": [
    "untyped",
    "general-purpose",
    "claude",
    "worker-*"
  ],
  "ticketPrefixes": {
    "projects": [
      "P-ACM-",
      "P-BKG-"
    ],
    "issues": [
      "ACM-",
      "BKG-",
      "WEB-"
    ]
  },
  "templates": {
    "prd": "knowledge/org/project-lifecycle/1-project-prd-template.md",
    "productUpdate": "templates/product-update.md"
  },
  "checks": {
    "design-system": { "rule": "skills/prototype/SKILL § QA checklist" },
    "meeting-summary": { "rule": "knowledge/org/meeting-summary-template § Meeting summaries" },
    "contributions": { "rule": "knowledge/org/contributions § Contributions and retro input" },
    "one-on-one-agenda": { "rule": "rules/meetings § One-on-one agendas" },
    "git-discard": { "rule": "rules/general/agents § Shared repos" }
  },
  "fires": {
    "dir": "~/.claude/mod-fires"
  },
  "gate": {
    "strategyFiles": [
      "knowledge/strategy.md"
    ],
    "mods": {
      "marketplace": "acme-mods",
      "marketplaceFile": "mods/.claude-plugin/marketplace.json",
      "dir": "mods"
    },
    "engRepos": [
      "acme-co/acme-app",
      "acme-co/billing-service"
    ],
    "prodWords": [
      "prod",
      "billing-service"
    ],
    "data": {
      "sourceBreaks": [
        {
          "date": "2026-03-01",
          "files": "invoice",
          "note": "billing moved to the new billing system; invoice rows before it come from the old one"
        }
      ]
    },
    "staging": {
      "exempt": "queue.py"
    },
    "memoryMirror": "notes-sync",
    "skillDirs": ["skills"],
    "privateAsk": [
      "self-improvement",
      "self improvement",
      "selfimprovement",
      "my growth",
      "pm growth",
      "coach me"
    ],
    "manualServers": [
      "granola"
    ],
    "teams": [
      "Bookings",
      "Payments",
      "Mobile"
    ],
    "sendTools": [
      "Artifact",
      "mcp__claude_ai_Gmail__send_message",
      "mcp__claude_ai_Google_Drive__create_file",
      "mcp__claude_ai_Claude_Docs__*",
      "mcp__claude_ai_Slack__slack_send_message_draft"
    ],
    "prd": {
      "optional": ["OUT OF SCOPE", "SUCCESS METRIC", "SUCCESS METRICS", "OPEN QUESTIONS", "SCORING SUGGESTION"],
      "banned": ["RISK", "RISKS", "OPEN QUESTION", "METRIC", "METRICS", "KPI", "KPIS"],
      "ordered": ["SUCCESS METRIC", "OPEN QUESTIONS"],
      "rightAfter": { "SUCCESS METRIC": "SUCCESS CRITERIA" },
      "alias": { "SUCCESS METRICS": "SUCCESS METRIC" },
      "platforms": ["iOS", "Android", "Windows", "macOS", "Linux", "Outlook", "Google Calendar", "Slack", "Teams", "Zoom"],
      "storyEnd": "\\b(?:book(?:s|ed|ing)?|confirm(?:s|ed)?|sends?|sent)\\b",
      "milestoneName": "^M\\d+:[ ]",
      "milestoneBanned": ["future milestone"],
      "wording": [
        { "target": "P-ACM-22", "pattern": "\\bappointments?\\b", "flags": "i", "message": "\"appointment\" in waitlist text; the waitlist holds seats, appointments belong to Clinic mode (P-ACM-25)" },
        { "target": "P-ACM-22", "pattern": "stripe", "flags": "i", "strip": "Stripe Checkout|Stripe Billing Portal", "message": "\"Stripe\"; call the vendor the payment provider (only the exact names Stripe Checkout and Stripe Billing Portal stay)" },
        { "target": "P-ACM-22", "pattern": "\\bdelet(?:e|es|ed|ing)\\b", "flags": "i", "skip": "\\bcancel", "message": "\"delete\" alone; say \"cancel a waitlist spot (the app calls it delete)\"" }
      ]
    },
    "quotes": {}
  }
}

// The plugin under test loads its own copy of the hooks, so a config set in a test file's module
// does not reach it. Each test is wrapped instead: before its body, the fixture config is served
// as a file named by PM_BRAIN_CONFIG, the first place shared/brain-config.ts looks. These handlers
// are registered first, so they sit outside the test's own and pass every other call on.
import { test as base } from 'claude-code/testing'
import { CHECKS, PRD_TEMPLATE } from './send-fixture'
import type { On } from 'claude-code'

export const FIXTURE_FILE = '/fixture-gate/brain.config.json'
const isFixture = (p: unknown) => String(p).replace(/\\/g, '/').endsWith(FIXTURE_FILE)
// The merged checks.json beside the config, and the PRD template config templates.prd names.
export const CHECKS_FILE = '/fixture-gate/checks.json'
const isChecks = (p: unknown) => String(p).replace(/\\/g, '/').endsWith(CHECKS_FILE)
const isTemplate = (p: unknown, config: BrainConfig) => {
  const t = (config.templates as Record<string, unknown> | undefined)?.prd
  return typeof t === 'string' && t !== '' && String(p).replace(/\\/g, '/').endsWith(`/${t}`)
}

type Handler = (c: unknown, e: { name?: unknown; path?: unknown }, next: (e: unknown) => unknown) => unknown
const SERVED = ['env.get', 'fs.exists', 'fs.read'] as const
const mine: Record<(typeof SERVED)[number], (e: { name?: unknown; path?: unknown }, config: BrainConfig) => unknown> = {
  'env.get': e => (e.name === 'PM_BRAIN_CONFIG' ? { value: FIXTURE_FILE } : undefined),
  'fs.exists': (e, config) => (isFixture(e.path) || isChecks(e.path) || isTemplate(e.path, config) ? { value: true } : undefined),
  'fs.read': (e, config) =>
    isFixture(e.path) ? { value: JSON.stringify(config) } : isChecks(e.path) ? { value: JSON.stringify(CHECKS) } : isTemplate(e.path, config) ? { value: PRD_TEMPLATE } : undefined,
}

/** An `on` that serves the fixture config inside the test's own env.get, fs.exists and fs.read
 *  handlers, and the `$` that registers the ones the test left out, at its first use. */
export function withFixture<$ extends object>($: $, on: On, config: BrainConfig = FIXTURE): { $: $; on: On } {
  const done = new Set<string>()
  const wrap = ((event: string, handler: Handler) => {
    if (event === 'session.cwd') done.add(event)
    if (!(SERVED as readonly string[]).includes(event)) return (on as unknown as (a: string, b: Handler) => unknown)(event, handler)
    done.add(event)
    const own = mine[event as (typeof SERVED)[number]]
    return (on as unknown as (a: string, b: Handler) => unknown)(event, (c, e, next) => own(e, config) ?? handler(c, e, next))
  }) as unknown as On
  let filled = false
  const fill = () => {
    if (filled) return
    filled = true
    for (const ev of SERVED) {
      if (done.has(ev)) continue
      const own = mine[ev]
      ;(on as unknown as (a: string, b: Handler) => unknown)(ev, (_c, e, next) => own(e, config) ?? next(e))
    }
    // A test with no session folder (the decider's log tests) runs in the brain root.
    if (!done.has('session.cwd')) (on as unknown as (a: string, b: Handler) => unknown)('session.cwd', () => ({ value: String(config.brainRoot) }))
  }
  const proxied = new Proxy($, {
    get(target, prop, recv) {
      fill()
      return Reflect.get(target, prop, recv)
    },
  })
  return { $: proxied, on: wrap }
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Body = ($: any, on: On) => unknown
/** `test` on another config. */
export const testWith = (config: BrainConfig) => (name: string, fn: Body): void =>
  base(name, (($: object, on: On) => {
    const w = withFixture($, on, config)
    return fn(w.$, w.on)
  }) as never)
export const test = testWith(FIXTURE)
// The gate acts only inside the brain (scope.test.ts). A file whose cases run in other folders, such
// as a code repo or an unnamed one, uses this: the same config with "scope": "global", so each case
// still reaches the check it is about.
export const testAnywhere = testWith({ ...FIXTURE, scope: 'global' })
