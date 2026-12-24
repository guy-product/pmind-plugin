import { expect, test } from 'claude-code/testing'
import { isMachinePrompt, isOwnerPrompt, isOwnerPromptStrict } from '../prompt'
import { isCorrection } from '../correction'

// Owner prompts against machine-made ones: notifications, hand-backs, reminders, peer messages.

test('machine prompts: hand-backs, task notifications, reminders only', () => {
  const back = '<system-reminder><tools-used-before-summary>x</tools-used-before-summary></system-reminder>\nAnother Claude session sent a message: done'
  expect(isMachinePrompt(back)).toBe(true)
  expect(isOwnerPrompt({ prompt: back })).toBe(false)
  expect(isOwnerPrompt({ prompt: '<task-notification>\n<status>completed</status>' })).toBe(false)
  expect(isOwnerPrompt({ prompt: '<system-reminder>x</system-reminder>' })).toBe(false)
  expect(isOwnerPrompt({ prompt: 'push it', source: 'system' })).toBe(false)
  expect(isOwnerPrompt({ prompt: back, source: 'user' })).toBe(false)
  expect(isOwnerPrompt({ prompt: 'push it', agent_id: 'a1' })).toBe(false)
  for (const start of ['<agent-message x', '[Subagent hand-back] y', '<teammate-message', '<channel-message']) expect(isMachinePrompt(start)).toBe(true)
  expect(isMachinePrompt('')).toBe(true)
})

test('owner prompts pass, reminders first included', () => {
  expect(isOwnerPrompt({ prompt: 'do all 5 save often', source: 'user' })).toBe(true)
  expect(isOwnerPrompt({ prompt: '<system-reminder>x</system-reminder>\nwhat else can we use this on' })).toBe(true)
  expect(isOwnerPrompt({ prompt: 'no', source: 'system' })).toBe(false)
})

test('strict reading: non-string prompt and a hand-back inside the first 400 characters', () => {
  expect(isOwnerPromptStrict({ prompt: 'push it' })).toBe(true)
  expect(isOwnerPromptStrict({ prompt: 42 })).toBe(false)
  expect(isOwnerPromptStrict({ prompt: 'report: [Subagent hand-back] done' })).toBe(false)
  expect(isOwnerPromptStrict({ prompt: `${'x'.repeat(401)} [Subagent hand-back]` })).toBe(true)
  expect(isOwnerPrompt({ prompt: 'report: [Subagent hand-back] done' })).toBe(true)
})

test('corrections: machine prompts never count; corrects, repeats, overrides do', () => {
  expect(isCorrection('<task-notification> the old one was wrong </task-notification>')).toBe(false)
  expect(isCorrection('Another Claude session sent a message: no, wrong file')).toBe(false)
  expect(isCorrection('<system-reminder>not the right one</system-reminder>\nadd a filter to the people page')).toBe(false)
  expect(isCorrection('add a filter to the people page')).toBe(false)
  expect(isCorrection('no, the sync one')).toBe(true)
  expect(isCorrection('I told him already its all good')).toBe(false)
  expect(isCorrection('i already said use the other file')).toBe(true)
  expect(isCorrection('it should be the March number')).toBe(true)
  expect(isCorrection('run `git status --wrong`')).toBe(false)
  expect(isCorrection(undefined)).toBe(false)
})
