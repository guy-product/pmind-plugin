// Local page keys (scheme://host:port/path, no query or hash) this session
// has opened, main thread and subagents together.
export type Opened = string[]
// True once one of the owner's main-thread prompts this session asked about PM
// self-improvement; unset before.
export type SelfOpen = boolean
// Whether the owner's latest main-thread prompt has an open, show or look word;
// unset before their first prompt.
export type OpenAsked = boolean
// Build go state for this session: 'go' after the owner's go word, 'stop' after
// their good enough, unset before either (was build-gate's).
export type Go = 'go' | 'stop'
// The calls this session the gate asked the owner about (decide.ts askKey), newest last: the
// PermissionRequest decider keeps exactly these for the owner.
export type Asked = string[]
// The owner's yeses to writes (hooks/yes.ts). A family is the ticket tool, Sheets or a writeGates.ask prefix.
//   session   families whose yes covers the session (never the ticket tool: that one is a file)
//   next      families the owner's last prompt said yes to, for one write each
//   claimed   the calls holding such a yes, until they run
//   approved  calls the owner approved that have not run without error yet: a retry needs no second yes
export type Yes = { session: string[]; next: string[]; claimed: { family: string; key: string }[]; approved: string[] }
// True from an owner's prompt that says "publish anyway" (or send, post, ship, share) until the next
// prompt or the one publish it lets past the meta-scan blocks.
export type PublishAnyway = boolean

declare module 'claude-code' {
  interface PluginState {
    // The gate plugin's state: open-guards (rule-locks), build-gate's go, the decider's asked set,
    // the yeses to writes and the publish-anyway pass.
    gate: { opened: Opened; selfOpen: SelfOpen; openAsked: OpenAsked; go: Go; asked: Asked; yes: Yes; publishAnyway: PublishAnyway }
  }
}
