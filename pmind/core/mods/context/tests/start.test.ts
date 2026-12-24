import { expect, test } from 'claude-code/testing'
import { BRAIN, HOME, engine, rule } from './world'

// Session start: the gate picker is the mod's only note. The brain pull, the top recurring rules
// and the brain's commits since yesterday are core/scripts/startup.py's (its tests cover them).

const CONFIG = { brainRoot: '.', rulesRoots: ['rules'], commits: { skip: ['^Tidy'] } }
const FILES = { [`${BRAIN}/rules/writing/voice.md`]: rule(['drafts/**'], '## Tightening\n\nRecurred: 2026-11-01, 2026-11-05\n') }

for (const cwd of [BRAIN, `${BRAIN}/drafts`, HOME]) {
  test(`session start in ${cwd}: no pull, no recurring rules, no commits, no git call`, async ($, on) => {
    const pointer = { [`${HOME}/.claude/pm-brain.json`]: JSON.stringify({ brainConfig: `${BRAIN}/brain.config.json` }) }
    const w = engine(on, { config: CONFIG, files: { ...FILES, ...pointer }, git: { exitCode: 0, stdout: 'a1b2c3d x\n' }, cwd })
    for (const source of ['startup', 'clear'] as const) {
      expect((await $.classic.SessionStart({ source })).additionalContext).toBeUndefined()
    }
    expect(w.runs.filter(r => r[0] === 'git')).toEqual([])
    expect(w.fires().some(f => ['brain-pull', 'recurring', 'commits'].includes(f.check))).toBe(false)
  })
}
