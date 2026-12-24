import { expect, test as base } from 'claude-code/testing'
import type { On } from 'claude-code'
import { test, FIXTURE, withFixture } from '../fixture'
import { useConfig } from '../../hooks/data'
import { isReadTool } from '../../hooks/shared/brain-config'
import { createVerdict, fieldChanges, fieldVerdict, newTitle } from '../../hooks/send/ticket-checks'
import { kindOf, needsYes } from '../../hooks/send/door'
import { isTicketYes } from '../../hooks/send/ticket'
import { ticketName } from '../../hooks/send/tools'

// The ticket guard with Jira as the ticket tool: the Atlassian Rovo MCP server's tool names
// (support.atlassian.com/atlassian-rovo-mcp-server/docs/supported-tools/), under the prefix
// scripts/make_config.py maps jira to. Linear's own cases live in the other ticket tests.

const AT = 'mcp__atlassian__'
const JIRA = {
  ...FIXTURE,
  writeGates: { ...FIXTURE.writeGates, ask: [AT, 'mcp__claude_ai_Google_Sheets__'] },
  ticketTool: { ...FIXTURE.ticketTool, connectorPrefix: AT },
}
const CREATE = `${AT}createJiraIssue`
const EDIT = `${AT}editJiraIssue`
const TRANSITION = `${AT}transitionJiraIssue`
const READS = [
  'getJiraIssue', 'searchJiraIssuesUsingJql', 'listJiraIssueTransitions', 'lookupJiraAccountId',
  'getJiraIssueTypeMetaWithFields', 'listJiraProjects', 'getJiraCurrentUser', 'downloadJiraIssueAttachment',
].map(t => `${AT}${t}`)

const withJira = async (fn: () => unknown): Promise<void> => {
  useConfig(JIRA as never)
  try {
    await fn()
  } finally {
    useConfig(FIXTURE)
  }
}

test('Jira: editJiraIssue setting priority, due date and assignee under fields asks', () =>
  withJira(() => {
    const call = { tool: EDIT, cloudId: 'c1', issueIdOrKey: 'ENG-7', fields: { priority: { name: 'High' }, duedate: '2026-12-20', assignee: { accountId: 'a1' } } }
    expect(fieldChanges(EDIT, call)).toEqual(['priority', 'assignee', 'duedate'])
    const v = fieldVerdict(EDIT, call)
    expect(v && 'ask' in v ? v.ask : '').toContain('ticket-fields')
  }))

test('Jira: editJiraIssue changing only the summary or description is not a field ask', () =>
  withJira(() => {
    expect(fieldChanges(EDIT, { tool: EDIT, cloudId: 'c1', issueIdOrKey: 'ENG-7', fields: { summary: 'Export to CSV', description: 'Lines' } })).toBeUndefined()
    expect(newTitle(EDIT, { tool: EDIT, issueIdOrKey: 'ENG-7', fields: { summary: 'Export to CSV' } })).toBe('Export to CSV')
  }))

test('Jira: transitionJiraIssue always asks: it moves the status', () =>
  withJira(() => {
    expect(fieldChanges(TRANSITION, { tool: TRANSITION, cloudId: 'c1', issueIdOrKey: 'ENG-7', transition: { id: '31' } })).toEqual(['a transition moves the status'])
  }))

test('Jira: createJiraIssue with additional_fields priority and assignee_account_id asks', () =>
  withJira(() => {
    const call = { tool: CREATE, cloudId: 'c1', projectKey: 'ENG', issueTypeName: 'Task', summary: 'Export', assignee_account_id: 'a1', additional_fields: { priority: { name: 'Low' } } }
    expect(fieldChanges(CREATE, call)).toEqual(['priority', 'assignee_account_id'])
  }))

test('Jira: createJiraIssue with no ticket word from the owner hits the create gate, by its summary', () =>
  withJira(() => {
    const call = { tool: CREATE, cloudId: 'c1', projectKey: 'ENG', issueTypeName: 'Task', summary: 'Reply to the vendor' }
    const v = createVerdict(CREATE, call, ['what is left on the export work?'])
    expect(v && 'ask' in v ? v.ask : '').toContain('ticket-create')
    expect(v && 'ask' in v ? v.ask : '').toContain('("Reply to the vendor")')
    expect(v && 'warns' in v ? v.warns?.join('') : '').toContain('ticket-title')
    expect(createVerdict(CREATE, call, ['file a ticket for the export'])).toEqual({ warns: expect.anything() })
    // An edit is never a create.
    expect(createVerdict(EDIT, { tool: EDIT, issueIdOrKey: 'ENG-7', fields: { summary: 'x' } }, [])).toBeUndefined()
  }))

// The hooks load the config the fixture serves, so this test serves the Jira one.
base('Jira: the end to end guard asks on a createJiraIssue with no ticket word', (async (raw: object, rawOn: On) => {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const { $, on } = withFixture(raw, rawOn, JIRA as never) as { $: any; on: On }
  {
    const files = new Map<string, string>()
    const norm = (p: string) => p.replace(/\\/g, '/').replace(/^(?:.*\/)?[A-Za-z]:(?=\/|$)/, '')
    on('env.get', (_, e) => ({ value: e.name === 'HOME' ? '/Users/user' : undefined }))
    on('fs.exists', (_, e) => ({ value: files.has(norm(e.path)) }))
    on('fs.read', (_, e) => (files.has(norm(e.path)) ? { value: files.get(norm(e.path))! } : { deny: 'ENOENT' }))
    on('fs.write', (_, e) => (files.set(norm(e.path), e.text), { value: undefined }))
    on('fs.list', () => ({ value: [] }))
    on('session.id', () => ({ value: 's1' }))
    on('session.cwd', () => ({ value: '/Users/user/Projects/team-brain' }))
    on('process.run', () => ({ value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
    on('classic.UserPromptSubmit', () => ({}))
    on('classic.PostToolUse', () => ({}))
    const asked: string[] = []
    on('tool.check', async (_, e, next) => {
      const v = (await next(e)) as { decision?: string; reason?: string }
      if (v?.decision === 'ask') asked.push(v.reason ?? '')
      return v as never
    })
    on('classic.PermissionRequest', () => ({ decision: { behavior: 'deny' } }))
    on('tool.call', () => ({ result: { ok: true } }))
    await $.classic.UserPromptSubmit({ prompt: 'what is left on the export work?' } as never)
    const r = await $.tool.call({ tool: CREATE, cloudId: 'c1', projectKey: 'ENG', issueTypeName: 'Task', summary: 'Export to CSV' })
    expect(r.isError).toBe(true)
    expect(asked.join('\n')).toContain('ticket-guard [ticket-create]')
    expect(asked.join('\n')).toContain('new Jira issue ("Export to CSV")')
  }
}) as never)

test('Jira: reads are reads, never a ticket send or a write-gate ask', () =>
  withJira(() => {
    for (const t of READS) {
      expect({ t, read: isReadTool(t, AT) }).toEqual({ t, read: true })
      expect({ t, kind: kindOf(t, { tool: t }) }).toEqual({ t, kind: undefined })
      expect({ t, yes: needsYes(t) }).toEqual({ t, yes: undefined })
      expect({ t, f: fieldChanges(t, { tool: t, issueIdOrKey: 'ENG-7', fields: { priority: 'High' } }) }).toEqual({ t, f: undefined })
    }
    expect(kindOf(EDIT, { tool: EDIT })).toBe('ticket')
  }))

test('Linear is unchanged: save_issue keys at the top level, nested fields ignored', () => {
  const L = 'mcp__claude_ai_Linear__save_issue'
  expect(fieldChanges(L, { tool: L, id: 'ENG-1', priority: 2, dueDate: '2026-12-01' })).toEqual(['priority', 'dueDate'])
  expect(fieldChanges(L, { tool: L, team: 'Eng', title: 'x', priority: 0 })).toBeUndefined()
  expect(fieldChanges(`${AT}editJiraIssue`, { tool: EDIT, issueIdOrKey: 'ENG-7', fields: { priority: 'High' } })).toBeUndefined()
})

test('Jira: the prompt yes and the messages name Jira', () =>
  withJira(() => {
    expect(ticketName()).toBe('Jira')
    for (const p of ['yes, create the Jira ticket', 'push it to Jira', 'yes, push it to Atlassian']) expect([p, isTicketYes(p)]).toEqual([p, true])
    expect(isTicketYes('what is in Jira?')).toBe(false)
  }))

test('Jira and Confluence on one connector: a page write is a publish with its own write yes', async () => {
  useConfig({ ...JIRA, gate: { ...(FIXTURE.gate as object), docsPrefixes: [AT] } } as never)
  try {
    for (const t of ['createConfluencePage', 'updateConfluencePage']) expect([t, kindOf(AT + t, {}), needsYes(AT + t)]).toEqual([t, 'publish', AT])
    expect([kindOf(CREATE, {}), needsYes(CREATE)]).toEqual(['ticket', undefined])
    expect([kindOf(EDIT, {}), needsYes(EDIT)]).toEqual(['ticket', undefined])
    expect(kindOf(`${AT}getConfluencePage`, {})).toBeUndefined()
  } finally {
    useConfig(FIXTURE)
  }
})
