// The multi-part heuristic: asks, files, pulls and broad asks.
import { expect, test } from 'claude-code/testing'
import { askCount, fileCount, isBroad, isMultiPart, pullCount } from '../hooks/multi-part'

test('one-line asks stay quiet', () => {
  for (const p of [
    'what is open',
    'fix the typo in INDEX.md',
    'draft a Slack post for the Outlook launch',
    'tighten this',
    'is the deck ready?',
    'no, the other file',
    'build the people page prototype',
    'open https://tickets.example/acme/project/a and https://tickets.example/acme/project/b',
    'what did Robin say in the Linear review?',
  ]) expect(isMultiPart(p)).toBe(false)
})

test('2+ independent asks, files or pulls get the gate', () => {
  expect(isMultiPart('draft the post. Then update the deck.')).toBe(true)
  expect(isMultiPart('1. fix the pane\n2. bump the version')).toBe(true)
  expect(isMultiPart('- people page\n- invoices page')).toBe(true)
  expect(isMultiPart('what shipped this week? who owns Outlook sync?')).toBe(true)
  expect(isMultiPart('read mods/README.md and rules/writing.md')).toBe(true)
  expect(isMultiPart('what did Quinn say about Acme in Slack and Granola')).toBe(true)
  expect(isMultiPart('pull the prod db count and the Notion page')).toBe(true)
})

test('one broad ask gets the gate', () => {
  for (const p of [
    'audit the brain',
    'go over the memory and see if it needs to be reduced',
    'research competitors',
    'check every skill',
    'compare calendar setup across customers',
    'review all the mods',
    'clean up the whole drafts folder',
    'scan everything for em dashes',
    'find each open ask',
    'analyze the entire roadmap',
  ]) {
    expect(isBroad(p)).toBe(true)
    expect(isMultiPart(p)).toBe(true)
  }
})

test('narrow one-line asks stay quiet', () => {
  for (const p of ['bump the version', 'what time is it', 'open the deck', 'fix the typo in line 3', 'yes', 'A', 'review the PRD', 'check it']) {
    expect(isBroad(p)).toBe(false)
    expect(isMultiPart(p)).toBe(false)
  }
})

test('each or every inside a question is not a broad ask', () => {
  for (const p of [
    'did you check every skill?',
    'is each finding sourced in the review?',
    'why does every audit row cite the line?',
  ]) {
    expect(isBroad(p)).toBe(false)
    expect(isMultiPart(p)).toBe(false)
  }
  // still broad: the same words as an ask, a request worded as a question, or another scope word
  expect(isBroad('check every skill')).toBe(true)
  expect(isBroad('can you check every skill?')).toBe(true)
  expect(isBroad('did you review all the mods?')).toBe(true)
  expect(isBroad('check every skill. did you see each one?')).toBe(true)
})

test('any splittable ask gets the gate, not only sweep verbs', () => {
  for (const p of [
    'fix every broken link in the drafts',
    'merge the 9 competitor files',
    'update all the Linear tickets in the cycle',
    'tighten these posts',
    'rewrite each slide',
    'build 6 prototypes',
    'deslop every draft from this week',
    'clone the 12 competitor homepages',
    'change the mods so every task can fan out',
  ]) {
    expect(isBroad(p)).toBe(true)
    expect(isMultiPart(p)).toBe(true)
  }
  for (const p of ['check back in 10 minutes', 'cut it to 200 words', 'fix line 3', 'update the deck']) {
    expect(isBroad(p)).toBe(false)
  }
})

test('the counters', () => {
  expect(askCount('check it; fix it')).toBe(2)
  expect(askCount('please review the PRD')).toBe(1)
  expect(fileCount('a.md, a.md and A.md')).toBe(1)
  expect(fileCount('see https://x.com/a/b.md')).toBe(0)
  expect(pullCount('Slack, Slack, linear')).toBe(2)
})
