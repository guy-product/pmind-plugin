import { isConfigSendTool, isReadTool, section, strings, toolSuffix, toolWords } from '../shared/brain-config'
import { config, gateKeys } from '../data'
import { escapeRx as esc } from '../shared/checks'

// Which tool a call is, for the send door: the ticket tool (config ticketTool.connectorPrefix),
// the chat (chat.connectorPrefix, chat.sendTools), the other send tools (gate.sendTools) and the
// write gates (writeGates.ask, writeGates.deny). Every name comes from config; a missing key
// matches nothing.


/** A connector prefix from config, '' when unset or a placeholder. */
export const prefixOf = (key: 'ticketTool' | 'chat'): string => {
  const p = section(config(), key).connectorPrefix
  return typeof p === 'string' && p.trim() && !p.includes('<') ? p.trim() : ''
}

/** The connector's server word: `mcp__claude_ai_Linear__` and `mcp__linear-server__` give "linear".
 *  Any connector whose server name ends with it is the same tool (a plugin connector such as
 *  mcp__plugin_x_linear__, the tool's own server mcp__linear-server__). */
export const serverWord = (prefix: string): string => serverName(prefix).toLowerCase()
function serverName(prefix: string): string {
  const m = /^mcp__(.+?)__$/.exec(prefix)
  if (!m) return ''
  return m[1]!.replace(/[-_](?:server|mcp)$/i, '').split('_').filter(Boolean).pop() ?? ''
}

/** The words people use for a connector in a prompt: its server word, and for the Atlassian server
 *  the product it is the configured tool for. */
export function spokenNames(prefix: string, product: 'jira' | 'confluence'): string[] {
  const w = serverWord(prefix)
  return w === 'atlassian' ? [w, product] : w ? [w] : []
}
export const namesConnector = (prompt: string, names: readonly string[]): boolean =>
  names.length > 0 && new RegExp(`\\b(?:${names.map(esc).join('|')})\\b`, 'i').test(prompt)

// The owner's go words, in one place for the write, ticket and Sheets yes.
const GO_WORDS = /\b(?:yes|yep|push|pushed|approved?|go ahead|do it|ship it)\b/gi
const NEGATED = /\b(?:don['’]?t|do not|never|not|no|without|stop|hold off(?: on)?)\s+(?:[\w'’-]+\s+){0,2}$/i
/** True when the last match of `rx` (global) in the prompt is not under a negation ("don't push it yet"). */
export function saysPlainly(prompt: string, rx: RegExp): boolean {
  const last = [...prompt.matchAll(rx)].pop()
  return last !== undefined && !NEGATED.test(prompt.slice(0, last.index))
}
/** True when the prompt holds a go word, and the last one is not negated. */
export const saysGo = (prompt: string): boolean => saysPlainly(prompt, GO_WORDS)

/** The ticket tool's name as people write it (from the connector), else "the ticket tool". */
export function ticketName(): string {
  const n = serverName(prefixOf('ticketTool'))
  const w = n.toLowerCase() === 'atlassian' ? 'Jira' : n
  return w ? w[0]!.toUpperCase() + w.slice(1) : 'the ticket tool'
}

const NEVER = /(?!)/
let cache: { from: unknown; rx: Record<string, RegExp> } | undefined

// The Atlassian Rovo MCP server's Jira writes that create an issue, edit its fields or move its
// status (support.atlassian.com/atlassian-rovo-mcp-server/docs/supported-tools/). Linear's
// save_issue and save_project do all three in one tool.
const JIRA_WRITE = '(?:createJiraIssue|editJiraIssue|transitionJiraIssue)'

/** Patterns over the ticket tool, any connector and any case. */
export function ticketRx(): Record<'save' | 'read' | 'any' | 'guarded' | 'create' | 'project' | 'milestone' | 'issue' | 'transition' | 'statusUpdate' | 'doc' | 'delete', RegExp> {
  const p = prefixOf('ticketTool')
  if (cache && cache.from === p) return cache.rx as never
  const w = serverWord(p)
  const at = (tail: string) => (w ? new RegExp(`^mcp__.*${esc(w)}(?:[-_](?:server|mcp))?__${tail}$`, 'i') : NEVER)
  const rx = {
    save: at(`(?:save_\\w+|${JIRA_WRITE})`),
    read: at('(?:get|list)_\\w+'),
    any: at('\\w+'),
    guarded: at(`(?:save_(?:issue|project|milestone|initiative|release|status_update)|${JIRA_WRITE})`),
    create: at('(?:save_(?:issue|project)|createJiraIssue)'),
    project: at('save_project'),
    milestone: at('save_milestone'),
    issue: at('(?:save_issue|createJiraIssue|editJiraIssue)'),
    transition: at('transitionJiraIssue'),
    statusUpdate: at('save_status_update'),
    doc: at('(?:save|create|update)_document'),
    delete: at('delete_\\w+'),
  }
  cache = { from: p, rx }
  return rx
}

/** A chat text send: chat.sendTools, plus any `<word>_send_message_draft` or schedule of the chat. */
export function isChatSend(tool: string): boolean {
  if (isConfigSendTool(tool, config())) return true
  const w = serverWord(prefixOf('chat'))
  return w !== '' && new RegExp(`^mcp__.*${esc(w)}__${esc(w)}_(send_message|send_message_draft|schedule_message)$`, 'i').test(tool)
}

/** A tool in gate.sendTools (an exact name or a `prefix*`), Artifact included when listed. */
export function isListedSend(tool: string): boolean {
  return strings(gateKeys().sendTools).some(t => t === tool || (t.endsWith('*') && t.length > 1 && tool.startsWith(t.slice(0, -1))))
}

// A docs tool write that puts text on a page: Notion notion-create-pages and notion-update-page,
// Confluence createConfluencePage, Google Drive create_file and update_file. A delete, a read or a
// search is not one.
const DOCS_WRITE_WORDS = new Set(['create', 'update', 'append', 'insert', 'replace', 'edit', 'write', 'save', 'publish', 'duplicate', 'copy'])
const DOCS_NOT = new Set(['delete', 'trash', 'archive', 'get', 'list', 'read', 'fetch', 'search', 'query', 'download'])

/** A page create or update under a gate.docsPrefixes prefix (the Docs and specs tool), case-blind. */
export function isDocsWrite(tool: string): boolean {
  const prefix = strings(gateKeys().docsPrefixes).find(p => p && !p.includes('<') && tool.toLowerCase().startsWith(p.toLowerCase()))
  if (!prefix || isReadTool(tool, prefix)) return false
  const words = toolWords(toolSuffix(tool, prefix))
  return !words.some(w => DOCS_NOT.has(w)) && words.some(w => DOCS_WRITE_WORDS.has(w))
}

/** A call on the ticket tool. With Jira and Confluence on one Atlassian connector, a page write is
 *  the docs tool's, not a ticket's. */
export const isTicketTool = (tool: string): boolean => ticketRx().any.test(tool) && !isPageWrite(tool)
const isPageWrite = (tool: string): boolean => isDocsWrite(tool) && /confluence|page/i.test(toolSuffix(tool))

/** The writeGates prefixes, lower case. */
export const gatePrefixes = (kind: 'ask' | 'deny'): string[] =>
  strings(section(config(), 'writeGates')[kind]).filter(p => p && !p.includes('<'))

/** The writeGates prefix a tool sits under, case-blind, or undefined. */
export const gateOf = (tool: string, kind: 'ask' | 'deny'): string | undefined =>
  gatePrefixes(kind).find(p => tool.toLowerCase().startsWith(p.toLowerCase()))
