import { expect } from 'claude-code/testing'
import { FIXTURE, test } from '../fixture'
import { useConfig } from '../../hooks/data'
import { gitShared } from '../../hooks/rule-locks/hard-blocks'
import { eachIn, engBash, gitHistory, historyBash, sharedRepoDiscard, stageAll, type Ctx } from '../../hooks/rule-locks/locks'
import { toBash } from '../../hooks/rule-locks/powershell'

useConfig(FIXTURE)

// How the git hard blocks read shell text: what runs is blocked, what is only text passes. The
// commands are only read here, never run.

const X: Ctx = { home: '/Users/user', cwd: '/tmp/x', engRoots: [], read: async () => '', exists: async () => false }

// The kinds of block, by the words gitHistory answers with.
const KINDS: [string, RegExp][] = [
  ['push-delete', /^git push (deleting|.*(--delete|--prune|-d\b))/],
  ['force-push', /^git push /],
  ['reset-hard', /^git reset --hard/],
  ['branch-force-delete', /^git branch /],
  ['clean-force', /^git clean /],
  ['history-rewrite', /^git filter-/],
  ['reflog-expire', /^git reflog /],
  ['gc-prune', /^git gc /],
  ['prune', /^git prune/],
  ['stash-drop', /^git stash /],
  ['discard-all', /^git (checkout|restore) /],
]
/** Every kind of block a command hits, in order. */
function kinds(command: string): string[] {
  const out: string[] = []
  eachIn(command, X, w => {
    const what = /(^|\/)git(\.exe)?$/i.test(w[0] ?? '') ? gitHistory(w.slice(1)) : undefined
    const kind = what && KINDS.find(k => k[1].test(what))?.[0]
    if (kind && !out.includes(kind)) out.push(kind)
    return undefined
  })
  return out
}

const commit = (body: string, end = '\nEOF\n)"') => 'git commit -m "$(cat <<\'EOF\'\n' + body + end
type Case = [name: string, command: string, kinds: string[]]
const run = (shell: string, cases: Case[], read: (c: string) => string) => {
  for (const [name, command, want] of cases)
    test(`${shell} ${name}`, () => {
      expect(kinds(read(command))).toEqual(want)
      expect(historyBash(read(command), X, 'git') !== undefined).toBe(want.length > 0)
    })
}

const BASH: Case[] = [
  ['comment: an apostrophe does not hide the next line', "# Don't keep the local changes\ngit reset --hard", ['reset-hard']],
  ['comment: after a command', "echo a # it's\ngit push -f", ['force-push']],
  ['comment: after a subshell', "(echo a)# don't\ngit reset --hard", ['reset-hard']],
  ['comment: text in it is not a command', 'git status # then; git reset --hard', []],
  ['comment: a flag in it is not a flag', 'git push origin main # not --force', []],
  ['control: # inside a word or quotes is no comment', 'echo a#b "# c" $(date)#; git reset --hard', ['reset-hard']],
  ['control: # glued to backticks or to <( ) is no comment', 'echo `date`#; git reset --hard; cat <(ls)#; git push -f', ['reset-hard', 'force-push']],
  ['quotes: backticks in single quotes are text', "git commit -m 'docs: `git push --force` is blocked now'", []],
  ['quotes: escaped backticks are text', 'git commit -m "docs: \\`git push --force\\` is blocked"', []],
  ['quotes: $( ) in single quotes is text', "echo 'run $(git push -f)'", []],
  ['control: $( ) in double quotes runs', 'echo "$(git stash clear)"', ['stash-drop']],
  ['control: backticks in double quotes run', 'echo "`git stash clear`"', ['stash-drop']],
  ['control: single quotes given to bash -c run', "bash -c 'echo $(git stash clear)'", ['stash-drop']],
  ['control: deeply nested $( ) runs', 'echo "$(echo "$(echo "$(echo "$(git reset --hard)")")")"', ['reset-hard']],
  ['control: a $( ) in an assignment runs', 'x="$(git reset --hard)"; y=$(git clean -f)', ['reset-hard', 'clean-force']],
  ["quotes: an escaped apostrophe in $'...'", "echo $'it\\'s'; git reset --hard", ['reset-hard']],
  ['here-doc commit: an unbalanced ) is text', commit('Fix :) and block `git push --force`\n1) block `git reset --hard`'), []],
  ['here-doc commit: a quoted phrase is text', commit('Block "force push" by default\n\n`git push --force` is now denied.'), []],
  ['here-doc commit: a push chained after a quoted phrase', commit('Fix the "don\'t care" case') + ' && git push --force', ['force-push']],
  ['control: a push chained after EOF)', commit("it's", '\nEOF)"') + ' && git push --force', ['force-push']],
  ['here-doc: a backslash-quoted delimiter ends', 'cat <<\\EOF > a.txt\nhi\nEOF\ngit reset --hard', ['reset-hard']],
  ['here-doc: the body of a backslash-quoted one is text', 'cat <<\\EOF > a.txt\ngit reset --hard\nEOF', []],
  ['here-doc: $( ) and backticks in a bare one run', 'cat <<EOF > a.txt\n$(git reset --hard)\n`git push -f`\nEOF', ['reset-hard', 'force-push']],
  ['here-doc: the same with <<-, quotes in the body and a commit', "git commit -F - <<-EOF\n\tit's '$(git reset --hard)'\n\tEOF", ['reset-hard']],
  ['here-doc: a bare one inside "$( )"', 'git commit -m "$(cat <<EOF\nBlock `git push --force`\nEOF\n)"', ['force-push']],
  ['here-doc: escaped ones are text', 'cat <<EOF > a.txt\n\\$(git reset --hard) \\`git push -f\\`\nEOF', []],
  ['here-doc: a quoted delimiter keeps them as text', 'cat <<\'EOF\'\n$(git reset --hard)\nEOF\ncat <<"EOF"\n`git push -f`\nEOF\ncat <<\\EOF\n$(git clean -f)\nEOF', []],
  ['here-doc commit: a git command in plain words, bare delimiter', "git commit -F - -- a.md <<EOF\nBlock git reset --hard and git push --force; don't :)\nEOF", []],
  ['here-doc commit: the same inside "$( )"', 'git commit -m "$(cat <<EOF\nBlock git reset --hard :)\nEOF\n)" -- a.md', []],
  ['here-doc: a harmless $( ) in a bare one', 'cat <<EOF\n$(git status) git reset --hard\nEOF', []],
  ['here-doc fed to a shell: it runs', "bash <<'EOF'\ngit reset --hard\nEOF\nsudo /bin/sh -eu -s x <<EOF\ngit push -f\nEOF", ['reset-hard', 'force-push']],
  ['here-doc piped to a shell', "cat <<'EOF' | bash\ngit reset --hard\nEOF", ['reset-hard']],
  ['here-string fed to a shell', 'bash <<< "git reset --hard"', ['reset-hard']],
  ['here-doc fed to a shell inside "$( )" and bash -c', 'echo "$(bash <<\'EOF\'\ngit reset --hard\nEOF\n)"; bash -c "sh <<< \'git push -f\'"', ['reset-hard', 'force-push']],
  ['control: a harmless script on stdin', "bash <<'EOF'\ngit status\necho 'git reset --hard'\nEOF", []],
  ['control: a here-doc that is input data', "bash x.sh <<'EOF'\ngit reset --hard\nEOF\nbash -c 'cat' <<'EOF'\ngit reset --hard\nEOF\npython - <<'EOF'\ngit reset --hard\nEOF\ncat > x.sh <<'EOF'\ngit reset --hard\nEOF\ngit commit -F - <<'EOF'\ngit reset --hard\nEOF", []],
  ['arithmetic: $((1<<2)) is no here-doc', 'echo $((1<<2))\ngit reset --hard', ['reset-hard']],
  ['arithmetic: ((x = 1 << 2)) is no here-doc', '((x = 1 << 2))\ngit reset --hard', ['reset-hard']],
  ['arithmetic: a shift in "$( )"', 'echo "$(echo $((1<<2))\n)"\ngit reset --hard', ['reset-hard']],
  ['substitution: a flag after $( )', 'git push origin $(git branch --show-current) --force', ['force-push']],
  ['substitution: a flag after backticks', 'git push origin `git branch --show-current` --force', ['force-push']],
  ['substitution: reset', 'git reset $(git rev-parse HEAD~1) --hard', ['reset-hard']],
  ['substitution: clean', 'git clean $(pwd) -fd', ['clean-force']],
  ['substitution: branch', 'git branch $(echo old) -D', ['branch-force-delete']],
  ['substitution: push delete', 'git push $(git remote) --delete old', ['push-delete']],
  ['substitution: a refspec', 'git push $(git remote) +main', ['force-push']],
  ['substitution: checkout', 'git checkout $(git merge-base a b) -- .', ['discard-all']],
  ['substitution: stash', 'git -C $(pwd) stash clear', ['stash-drop']],
  ['substitution: gc', 'git -C $(pwd) gc --prune=now', ['gc-prune']],
  ['substitution: prune', 'git -C $(pwd) prune', ['prune']],
  ['substitution: reflog', 'git -C $(pwd) reflog expire --all', ['reflog-expire']],
  ['substitution: history rewrite', 'git -C $(pwd) filter-branch HEAD', ['history-rewrite']],
  ['control: a push with $( ) and no force', 'git push origin $(git branch --show-current)', []],
  ['control: a flag of another command', 'echo $(git status) --force', []],
  ['substitution: words after it in an echo are text', 'echo $(date) git reset --hard', []],
  ['control: a git inside an unquoted $( )', 'echo $(git stash clear) x; out=$(git reset --hard)', ['stash-drop', 'reset-hard']],
  ['control: a git inside <( )', 'cat <(git stash clear) x; read a < <(git reset --hard)', ['stash-drop', 'reset-hard']],
  ['control: a $( ) joined to a flag or to an action', 'git push -f$(true); git stash clear$(true)', ['force-push', 'stash-drop']],
  ['control: a $( ) in a refspec is no deletion', 'git push origin $(git branch --show-current):refs/heads/x', []],
  ['case in "$( )": a git command in it', 'echo "$(case x in x) echo "hi"; git reset --hard;; esac)"', ['reset-hard']],
  ['case in $( ): a flag after it', 'git push origin $(case x in (a|b) echo a;; *) echo b;; esac) --force', ['force-push']],
  ['case: a command after one in "$( )"', 'echo "$(case x in x) echo "it\'s";; esac)"; git reset --hard', ['reset-hard']],
  ['control: a harmless case', 'echo "$(case x in x) git status;; esac)" --force', []],
  ['control: case as a plain word', 'echo "$(echo case a)"; git reset --hard', ['reset-hard']],
  ['wrapper: sudo -u', 'sudo -u deploy git reset --hard', ['reset-hard']],
  ['wrapper: sudo --user', 'sudo -n --user deploy git push -f', ['force-push']],
  ['wrapper: nice -n', 'nice -n 10 git clean -fd', ['clean-force']],
  ['wrapper: env -u', 'env -u FOO A=b git push -f', ['force-push']],
  ['wrapper: xargs short flags together', 'ls | xargs -0n 1 git push -f', ['force-push']],
  ['wrapper: xargs long flags', 'ls | xargs --max-args 1 git push -f; ls | xargs --max-procs=2 git reset --hard', ['force-push', 'reset-hard']],
  ['control: a value joined to its option', 'sudo -uroot git reset --hard; nice -10 git clean -f', ['reset-hard', 'clean-force']],
  ['control: a harmless git behind a wrapper', 'sudo -u deploy git status && nice -n 10 git gc; ls | xargs -0n 1 git add', []],
  ['control: wrappers with a $( ) value', 'env $(cat .env) git push -f; sudo -u $(whoami) git reset --hard; timeout $(cat t) git clean -f', ['force-push', 'reset-hard', 'clean-force']],
  ['control: an empty $( ) joined to git', '$(true)git reset --hard; $(true) git push -f', ['reset-hard', 'force-push']],
  ['runner: flock', 'flock f git push --force; flock -w 5 /tmp/l git reset --hard; flock -n 9', ['force-push', 'reset-hard']],
  ['runner: flock -c', "flock /tmp/l -c 'git push -f'", ['force-push']],
  ['runner: find -exec', 'find . -exec git reset --hard \\;', ['reset-hard']],
  ['runner: find -execdir with +', "find . -name '.git' -execdir git clean -fd {} +", ['clean-force']],
  ['runner: find -ok, and a second action', "find . -exec echo {} ';' -ok git stash clear ';'", ['stash-drop']],
  ['runner: find -exec sh -c', "find . -type d -exec sh -c 'cd {} && git reset --hard' \\;", ['reset-hard']],
  ['runner: fd -x', 'fd -H .git -x git push -f', ['force-push']],
  ['runner: parallel', "parallel -j 4 git -C {} push --force ::: a b; parallel ::: 'git reset --hard' 'git clean -f'", ['force-push', 'reset-hard', 'clean-force']],
  ['runner: parallel, the flag among its arguments', 'parallel git push origin ::: --force', ['force-push']],
  ['runner: watch', "watch -n 5 git push -f; watch 'git status; git reset --hard'", ['force-push', 'reset-hard']],
  ['runner: setsid, chronic, unbuffer', 'setsid -w git push -f; chronic git reset --hard; unbuffer git clean -f', ['force-push', 'reset-hard', 'clean-force']],
  ['runner: stdbuf', 'stdbuf -oL git push -f; stdbuf -o L git reset --hard', ['force-push', 'reset-hard']],
  ['runner: script', "script -qc 'git push -f' /dev/null; script -q /dev/null git reset --hard", ['force-push', 'reset-hard']],
  ['runner: su and runuser', "su - me -c 'git push -f'; su --command='git reset --hard' me; runuser -u me -- git clean -f", ['force-push', 'reset-hard', 'clean-force']],
  ['runner: busybox', "busybox sh -c 'git push -f'; busybox timeout 5 git reset --hard", ['force-push', 'reset-hard']],
  ['runner: doas, ionice, taskset, strace, winpty', 'doas -u me git push -f; ionice -c 3 git reset --hard; taskset -c 0 git clean -f; strace -o t git stash clear; winpty git prune', ['force-push', 'reset-hard', 'clean-force', 'stash-drop', 'prune']],
  ['runner: by its path, and one in another', '/usr/bin/flock f sudo -u me /usr/bin/setsid git push -f', ['force-push']],
  ['runner: more than eight in a row', 'nice '.repeat(12) + 'git push -f', ['force-push']],
  ['runner: env -S and trap', "env -S 'git push -f'; trap 'git reset --hard' EXIT", ['force-push', 'reset-hard']],
  ['runner: git itself', "git submodule foreach --recursive git reset --hard; git submodule foreach 'git clean -fd'; git rebase -x 'git push -f' main; git bisect run git stash clear", ['reset-hard', 'clean-force', 'force-push', 'stash-drop']],
  ['runner: cmd and pwsh', 'cmd /c git reset --hard; pwsh -Command "git push -f"', ['reset-hard', 'force-push']],
  ['control: quoted text after a runner is text', 'flock f grep "git push --force" a; flock f grep -c "git push --force" a; watch echo git push --force; setsid echo "git reset --hard"', []],
  ['control: find -exec grep and echo', 'find . -exec grep "git push --force" {} \\;; find . -name x -exec echo git reset --hard \\;', []],
  ['control: find with no action', 'find . -name "git push --force"; grep -r "git push --force" .; echo "find . -exec git reset --hard"', []],
  ['control: a harmless git behind each', "flock f git push; find . -exec git status \\;; parallel git fetch ::: a b; watch git status; script -c 'git log' f; su me -c 'git diff'; git submodule foreach git status; git rebase -x 'npm test' main", []],
  ['control: a file named like a runner', 'cat watch flock; ls script git', []],
  ['git by its path', '/usr/bin/git reset --hard; "/c/Program Files/Git/cmd/git.exe" push -f', ['reset-hard', 'force-push']],
  ['comment: a # after a space, past a $( )', 'echo $(date) # git reset --hard; git push -f', []],
]
const PS: Case[] = [
  ['comment: an apostrophe does not hide the next line', "# Don't keep the local changes\ngit reset --hard", ['reset-hard']],
  ['comment: a block comment', "<# don't #> git reset --hard", ['reset-hard']],
  ['comment: text in it is not a command', 'git status # then; git reset --hard', []],
  ['comment: PowerShell starts one right after a )', 'echo $(date)#; git reset --hard', []],
  ['control: # inside a word is no comment', 'echo a#b a<#c; git reset --hard', ['reset-hard']],
  ['substitution: a flag after $( )', 'git push origin $(git branch --show-current) --force', ['force-push']],
  ['substitution: a flag after ( )', 'git push origin (git branch --show-current) --force', ['force-push']],
  ['control: ( ) and no force', 'git push origin (git branch --show-current)', []],
  ['control: a flag of another command', 'echo (git status) --force', []],
  ['control: a git in a condition', 'if (git reset --hard) {git status}', ['reset-hard']],
  ['quotes: backticks in single quotes are text', "git commit -m 'docs: `git push --force` is blocked'", []],
  ['quotes: $( ) in single quotes is text', "echo '$(git reset --hard)'", []],
  ['control: $( ) in double quotes runs', 'echo "$(git reset --hard)"', ['reset-hard']],
  ['quotes: a backtick-escaped quote', 'Write-Host "5`" pipe"; git reset --hard', ['reset-hard']],
  ['quotes: a doubled quote', 'Write-Host "a""b"; git reset --hard', ['reset-hard']],
  ['call operator: a quoted path with spaces', '& "C:\\Program Files\\Git\\cmd\\git.exe" reset --hard', ['reset-hard']],
  ['call operator: the same with no space after &', "&'C:\\Program Files\\Git\\cmd\\git.exe' reset --hard", ['reset-hard']],
  ['call operator: a harmless git by that path', "& 'C:\\Program Files\\Git\\cmd\\git.exe' status", []],
  ['runner: Invoke-Expression and Start-Process', "iex 'git push --force'; Start-Process git -ArgumentList 'reset','--hard' -Wait", ['force-push', 'reset-hard']],
  ['control: Invoke-Expression of a harmless git', "iex 'git status'; Start-Process git -ArgumentList 'log'", []],
  ['line continuation (LF)', 'git push origin main `\n  --force', ['force-push']],
  ['line continuation (CRLF)', 'git push origin main `\r\n  --force', ['force-push']],
  ['control: a plain newline still separates', 'git push origin main\necho --force', []],
  ["here-string: an apostrophe in @' '@", "git commit -m @'\nDon't cache tokens\n'@\ngit push --force", ['force-push']],
  ['here-string: quotes in @" "@', 'git commit -m @"\nDon\'t "cache\n"@\ngit push --force', ['force-push']],
  ['here-string: its text is no command', "git commit -m @'\nBlock `git push --force`\ngit reset --hard\n'@", []],
  ['control: $( ) in @" "@ runs', 'echo @"\n$(git reset --hard)\n"@', ['reset-hard']],
  ['assignment: $r =', '$r = git push --force 2>&1', ['force-push']],
  ['assignment: $null =', '$null = git reset --hard', ['reset-hard']],
  ['assignment: $env: and a property', '$env:R = git reset --hard; $o.x += git push -f', ['reset-hard', 'force-push']],
  ['assignment: typed, chained, in parens', '([string]$a = $b=git reset --hard)', ['reset-hard']],
  ['assignment: a string is text', '$r = "git push --force"', []],
  ['assignment: a harmless git', '$r = git status', []],
  ['background: an assignment after &', 'git status & $r = git reset --hard', ['reset-hard']],
  ['control: a stray backtick at the start', '` git reset --hard', ['reset-hard']],
  ['control: a stray backtick at the end', 'git reset --hard` ', ['reset-hard']],
  ['block: no space after {', 'if ($?) {git reset --hard}', ['reset-hard']],
  ['block: no space before it either', 'if ($?){git status}else{git reset --hard}', ['reset-hard']],
  ['control: a harmless block', 'if ($?) {git status}', []],
]
run('Bash', BASH, c => c)
run('PowerShell', PS, toBash)

// The git-discard and shared-tree checks read the same text, in the brain's own folder.
const BRAIN = '/Users/user/Projects/team-brain'
const discards = async (command: string) => {
  const x = { ...X, cwd: BRAIN }
  return [gitShared(command, x) !== undefined, (await sharedRepoDiscard(command, x)) !== undefined, stageAll(command, x) !== undefined]
}
test('git-discard, stage-all and the shared trees: what runs is caught, what is text is not', async () => {
  expect(await discards("git commit -m 'docs: `git stash` and $(git add -A)' -- a.md")).toEqual([false, false, false])
  expect(await discards('git commit -m $(date) -- a.md')).toEqual([false, false, false])
  expect(await discards('echo $(date) git reset --hard')).toEqual([false, false, false])
  expect(await discards('git add $(pwd) -A')).toEqual([true, false, true])
  expect(await discards('git reset $(git rev-parse HEAD) --hard')).toEqual([true, true, false])
  expect(await discards(commit('the "don\'t care" case').replace(/$/, ' -- a.md && git reset --hard'))).toEqual([true, true, false])
  expect(await discards("'C:/Program Files/Git/cmd/git.exe' reset --hard")).toEqual([true, true, false])
  expect(await discards(toBash('$null = git stash'))).toEqual([true, true, false])
  expect(await discards(toBash("git commit -m @'\nDon't run git stash\n'@ -- a.md"))).toEqual([false, false, false])
  // Behind a runner, in the folder find searches.
  expect(await discards('flock /tmp/l git stash')).toEqual([true, true, false])
  expect(gitShared(`find ${BRAIN} -exec git -C {} stash \\;`, X)).toBeDefined()
  expect(gitShared('find /tmp/y -exec git -C {} stash \\;', X)).toBeUndefined()
  // Paths that may turn out empty name none.
  expect((await discards('git commit -m x $(true)'))[0]).toBe(true)
})

test('deletes and read-only repos behind a runner', () => {
  const RO = '/Users/user/Projects/acme-app'
  const x = { ...X, cwd: '/tmp/x', engRoots: [RO] }
  expect(engBash(`flock /tmp/l git -C ${RO} commit -m x`, x)).toBeDefined()
  expect(engBash(`watch 'cd ${RO} && git pull'`, x)).toBeDefined()
  expect(engBash(`flock /tmp/l git -C ${RO} status; find ${RO} -exec grep x {} \\;`, x)).toBeUndefined()
  // From inside the repo, a find elsewhere deletes nothing in it.
  expect(engBash('find /tmp/y -exec rm {} \\;', { ...x, cwd: RO })).toBeUndefined()
  expect(historyBash('find notes -exec rm -rf {} \\;', { ...X, cwd: BRAIN }, 'rm')).toBeDefined()
  expect(historyBash('find /tmp/y -exec rm -rf {} \\;', { ...X, cwd: BRAIN }, 'rm')).toBeUndefined()
})
