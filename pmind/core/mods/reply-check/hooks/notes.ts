// What each reply-check hit says, and which checks.json row it is. The owner's name comes from
// config owner.name, and each note ends on its rule home from config checks.<id>.rule or its row
// (./settings ruleTag).
import type { Hit } from './reply'
import { S, ruleTag } from './settings'

/** The checks.json row id each code hit logs and cites. A check whose row holds the same rule
 *  shares that row; the rest have their own. */
export const ROW_ID: Record<Hit['check'], string> = {
  'line-cite': 'line-cite',
  'no-color': 'colorful',
  'md-fence': 'md-fence',
  deslop: 'draft-receipt',
  'draft-receipt': 'draft-receipt',
  'bare-lines': 'bare-lines',
  'word-count': 'word-count',
  'brain-only': 'draft-only',
  clipboard: 'clipboard',
  'show-text': 'show-text',
  'restart-ask': 'restart-ask',
  'retry-denied': 'retry-denied',
  'save-offer': 'save-offer',
  'no-push': 'no-push',
  'other-threads': 'other-threads',
  'asked-already': 'asked-already',
  reask: 'reask',
  greeting: 'greeting',
  'open-ids': 'bare-ticket-id',
  'loop-in': 'loop-in',
  'personal-work': 'personal-work',
  'agent-scope': 'agent-scope',
  'typo-guess': 'typo-guess',
  'task-each': 'task-each',
  'memory-first': 'memory-first',
  'pane-width': 'pane-width',
  'config-claim': 'config-claim',
  'read-order': 'read-order-owner',
  'learning-first': 'learning-first',
}

/** The row id of a hit: read-order carries its row in `detail`. */
export const rowIdOf = (h: Hit): string => (h.check === 'read-order' ? `read-order-${h.detail}` : ROW_ID[h.check])

const o = () => S.owner

const SAY: Record<Hit['check'], (h: Hit) => string> = {
  'brain-only': h => `it said "${h.quote}" with no write call this turn. Say it is a brain draft only and the deck, ticket or post is untouched.`,
  clipboard: h => `it showed paste-ready text ("${h.quote}") with no clipboard copy this turn. Push it to the clipboard as well as printing it.`,
  'show-text': h => `it edited ${h.quote} and the reply had no fenced block. Show the full text in the reply after every edit.`,
  'restart-ask': h => `it handed ${o()} "${h.quote}" as their step. Never make a resume or restart their step: run a fresh headless process instead, such as \`claude -p\`.`,
  'retry-denied': h => `it sent a ${h.quote} call again, unchanged, after it was denied. Never retry a denied call verbatim or work around it: park it and list it.`,
  'save-offer': h => `it offered a save ("${h.quote}"). Save and push without asking, every step.`,
  'no-push': h => `it edited ${h.quote} in the brain and no git push ran this turn. Commit and push after every step, unasked.`,
  'other-threads': h =>
    h.detail === 'repeat'
      ? `it closed on the same question as the previous reply ("${h.quote}"). Raise an open call once; if ${o()} moved on, it lives in the waiting list.`
      : `it closed on "${h.quote}". Other threads stay in the waiting list; close on this thread's next step only.`,
  'md-fence': h => `it showed a \`\`\`markdown fence with ## lines ("${h.quote}"). Use \`\`\`ini with [SECTION] headers.`,
  'asked-already': h =>
    `it suggested "${h.quote}" with no chat read or search this turn. Read every thread in the channel where ${o()} would ask, their replies included, and suggest only what they have not asked.`,
  reask: h =>
    h.detail === 'push'
      ? `${o()} said "${h.quote}" and no ticket write ran this turn. Push now, the same turn; if a gate denies it, say which gate and what it needs.`
      : `${o()} had said yes and the reply re-asked ("${h.quote}"). One yes covers the batch: run every item and report once.`,
  greeting: h => `its message text opened with a greeting ("${h.quote}"). Messages to people have no greeting by name: asks only.`,
  'open-ids': h => `it listed what waits on ${o()} with ${h.quote}. Give the title instead of the id; a link is fine.`,
  'line-cite': h => `it cited brain markdown by line number: "${h.quote}". Cite by section (the file, then § and its heading); line numbers move on every edit. Code files keep path:line.`,
  'no-color': h => `it had no heading, code span or fenced block (${h.detail}, opening "${h.quote}"), so it read all grey.`,
  'bare-lines': h => {
    const n = h.detail.split('+').find(x => /^\d+$/.test(x))
    const why = [
      ...(h.detail.includes('blockquote') ? ['sent paste-ready text as a > blockquote'] : []),
      ...(n !== undefined ? [`had ${n} paste-ready line(s) with a "- " or "* " marker or a closing period`] : []),
    ].join(' and ')
    return `it ${why} ("${h.quote}"). No blockquote: paste-ready text goes in a fence as bare lines, no marker, no period at the end.`
  },
  'word-count': h => `${o()} asked to ${h.quote} and the reply did not state the word count before and after. Say both numbers, as \`words 420 -> 260\`.`,
  deslop: h =>
    `it asked ${o()} for a yes on text meant to leave the chat ("${h.quote}") with no receipt for that exact text. Run it through ship.py (or /deslop) first so a receipt is written, then show the final text and ask.`,
  'draft-receipt': h =>
    h.detail === 'quote'
      ? `it showed text from ${h.quote} and that file has no ship.py receipt for its current text. Run ship.py on the file, then show it.`
      : `it offered text for a pick ("${h.quote}") with no ship.py receipt for each option. Run each through ship.py first, then ask.`,
  'loop-in': h => `it proposed "${h.quote}" as a step ${o()} did not ask for. Name the overlap once as a fact, then plan without them.`,
  'personal-work': h => `${o()}'s ask was personal and the turn called ${h.quote}. Personal asks get no work calendar, brain or role.`,
  'agent-scope': h => `the agent brief "${h.quote}" edits a deck, slides or a PRD and names nothing out of scope. List the sections it must not touch; an example edit applies only where ${o()} pointed.`,
  'typo-guess': h => `it read ${o()}'s word as a typo ("${h.quote}") with no check of brain names this turn. Search the names first.`,
  'task-each': h => `${o()} asked for "${h.quote}" and the turn launched ${h.detail} agent(s). One background agent per item, all in one message.`,
  'memory-first': h => `on a correction turn it wrote memory (${h.quote}) before launching the fix agents. Launch the fix first, then write memory in the same turn.`,
  'pane-width': h => `${o()} asked for a size change on a pane and ${h.quote} was edited with no columns or width change. Size words on a pane mean width.`,
  'config-claim': h => `it said "${h.quote}" with no read of this machine's settings, the app bundle or its docs this turn. Check before giving a shortcut, menu path or after-restart promise.`,
  'read-order': h =>
    h.detail === 'owner'
      ? `${o()} asked who owns something and the turn read git authors with no team, plan or ticket read. The owner is today's area owner; a commit author is the fallback, named as one.`
      : h.detail === 'brain'
        ? `${o()} asked a number question and the turn ran ${h.quote} before any brain or past-session search. Check the brain and past sessions first.`
        : h.detail === 'customer'
          ? `${o()} asked what a customer asked for and the turn read meeting notes before any chat search. Lead with the account owner's newest chat post.`
          : `${o()} asked "${h.quote}" and no ticket project was read live this turn. Read the project live and build what the developer needs.`,
  'learning-first': h => `the data summary opened with a table ("${h.quote}"). Lead with what we learn, one learning per line with its number; counts are the appendix.`,
}

export const say = (h: Hit): string => `${SAY[h.check](h).replace(/\.$/, '')}${ruleTag(rowIdOf(h))}.`

export const noteText = (hits: readonly Hit[]): string =>
  `REPLY-CHECK: your last reply broke ${hits.length === 1 ? 'a rule' : `${hits.length} rules`}. ` +
  hits.map((h, i) => `(${i + 1}) ${say(h)}`).join(' ') +
  ' Do it right from the next reply; do not apologise or re-send the last reply over it.'

export const toastText = (hits: readonly Hit[]): string => `reply-check: flagged ${hits.map(h => h.check).join(', ')} in the last reply`
