# User segments

Copy to `knowledge/users/segments.md` when the first segment has a definition and a size. Segments are observable groups (plan, usage tier, industry, region, lifecycle stage), not motivations; motivations go in personas ([`personas.md`](./personas.md)).

```markdown
# User segments

## <segment name>

- Definition: <the rule that puts a user or account in or out>
- Size and share: <count, share of base>  [src: ...]
- Behaves differently in: <what they do that others do not>  [src: ...]
- Why it matters: <the decision this segment changes>
- Last revised: YYYY-MM-DD
```

- Size and share come from a saved pull (`data-pull` skill), never an estimate; unknown is written as unknown with the query that would answer it
- Tags: `decisions/_SCHEMA.md` § Source tags
- Name the segment on every insight it supports (`discovery` skill § C step 11)
- Account segments: the Tier or segment column of `knowledge/gtm/accounts.md` uses these segment names, so theme weights roll up by segment
