# Prototype handoff

What the building team gets once the owner has reviewed a prototype: spec, then prototype, then tasks. No code handoff unless the owner asks for one; the prototype code stays where it is. What design gets instead: [`design-handover.md`](./design-handover.md).

```
Spec: <link to the project or PRD>
Prototype: <link that opens on the changed page, flags named>
Flags to turn on: <flag> (<what it shows>), ... <drop this line when the prototype has no flags>

Flows:
1. <who does what, where, and what they see, in plain words>
2. ...

Keep:
• <behavior or layout the team builds as shown>

Throw away:
• <prototype shortcut not meant for the product: fake data, stub actions, demo sign-in>

Tasks:
1. <one buildable piece, tied to a flow or spec WHAT line>
2. ...

Open:
• <questions the prototype did not answer, for the team or the owner>
```

- Flows come from the spec WHAT only; at most 4, about 5 steps each
- Every Keep line traces to the spec or a DESIGN-DECISIONS.md row
- Throw away always lists the fake data and anything behind a demo-only switch
- Tasks follow the spec order; one task per piece the team can ship alone
- Never repeat the spec's outcome or why; the spec is linked
- No code names; say what the customer sees
- Code: only when the owner asks, as a link to the prototype branch, never a patch
- Write to the ticket tool only per COMPANY.md § Write gates
