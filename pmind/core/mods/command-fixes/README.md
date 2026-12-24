# command-fixes

- Rewrites known-bad Bash commands before they run; the table is `hooks/rules.ts`, one rule per shell trap
- Auto mode, or a mode not yet seen: the fix is handed back as a deny with the exact command to send, never rewritten in place
- `[scratch-rm]`: an rm of only scratchpad or temp paths runs as written, with one note naming `owner.name` and `checks.scratch-rm.rule`
- Config, all optional: `owner.name`, `browser.macApp` (bare `open <page>` on the Mac; unset: off), `checks.<rule id>.rule`
- Options: `disabledRules` (rule names or note tags never to apply; default none), `rewriteInPlace` (off: always hand the fix back; default on), `warnTwoRepoCommit` (the `[two-repo-commit]` note; default on), `fire_log` (default on)
- Rules: `zsh-include-glob`, `zsh-equals-word`, `zsh-query-string`, `zsh-split-command-var`, `mac-python3`, `mac-tailscale-app`, `bsd-sed-inplace`, `gitbash-clip-utf8`, `mac-open-browser`, `sed-range-comma`; setup rewrites `inline-shell-var`, `unroll-for-loop`; notes `two-repo-commit`, `setup-prefix`, `scratch-rm`
- A command that deletes, pushes, kills or forces, in any tool (`docker push`, `gh repo delete`, `kubectl delete`), is never rewritten
- A setup rewrite runs only when it means the same thing. A variable or loop stays as written when the shell or a program may read the name (a name already exported, `HOME`, `IFS`), when nothing in the command shows its use, when escaped or quoted text that is run or expanded later reads it (`` echo `echo \$S` ``, `unset 'a[$S]'`), when it is set after `&&` and used past the end of that chain (`test && S=x; ls $S`), when it is set in a background job and used after its `&` (`S=x && a $S & b $S`), when the next step reads the exit status it sets (`a; S=x; echo $? $S`), when the command runs `source`, `eval`, `trap`, `set` or `declare`, or when no shell could be probed for the exported names
- Every fix logs one fire (`allow` in place, `block` handed back), every note one `warn`, through `hooks/shared/fires.ts`
- Test: `claude plugin validate --strict core/mods/command-fixes`, `claude plugin test core/mods/command-fixes`

## Setup

```bash
claude plugin install command-fixes@pmind
```
