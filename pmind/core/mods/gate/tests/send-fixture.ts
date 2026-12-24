// The send rows of the brain's checks.json (tier send), for the send door tests: the merged file
// export.py writes, served beside the fixture config. The meta-scan names row is left out (owner names).
export const CHECKS = {
  "version": 1,
  "checks": [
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
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "em-dash",
      "group": "emdash",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "(?:[^\\s|>#*+_~\"'(\\[\u201c\u2018\u2014-][^\\s|]{0,8}[ ]{0,9}|[ ]{2})(?:\u2014|&mdash;|&#8212;)(?:[ ]{0,9}[^\\s|]|[ ]{2,9}$)"
      ],
      "flags": "i",
      "scope": "nocode",
      "message": "an em dash: rewrite the sentence without it",
      "rule": "company/CLAUDE.md § Writing",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "slack-format",
      "group": "broadcast",
      "tiers": {
        "send": "ask"
      },
      "match": "pattern",
      "flags": "i",
      "patterns": [
        "<!(here|channel|everyone)(?:\\|[^>]*)?>"
      ],
      "scope": "text",
      "message": "\"{match}\" notifies everyone in the channel",
      "rule": "company/rules/slack/posts.md § Format by content",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "slack-format",
      "group": "here-link",
      "tiers": {
        "send": "ask"
      },
      "match": "pattern",
      "flags": "i",
      "patterns": [
        "<(?!!)[^<>|\\s]+\\|\\s*here\\s*>|\\[\\s*here\\s*\\]\\([^)]*\\)"
      ],
      "scope": "text",
      "message": "a link with \"here\" as its text ({match}): name the link",
      "rule": "company/rules/slack/posts.md § Format by content",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "slack-format",
      "group": "pipe-table",
      "tiers": {
        "send": "ask"
      },
      "match": "pattern",
      "patterns": [
        "^\\s*\\|?\\s*:?-{3,}:?\\s*(\\|\\s*:?-{3,}:?\\s*)+\\|?\\s*$"
      ],
      "scope": "nocode",
      "message": "a markdown pipe table: Slack shows raw pipes; use aligned columns in a code block",
      "rule": "company/rules/slack/posts.md § Format by content",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "ticket-bullet",
      "tiers": {
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "^[ \\t]*- (?!\\[[ xX]\\])"
      ],
      "scope": "nocode",
      "message": "a \"- \" bullet in ticket text: ticket bullets use \"* \"",
      "rule": "company/rules/tickets/tickets.md § Bullet marker is `*`",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "prd-headers",
      "tiers": {
        "ship": "warn",
        "send": "warn"
      },
      "match": "code",
      "in": "scripts/ship.py, mods/gate",
      "message": "PRD sections missing against the template (config templates.prd)",
      "rule": "company/rules/tickets/tickets.md § PRD template",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "test-accounts",
      "group": "ids",
      "tiers": {
        "send": "block"
      },
      "match": "words",
      "configWords": "testAccounts.id",
      "scope": "text",
      "message": "a test account id ({match}) in a data hand-off",
      "rule": "company/data.md § Test accounts to exclude: exclude them from every query",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "test-accounts",
      "group": "names",
      "tiers": {
        "send": "block"
      },
      "match": "words",
      "configWords": "testAccounts.name",
      "scope": "text",
      "message": "a test account ({match}) in a data hand-off",
      "rule": "company/data.md § Test accounts to exclude: exclude them from every query",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "test-accounts",
      "group": "pii",
      "tiers": {
        "send": "block"
      },
      "match": "code",
      "in": "mods/gate",
      "message": "PII in a data hand-off",
      "rule": "company/data.md § Test accounts to exclude: exclude them from every query",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "banlist",
      "group": "aivocab",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "\\bleverag(es|ed|ing)(?![\\w/`\\]-]|\\.\\w)|\\b(to|can|could|will|would|should|must|may|might|we|you|they|I|and|or|helps?|lets?) leverage(?![\\w/`\\]-]|\\.\\w)|(?<![\\w/.`\\[#-])leverage (the|our|your|their|its|this|these|that|those|existing|it|them|every|each|all)\\b|(?<![\\w/.`\\[#-])multi-?faceted(?![\\w/`\\]-]|\\.\\w)|(?<![\\w/.`\\[#-])foster(s|ed|ing)?(?![\\w/`\\]-]|\\.\\w)|(?<![\\w/.`\\[#-])vital(?![\\w/`\\]-]|\\.\\w)|(?<![\\w/.`\\[#-])beacon of\\b"
      ],
      "flags": "i",
      "scope": "prose",
      "message": "\"{match}\": the plain verb (use, build on, grow), or cut it",
      "rule": "person/rules/writing/banlist.md § Banlist",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "banlist",
      "group": "hype",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "(?<![\\w/.`\\[#-])transformative(?![\\w/`\\]-]|\\.\\w)|(?<![\\w/.`\\[#-])revolutioni[sz]"
      ],
      "flags": "i",
      "scope": "prose",
      "message": "\"{match}\": the plain fact, no sales word",
      "rule": "person/rules/writing/banlist.md § Banlist",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "banlist",
      "group": "reply-banlist",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "(?<![\\w/.`\\[#-])leverage(?![\\w/`\\]-]|\\.\\w)|(?<![\\w/.`\\[#-])game[- ]chang(er|ers|ing)(?![\\w/`\\]-]|\\.\\w)|(?<![\\w/.`\\[#-])in order to\\b|(?<![\\w/.`\\[#-])here['’]s\\b|(?<![\\w/.`\\[#-])let me know\\b|(?<![\\w/.`\\[#-])I hope this helps\\b|(?<![\\w/.`\\[#-])the bottom line\\b"
      ],
      "flags": "i",
      "scope": "plain",
      "message": "\"{match}\": the plain word, or cut it",
      "rule": "person/rules/writing/banlist.md § Banlist",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "change",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "what changed|what.s changed|what.s new|whats new|change ?log|changes (from|since|in this)|diff from|delta from"
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\" (change)",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "dated",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "(as of|revised|amended|narrowed|rescoped|superseded|reverted|corrected|redacted|last updated|archived|frozen|settled|parked|adopted|promoted|(stopped|ceased) being)[^.]{0,40}[0-9]{4}-[0-9]{2}-[0-9]{2}|(^|[.!?:;\\\"([] *)(updated|added|removed|dropped|changed|retired|stopped|since|edited|replaced|restored|reinstated)[^.]{0,40}[0-9]{4}-[0-9]{2}-[0-9]{2}|\\b(last|latest|current|previous|this (doc|document|page|deck|report|memo|version|draft|file|section|scorecard)|document|doc|page|deck|report|memo|version|draft|scorecard|dashboard|slide)\\b[^.]{0,15}(updated|revised|amended|changed|archived|adopted|reverted|narrowed|rescoped|corrected|superseded|generated|as of)[^.]{0,40}[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{4}-[0-9]{2}-[0-9]{2}[^.]{0,25}(as of|updated|revised|archived|frozen|settled|adopted|reverted|narrowed|rescoped|corrected|superseded|retired|parked)|[0-9]{2}-[0-9]{2} (version|draft|scorecard|deck|doc)|the same (morning|day|afternoon)"
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\" (dated)",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "editverb",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "(^|[.!?][\\\"')]? +)(narrowed|widened|tightened|loosened|rescoped|reworked|rewritten|rewrote|revised|reverted|superseded|deprecated|renamed|dropped|removed|added|moved|split|merged|adopted|amended|corrected|clarified|simplified|expanded|trimmed|shortened|cut|changed|updated|edited|replaced|restored|reinstated) "
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\" (editverb)",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "beforeafter",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "\\b(used to (be|say|read)|earlier (draft|version|version of)|prior (draft|version)|instead of the (old|previous)|now (stated|states|state|says|say|names|name|reads|read|points|point|includes|include|covers|cover)|is now |are now )"
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\" (beforeafter)",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "beforeafter-word",
      "tiers": {
        "ship": "block",
        "send": "warn"
      },
      "match": "pattern",
      "patterns": [
        "\\b(previously|no longer)\\b"
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\" (beforeafter-word)",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "formerly",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "(^|[^,( ] +)formerly\\b|formerly (titled|labell?ed|stated|said|read|listed|included|covered|shown|part of)\\b"
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\" (formerly)",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "version",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "revision|\\bversion [0-9v]|\\b(draft|version|revision|rev|edition|doc|document|deck|report|memo|scorecard|page|slide|file) ?v[0-9]+(\\.[0-9]+)?\\b|\\bv[0-9]+(\\.[0-9]+)?\\b[^.]{0,20}\\b(draft|final|deck|doc|document|memo|report|scorecard|edition|version)\\b|last updated|updated on|date generated|generated (with|by|on)|build [0-9]|\\brev\\."
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\" (version)",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "process",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "work in progress|\\bWIP\\b|\\b(intended|target|primary|secondary|internal|external|this) audience\\b|\\baudience (is|are|for this|of this)\\b|\\baudience ?:|intended for|prepared for|purpose of this|goal of this|scope of this (doc|document|deck)|this (document|deck|report|memo) (is|covers|explains|sets out|aims)|methodology note|note on method|for internal (use|review) only"
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\" (process)",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "process-word",
      "tiers": {
        "ship": "block",
        "send": "warn"
      },
      "match": "pattern",
      "patterns": [
        "\\bdraft\\b"
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\" (process-word)",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "residue",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "(?-i:\\bTODO\\b)|\\bTBD\\b|\\bFIXME\\b|placeholder|lorem ipsum|note to (reviewer|self|editor)|\\[\\[|\\{\\{|XXX+|<!--"
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\" (residue)",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "ai",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "here.s (the|a|what|how|why)|I.ve (updated|added|created|written|drafted|tightened)|I have (updated|added|created)|let me know|hope this helps|feel free to|as requested|per your request|\\bAI-(generated|written|assisted)\\b|as an AI|language model|(generated|written|created|drafted|authored|produced|compiled|prepared|assembled|composed|summari[sz]ed|rewritten|edited|built|made|powered|assisted) (with|by|using|via) [^.]{0,20}\\b(claude|anthropic|chatgpt|copilot|gemini|gpt-[0-9])\\b|\\b(claude|anthropic|chatgpt|copilot|gemini|gpt-[0-9])\\b[^.]{0,25} (generated|wrote|drafted|created|authored|produced|compiled|helped|assisted|summari[sz]ed|rewrote|made|says|suggests)\\b|(asked|prompted|told) (claude|anthropic|chatgpt|copilot|gemini|gpt-[0-9])\\b|[-–—] ?(claude|anthropic|chatgpt|copilot|gemini|gpt-[0-9]) *$"
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\" (ai)",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "curly",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "[‘’“”]|&(lsquo|rsquo|ldquo|rdquo|sbquo|bdquo|#8216|#8217|#8220|#8221|#x201[89abcd]);"
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\" (curly)",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "emoji",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "[🀀-🫿️✨⭐❤♥‼⁉☺☹✌☝]|&#12[6-9][0-9]{3};|&#x1[fF][0-9a-fA-F]{3};"
      ],
      "flags": "iu",
      "scope": "text",
      "message": "\"{match}\" (emoji)",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "cutoff",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "as of my (last |latest )?(update|training|knowledge)|my training data|knowledge cut ?off|training cut ?off|my last update|(I do not|I don.t|we do not|we don.t) have access to real.?time|up to my (last|knowledge)|beyond my training"
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\" (cutoff)",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "meta-scan",
      "group": "aileak",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "utm_source=chatgpt\\.com|contentReference\\[oaicite|INSERT_SOURCE_URL|\\b[0-9]{4}-([0-9]{2}|xx)-xx\\b"
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\": remove the leaked string",
      "rule": "person/rules/writing/publishing.md § The prohibition",
      "source": "checks.json send rows (fixture copy)"
    },
    {
      "id": "placeholder",
      "group": "need-specific",
      "tiers": {
        "ship": "block",
        "send": "block"
      },
      "match": "pattern",
      "patterns": [
        "\\[NEEDS? SPECIFIC"
      ],
      "flags": "i",
      "scope": "text",
      "message": "\"{match}\": fill the gap from a source or ask for it; text with a placeholder never goes out",
      "rule": "person/rules/writing/voice.md § How to cut",
      "source": "checks.json send rows (fixture copy)"
    }
  ]
}

export const PRD_TEMPLATE = `# Project PRD template

## DESIRED OUTCOME
x

## USER STORY
x

## WHY
x

## WHAT
x

## HOW
x

## SUCCESS CRITERIA
* <item>
`
