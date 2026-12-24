// Whether the owner's prompt reads like a correction. One copy: core/mods/shared/correction.ts, copied
// into each mod by core/scripts/sync_shared.py (it needs ./prompt.ts, which the sync copies with it).
//
// A correction turn: the owner's prompt corrects the model, repeats an earlier instruction, or
// overrides its output. These patterns are those three cases as words. Machine prompts never
// count. Code blocks and inline code are not the owner's words.
import { LEAD_REMINDERS, isMachinePrompt, isOwnerPrompt } from './prompt'

export { isMachinePrompt, isOwnerPrompt }

// Apostrophes are optional throughout: the owner types fast ("dont", "isnt", "sohuld").
const CORRECTS =
  /^\s*(?:no+(?!\s+(?:need|problem|worries|rush|you were right)\b)|nope|nono|not|wrong)\b|(?<!\bi was )\b(?:wrong|worong|wrnog|incorrect|inaccurate|isn'?t accurate|not accurate|not real|not a good|not the (?:solution|point|right)|makes? no sense|irrelevant|really bad|fucked up|slop|hide\w*ous|unreadable|isn'?t (?:very |really |that )?(?:good|important|right|clear|impactful|proactive|true|needed|helpful|accurate|real)|(?:very|so) (?:very )?(?:generic|confusing|dense|long|wordy)|you (?:combined|blocked|broke|missed|forgot|ignored|dropped|mixed|removed)|unusable|unhearable|ugly|wonky|overly \w+|too (?:much|many|long|short|high|low|big|small|dense|general|generic|detailed|analytical|verbose|wordy|busy|slow))\b/i
const REPEATS =
  /\bi (?:already |just )?(?:said|told you|asked (?:you|for)|mean|meant)\b|\bwhen i say(?! so\b)\b|\byou keep\b|(?<!\bsure (?:it |that )?)\bstill (?:not|isn'?t|aren'?t|doesn'?t|wrong|broken|missing|there|very|too|has|have|a|don'?t|doesn'?t|confusing|in|int|on|shows?|says?)\b|(?<!\bdon'?t )\bremember\b|\bno (?:n(?:ee|e)e?d|ened) (?:for|to (?:say|check|mention|make|have))|\bi (?:dont|don'?t) see (?:it|them|that)\b|\bwhere is (?:the )?\w+\?|\bthe same thing\?|\bc(?:hange|ahnge|hnage) [^.?!\n]{0,40}\bback\b|\b(?:is|are|isn'?t|aren'?t) (?:not )?(?:invented|made up)|\b(?:did|have) you not\b|\bwhat happened to\b|\bwhere did (?:that|this|it|the|those)\b/i
const OVERRIDES =
  /\b(?:shouldn'?t|s(?:hould|ohuld|houdl|hsould) (?:be|have|only|just|all|stay\w*|not|look)|(?:from|form) now on|save that|why do we need|don'?t (?:need|want|ask)\w*|is (?:there|that|this|it) real+y|we'?re not|isn'?t (?:that|what|this|there)|there (?:isn'?t|aren'?t)|i'?d rather|rather than|s(?:hould|ohuld) remove|not (?:just|a|an|the|what|part|in|on|for|sending|only)|(?:^\s*|you can |please |dont |don'?t )stop|stop \w+ing|why (?:would|did|do|does|are|is) (?:you|the|it|this|that))\b|, not (?:the|a|an|just|my|our|in|on)\b/i
// Text the owner pasted from elsewhere (a brief, a log), and lines copied out of a terminal box.
const PASTED = /<pasted_content\b[^>]*>[\s\S]*?<\/pasted_content\b[^>]*>|^[ \t]*\u2502.*$/gm
/** The owner's own words: lead reminders, pasted blocks, code blocks and inline code cut. */
export const ownerWords = (prompt: string): string =>
  prompt.replace(LEAD_REMINDERS, '').replace(PASTED, ' ').replace(/```[\s\S]*?```/g, ' ').replace(/`[^`\n]*`/g, ' ')

const PATTERNS = { corrects: CORRECTS, repeats: REPEATS, overrides: OVERRIDES } as const

/** The detector, pure: each pattern group that matched the owner's words, with the words it
 *  matched ("corrects: wrong"). Empty for a machine prompt or no match. */
export function correctionHits(prompt: string | undefined): string[] {
  if (prompt === undefined || !isOwnerPrompt({ prompt })) return []
  const p = ownerWords(prompt).replace(/[\u2018\u2019]/g, "'")
  const hits: string[] = []
  for (const [name, re] of Object.entries(PATTERNS)) {
    const m = re.exec(p)
    if (m) hits.push(`${name}: ${m[0].trim()}`)
  }
  return hits
}

export function isCorrection(prompt: string | undefined): boolean {
  return correctionHits(prompt).length > 0
}
