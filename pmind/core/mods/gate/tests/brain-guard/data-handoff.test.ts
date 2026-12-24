import { expect } from 'claude-code/testing'
import { testWith } from '../fixture'
import type { On } from 'claude-code'
import { check, dataPreToolUse, dataRows, findPii, kindOf, openerProblems, sourceBreaks, spansBreak, unfencedSql, withoutSqlFences } from '../../hooks/brain-guard/data-handoff'
import { FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'

useConfig(FIXTURE)

const BRAIN = '/Users/me/Projects/team-brain'
// The session folder is the brain root: no HOME here, so the root is given in full.
const test = testWith({ ...FIXTURE, brainRoot: BRAIN })
const ROOT = `${BRAIN}/knowledge/product/shared-data-files-2026-11-12/`
const README = `${ROOT}README.md`
const GOOD_README = [
  '# Shared data',
  '',
  '## What this data gives you',
  '',
  'What a newcomer can answer: open tickets per customer by day.',
  '',
  '## What it shows',
  '',
  '- 318 of 4,706 open tickets were reopened at least once (1/09)',
  '- Northwind holds 1,472 of 5,930 open urgent tickets (1/03, 2026-09-17)',
  '',
  '## Folders',
  '',
  '| # | Folder | Datasets |',
  '| --- | --- | --- |',
  '| 1 | Tickets | 17 |',
  '',
  '## Known errors',
  '',
  '- 2026-09-17 rows count one customer twice; drop the second row in file 03',
  '',
  '## SQL',
  '',
  '```sql',
  "SELECT c.name, count(*) FROM tickets t JOIN customers c ON c.id = t.customer_id",
  "WHERE c.name NOT IN ('AcmeSandbox','Acme') AND u.email NOT LIKE '%@acme.example'",
  'GROUP BY 1',
  '```',
  '',
].join('\n')

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type T = any

// The Windows test engine hands fs handlers native paths (C:\Users\me\...); compare drive-less
// with forward slashes so the tests run on the Mac and on Windows.
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')
function engine(on: On, files: Record<string, string> = { [README]: GOOD_README }) {
  // The other brain-guard modules (one plugin) read HOME to find the brain; none
  // here, so their brain-path checks stay out of this module's tests.
  on('env.get', () => ({ value: undefined }))
  on('session.cwd', () => ({ value: BRAIN }))
  on('fs.exists', (_, e) => ({ value: norm(e.path) in files }))
  on('fs.read', (_, e) => (norm(e.path) in files ? { value: files[norm(e.path)]! } : { deny: 'ENOENT' }))
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  return { ran: () => ran }
}
const write = (file_path: string, content: string) => ({ tool: 'Write', file_path, content })
async function denied($: T, call: Record<string, unknown>, match: RegExp) {
  const r = await $.tool.call(call)
  expect(r.isError).toBe(true)
  expect(JSON.stringify(r)).toMatch(match)
}
async function passes($: T, eng: ReturnType<typeof engine>, call: Record<string, unknown>) {
  const before = eng.ran()
  const r = await $.tool.call(call)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(before + 1)
}

const SUB = `${ROOT}1 Tickets/`
const SUB_README = '# Tickets\n\n| File | Pulled |\n| --- | --- |\n| 01 | 2026-10-08 |\n'
const CSV = (rows: string[]) => ['date,customer,open,urgent', ...rows].join('\n') + '\n'

// Since 0.2.0 (hard blocks only for sends, writes and private files) only PII
// and test account rows deny; format hits warn. The warn rides on PreToolUse's additionalContext,
// which the test engine does not carry to the tool result, so the call runs through the engine
// and the module's hook is called itself for the text.
async function direct(call: Record<string, unknown>, files: Record<string, string>): Promise<T> {
  const $ = {
    env: { get: async () => undefined },
    session: { cwd: async () => BRAIN },
    fs: {
      exists: async (p: string) => norm(p) in files,
      read: async (p: string) => {
        if (!(norm(p) in files)) throw new Error('ENOENT')
        return files[norm(p)]!
      },
    },
  }
  return dataPreToolUse($ as T, call as T, (async () => ({})) as T)
}
async function warned($: T, eng: ReturnType<typeof engine>, call: Record<string, unknown>, match: RegExp, files: Record<string, string> = { [README]: GOOD_README }) {
  await passes($, eng, call)
  const r = await direct(call, files)
  expect(r.deny).toBeUndefined()
  const text = ((r.additionalContext ?? []) as string[]).join('\n')
  expect(text).toMatch(match)
  expect(text).not.toContain('denied')
}

test('a format hit and a PII hit together: denied for the PII only, the format hit is not in the deny', async () => {
  const r = await direct(write(`${ROOT}04.csv`, CSV(['2026-10-08,Northwind,robin@example.com,1'])), { [README]: GOOD_README })
  expect(r.deny).toMatch(/PII: email/)
  expect(r.deny).not.toMatch(/topic folder/)
})

test('paths: only csv, sql, README.md and xlsx under shared-data-files-*', () => {
  expect(kindOf(`${ROOT}1 Tickets/04 x.csv`)?.kind).toBe('csv')
  expect(kindOf(`${ROOT}q.sql`)?.kind).toBe('sql')
  expect(kindOf(README)).toEqual({ kind: 'readme', root: ROOT, top: true })
  // Windows opens the same file whatever the case.
  expect(kindOf(`${ROOT}readme.md`)?.kind).toBe('readme')
  expect(kindOf(`${ROOT}ReadMe.MD`)?.kind).toBe('readme')
  expect(kindOf(`${ROOT}1 Tickets/README.md`)?.top).toBe(false)
  expect(kindOf(`${ROOT}a.xlsx`)?.kind).toBe('xlsx')
  expect(kindOf(`${ROOT}notes.md`)).toBeUndefined()
  expect(kindOf(`${BRAIN}/knowledge/product/other/a.csv`)).toBeUndefined()
  expect(kindOf('E:\\repos\\team-brain\\knowledge\\product\\shared-data-files-x\\a.csv')?.kind).toBe('csv')
})

test('PII hits: email, IPv4, AWS account, ARN, phone', () => {
  expect(findPii('owner,robin@example.com')[0]).toMatch(/email/)
  expect(findPii('src 10.0.12.7 port')[0]).toMatch(/IPv4/)
  expect(findPii('account,123456789012')[0]).toMatch(/AWS account/)
  expect(findPii('arn:aws:iam::123456789012:role/x').join()).toMatch(/ARN/)
  expect(findPii('call +44 20 7946 0958')[0]).toMatch(/phone/)
  expect(findPii('call 020-7946-0958')[0]).toMatch(/phone/)
  expect(findPii('call (415) 555-0134')[0]).toMatch(/phone/)
})

test('PII near misses: dates, versions, uuids, LIKE patterns, counts, hostnames', () => {
  expect(findPii('2026-11-12,2026-10-08 10:00,1.59.1,24.22.1')).toEqual([])
  expect(findPii('id b2000009-1234-4abc-8def-123412341234')).toEqual([])
  expect(findPii("WHERE email NOT LIKE '%@acme.example'")).toEqual([])
  expect(findPii('open,809,797,156,1275,12345678901')).toEqual([])
  expect(findPii('host replica-03.bookings.acme.example')).toEqual([])
  expect(findPii('ratio 67.9 and 0.5.1')).toEqual([])
})

test('hit: a csv with a test account row is denied, each configured account by name or id', async ($, on) => {
  engine(on)
  for (const row of [
    '2026-10-08,Acme,2,2',
    '2026-10-08,Acme Calendar Sync Test,0,0',
    '2026-10-08,AcmeSandbox,0,0',
    '2026-10-08,Acme Booking Dogfood,1,0',
    '2026-10-08,Globex Sandbox,1,0',
    '2026-10-08,Initech sandbox,1,0',
    '2026-10-08,Hooli Booking QA,1,0',
    '2026-10-08,a1000003-0000-0000-0000-000000000000,1,0',
  ])
    await denied($, write(`${SUB}04.csv`, CSV([row])), /test account rows: .*Filter the test accounts listed in company\/data\.md § Test accounts to exclude out of the data/)
})

test('near miss: a csv of real customers passes; a sql that excludes test accounts passes', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, write(`${SUB}04.csv`, CSV(['2026-10-08,Northwind,5,1', '2026-10-08,Initech,3,0'])))
  await passes($, eng, write(`${SUB}04.sql`, "SELECT 1 FROM customers WHERE name NOT IN ('Acme','AcmeSandbox')"))
})

test('hit: a csv with an email is denied', async ($, on) => {
  engine(on)
  await denied($, write(`${SUB}people.csv`, CSV(['2026-10-08,Northwind,robin@example.com,1'])), /PII: email/)
})

test('hit: a csv or sql before the top README exists warns and runs', async ($, on) => {
  const eng = engine(on, {})
  await warned($, eng, write(`${SUB}04.csv`, CSV(['2026-10-08,Northwind,5,1'])), /no README\.md/, {})
})

test('hit: a top README with no Known errors section warns and runs', async ($, on) => {
  const eng = engine(on, {})
  await warned($, eng, write(README, GOOD_README.replace('## Known errors', '## Errors we saw')), /Known errors/, {})
})

test('near miss: a sub-folder README needs no Known errors section', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, write(`${SUB}README.md`, SUB_README))
})

test('hit: SQL outside a fenced block warns and runs', async ($, on) => {
  const eng = engine(on, {})
  await warned($, eng, write(README, `${GOOD_README}\nSELECT * FROM tickets\n`), /SQL outside a fenced block/, {})
})

test('near miss: the good README passes; prose that says "select" passes', async ($, on) => {
  const eng = engine(on, {})
  await passes($, eng, write(README, GOOD_README))
  await passes($, eng, write(README, `${GOOD_README}\nPick the select few rows you need.\n`))
})

test('README tables: a data row naming a test account is denied, a row describing the exclusion passes', () => {
  expect(check('readme', `${GOOD_README}\n| Customer | Open |\n|---|---|\n| Acme | 809 |\n`).join()).toMatch(/test account rows: Acme/)
  expect(check('readme', `${GOOD_README}\n| Open tickets | latest date, minus Acme and Acme Calendar Sync Test |\n`)).toEqual([])
  expect(check('readme', `${GOOD_README}\n| Test or internal | AcmeSandbox, Acme |\n`)).toEqual([])
})

test('hit: an Edit that adds an email to the README is checked on the file after the edit', async ($, on) => {
  engine(on)
  await denied($, { tool: 'Edit', file_path: README, old_string: '## SQL', new_string: 'Owner robin@example.com\n\n## SQL' }, /PII: email/)
})

test('hit: an Edit that removes Known errors warns and runs; near miss: an edit elsewhere passes', async ($, on) => {
  const eng = engine(on)
  await warned($, eng, { tool: 'Edit', file_path: README, old_string: '## Known errors', new_string: '## Notes' }, /Known errors/)
  await passes($, eng, { tool: 'Edit', file_path: README, old_string: 'by day.', new_string: 'by day, since 2026-09-09.' })
})

test('hit: .xlsx warns on a Write and on a Bash command; near miss: xlsx elsewhere and csv in Bash pass', async ($, on) => {
  const eng = engine(on)
  await warned($, eng, write(`${ROOT}all.xlsx`, 'x'), /no \.xlsx/)
  await warned($, eng, { tool: 'Bash', command: `python3 make.py --out "${BRAIN}/knowledge/product/shared-data-files-2026-11-12/all.xlsx"` }, /no \.xlsx/)
  await passes($, eng, { tool: 'Bash', command: 'python3 make.py --out /tmp/all.xlsx' })
  await passes($, eng, { tool: 'Bash', command: `cp a.csv ${SUB}a.csv` })
})

test('near miss: files outside the data folders are not checked', async ($, on) => {
  const eng = engine(on, {})
  await passes($, eng, write(`${BRAIN}/drafts/x.csv`, CSV(['2026-10-08,Acme,robin@example.com,1'])))
})

// Emails in SQL are filter literals ------------------------------------------------------------

const SQL_EMAIL_README = `${GOOD_README}\n\`\`\`sql\nSELECT count(*) FROM reminders r WHERE r.sent_from = 'reminders@example.org'\n\`\`\`\n`

test('near miss: an email inside a fenced sql block passes (reminders@example.org is a filter literal)', async ($, on) => {
  const eng = engine(on)
  expect(findPii(SQL_EMAIL_README)).toEqual([])
  await passes($, eng, write(`${SUB}README.md`, `${SUB_README}\n\`\`\`sql\nWHERE r.sent_from = 'reminders@example.org'\n\`\`\`\n`))
  await passes($, eng, write(`${SUB}17.sql`, "SELECT count(*) FROM reminders r WHERE r.sent_from = 'reminders@example.org'"))
})

test('hit: an email outside the sql fence, or inside a non-sql fence, is still denied', async ($, on) => {
  engine(on)
  expect(findPii(`${SQL_EMAIL_README}\nOwner is robin@example.com\n`)[0]).toMatch(/email/)
  expect(findPii('```\ndana@example.com\n```\n')[0]).toMatch(/email/)
  expect(findPii('```json\n{"u":"robin@example.com"}\n```\n')[0]).toMatch(/email/)
  await denied($, write(`${SUB}README.md`, `${SUB_README}\n\`\`\`sql\nSELECT 1\n\`\`\`\nAsk robin@example.com\n`), /PII: email/)
})

test('hit: other PII inside a sql fence is still denied (account id, IPv4)', () => {
  expect(findPii('```sql\nWHERE account = 123456789012\n```\n')[0]).toMatch(/AWS account/)
  expect(findPii('```sql\nWHERE ip = 10.0.12.7\n```\n')[0]).toMatch(/IPv4/)
})

test('a ``` block inside a ```` block stays code: no data row, no loose SQL, no heading', () => {
  const md = '````\n```\nx\n```\n| AcmeCorp | 12 |\nSELECT a FROM b\n````\n| Real | 1 |\n'
  expect(dataRows(md, 'md')).toEqual(['| Real | 1 |'])
  expect(unfencedSql(md)).toBeUndefined()
  expect(unfencedSql('```\nx\n````\nSELECT a FROM b\n')).toBe('SELECT a FROM b')
})

test('the sql fence closes on its own marker: text after it is checked again', () => {
  expect(withoutSqlFences('```sql\na@example.net\n```\nc@example.net')).toBe('```sql\n\n```\nc@example.net')
  expect(withoutSqlFences('~~~SQL\na@example.net\n~~~\n')).toBe('~~~SQL\n\n~~~\n')
})

// A sample topic README excerpt: a sql fence on the booking app's own tables.
const BOOKINGS_EXCERPT = [
  '```sql',
  'CREATE TEMP TABLE wk AS',
  'SELECT s.studio_id, s.plan, r.reservation_id, r.source, r.room_id,',
  "       date_trunc('week', r.starts_at) AS week,",
  "       CASE WHEN r.reminder_from = 'reminders@example.org' THEN 'auto'",
  "            WHEN r.reminder_from IS NULL THEN 'none' ELSE 'manual' END AS reminder_kind",
  'FROM reservations r JOIN studios s ON s.id = r.studio_id',
  "WHERE r.status <> 'cancelled' AND r.note !~ '^demo '",
  '```',
].join('\n')

test('sample excerpt: a weekly reservations README sql with reminders@example.org passes every check', () => {
  expect(check('readme', `${SUB_README}\n${BOOKINGS_EXCERPT}\n`, false)).toEqual([])
  // the same literal outside the fence is still an email
  expect(check('readme', `${SUB_README}\nSender reminders@example.org\n`, false).join()).toMatch(/PII: email/)
})

// One folder per topic ---------------------------------------------------------------------------

test('hit: a csv or sql at the top of the data folder warns and runs; near miss: in a topic folder passes', async ($, on) => {
  const eng = engine(on)
  await warned($, eng, write(`${ROOT}04.csv`, CSV(['2026-10-08,Northwind,5,1'])), /topic folder/)
  await warned($, eng, write(`${ROOT}04.sql`, 'SELECT 1'), /topic folder/)
  await passes($, eng, write(`${SUB}04.csv`, CSV(['2026-10-08,Northwind,5,1'])))
})

// Contents table ---------------------------------------------------------------------------------

test('hit: a README with no table warns and runs; a table inside a fence does not count; near miss: a table passes', async ($, on) => {
  const eng = engine(on)
  await warned($, eng, write(`${SUB}README.md`, '# Tickets\n\nFiles 01 to 05.\n'), /no table/)
  await warned($, eng, write(`${SUB}README.md`, '# Tickets\n\n```\n| a | b |\n```\n'), /no table/)
  await passes($, eng, write(`${SUB}README.md`, SUB_README))
})

// Top README opening and one Known errors --------------------------------------------------------

test('hit: a top README with no "what it gives" opener before Known errors warns and runs', async ($, on) => {
  const eng = engine(on, {})
  const noOpener = GOOD_README.replace('## What this data gives you', '## Intro').replace('## What it shows', '## Notes')
  await warned($, eng, write(README, noOpener), /does not open with what the data gives/, {})
  const late = noOpener.replace('## Known errors', '## Known errors\n\n## What this data gives you\n')
  expect(openerProblems(late).join()).toMatch(/does not open/)
})

test('hit: an insight bullet with no file reference or no number; near miss: number plus file passes', () => {
  expect(openerProblems(GOOD_README)).toEqual([])
  expect(openerProblems(GOOD_README.replace('(1/09)', '')).join()).toMatch(/no file reference/)
  expect(openerProblems(GOOD_README.replace('- 318 of 4,706 open tickets were reopened at least once (1/09)', '- Reopens are rare (1/09)')).join()).toMatch(/no number/)
  expect(openerProblems(GOOD_README.replace('(1/09)', '(01 Urgent and high by day.csv)'))).toEqual([])
  // a date alone is not the number
  expect(openerProblems(GOOD_README.replace('- 318 of 4,706 open tickets were reopened at least once (1/09)', '- Tickets fell on 2026-09-30 (1/01)')).join()).toMatch(/no number/)
})

test('hit: two Known errors sections, or one in a topic README, warn and run', async ($, on) => {
  const eng = engine(on)
  await warned($, eng, write(README, `${GOOD_README}\n## Known errors\n\n- more\n`), /2 .{0,4}Known errors.{0,4} sections/)
  await warned($, eng, write(`${SUB}README.md`, `${SUB_README}\n## Known errors\n\n- x\n`), /lives in the top README/)
})

test('hit: "no SQL needed" as value is denied; near miss: other SQL talk passes', () => {
  expect(check('readme', GOOD_README.replace('by day.', 'by day. No SQL needed.')).join()).toMatch(/is not value/)
  expect(check('readme', GOOD_README.replace('by day.', 'by day. Each query sits in a sql block.'))).toEqual([])
})

// Data source breaks (config gate.data.sourceBreaks) and test accounts off when unset -------------

const INV = `${ROOT}3 Billing/`
const INV_CSV = (dates: string[]) => ['Month,Invoices,Paid', ...dates.map(d => `${d},100,15`)].join('\n') + '\n'

test('hit: an invoice csv spanning the configured 2026-03-01 break warns and runs, naming the date and the note', async ($, on) => {
  const eng = engine(on)
  expect(sourceBreaks()).toHaveLength(1)
  expect(spansBreak(INV_CSV(['2026-02-28', '2026-03-01']), '2026-03-01')).toEqual(['2026-02-28', '2026-03-01'])
  await warned($, eng, write(`${INV}01 Invoices by month.csv`, INV_CSV(['2026-01-01', '2026-04-01'])), /2026-03-01 data source break \(billing moved to the new billing system/)
  await warned($, eng, write(`${ROOT}5 Revenue/10 INVOICE totals.csv`, INV_CSV(['2026-01-01', '2026-04-01'])), /data source break/)
})

test('near miss: an invoice csv all on one side of the break, or a csv whose path lacks the files word, passes', async ($, on) => {
  const eng = engine(on)
  expect(spansBreak(INV_CSV(['2026-03-01', '2026-04-01']), '2026-03-01')).toBeUndefined()
  expect(spansBreak(INV_CSV(['2026-01-01', '2026-02-28']), '2026-03-01')).toBeUndefined()
  await passes($, eng, write(`${INV}01 Invoices by month.csv`, INV_CSV(['2026-03-01', '2026-04-01'])))
  await passes($, eng, write(`${SUB}01 Urgent and high by day.csv`, INV_CSV(['2026-01-01', '2026-04-01'])))
})

test('unset: no gate.data.sourceBreaks and no testAccounts, neither check fires', () => {
  const gate = { ...(FIXTURE.gate as Record<string, unknown>) }
  delete gate.data
  useConfig({ ...FIXTURE, gate, testAccounts: [] })
  try {
    expect(sourceBreaks()).toEqual([])
    expect(check('csv', INV_CSV(['2026-01-01', '2026-04-01']), false, `${INV}01 Invoices by month.csv`)).toEqual([])
    expect(check('csv', CSV(['2026-10-08,AcmeSandbox,0,0', '2026-10-08,Acme,2,2']), false, `${SUB}04.csv`)).toEqual([])
    expect(check('readme', `${GOOD_README}\n| Customer | Open |\n|---|---|\n| Acme | 809 |\n`)).toEqual([])
    // A malformed break (no date, or no files word) is ignored, not a crash.
    useConfig({ ...FIXTURE, gate: { ...gate, data: { sourceBreaks: [{ date: 'March', files: 'invoice' }, { date: '2026-03-01', files: '' }] } } })
    expect(sourceBreaks()).toEqual([])
  } finally {
    useConfig(FIXTURE)
  }
})

test('hit: on a CRLF README, a multi-line LF Edit that adds an email is still denied', async ($, on) => {
  const crlf = GOOD_README.replace(/\n/g, '\r\n')
  engine(on, { [README]: crlf })
  await denied($, { tool: 'Edit', file_path: README, old_string: '## What it shows\n\n', new_string: '## What it shows\n\nOwner robin@example.com\n\n' }, /PII: email/)
})

const TABLE = '# T\n\n| A | B |\n| --- | --- |\n'
const accountHits = (kind: 'csv' | 'readme', text: string) => check(kind, text, false).filter(h => h.startsWith('test account rows:'))

test('a README row for a test account is data whatever its name or status cell says', () => {
  try {
    useConfig({ ...FIXTURE, testAccounts: [{ name: 'Calendar Sync Test', id: '' }, { name: 'AcmeSandbox', id: '' }] })
    for (const row of ['| Calendar Sync Test | 12 |', '| AcmeSandbox | removed |', '| AcmeSandbox | internal | 4 |']) expect([row, accountHits('readme', TABLE + row).length]).toEqual([row, 1])
    // A row that describes the exclusion passes.
    for (const row of ['| 2 test accounts: AcmeSandbox, Calendar Sync Test | 12 |', '| Excluded | AcmeSandbox |', '| Filter | rows of AcmeSandbox are removed |']) expect([row, accountHits('readme', TABLE + row)]).toEqual([row, []])
  } finally {
    useConfig(FIXTURE)
  }
})

test('a test account name that ends in punctuation is matched; an id with no name matches only that id', () => {
  try {
    useConfig({ ...FIXTURE, testAccounts: [{ name: 'Acme Inc.', id: '' }, { name: 'Umbrella (test)', id: '' }, { name: '', id: '1001' }] })
    expect(accountHits('csv', 'a,b\nAcme Inc.,4')).toHaveLength(1)
    expect(accountHits('csv', 'a,b\n4,Acme Inc.')).toHaveLength(1)
    expect(accountHits('csv', 'a,b\nUmbrella (test),4')).toHaveLength(1)
    expect(accountHits('csv', 'a,b\n1001,4')).toHaveLength(1)
    expect(accountHits('csv', 'a,b\n2026-10-08,Northwind\nMyAcme Inc.,5')).toEqual([])
  } finally {
    useConfig(FIXTURE)
  }
})
