import { expect, test } from 'claude-code/testing'
import { expand, openRunner, parse, resolve, under, unwrap } from '../shell'

// The shell reader: words, assigns, redirects, groups, here-docs and input redirect targets
// as `inputs`.

test('splits on ; && || | & and newlines, with the operators around each command', () => {
  const s = parse('cd /x && git add a.md; git commit -m "a b" -- a.md | cat\nls &')
  expect(s.map(c => c.words)).toEqual([['cd', '/x'], ['git', 'add', 'a.md'], ['git', 'commit', '-m', 'a b', '--', 'a.md'], ['cat'], ['ls']])
  expect(s[1]!.before).toEqual(['&&'])
  expect(s[2]!.after).toEqual(['|'])
})

test('assignments, output redirects and quotes', () => {
  const [c] = parse(`FOO=1 BAR='x y' echo "hi there" > out.txt 2>>err.log`)
  expect(c!.assigns).toEqual({ FOO: '1', BAR: 'x y' })
  expect(c!.words).toEqual(['echo', 'hi there'])
  expect(c!.redirects).toEqual(['out.txt', 'err.log'])
})

test('subshells and $( ) groups', () => {
  const s = parse('echo $(git rev-parse HEAD) (cd a && rm b)')
  const rm = s.find(c => c.words[0] === 'rm')!
  expect(rm.group).not.toBe('')
  const git = s.find(c => c.words[0] === 'git')!
  expect(git.group).not.toBe('')
  // The substitution is a word of echo, and the reader of `before` sees `$(`, not `(`.
  expect(s.find(c => c.words[0] === 'echo')!.words).toEqual(['echo', '$(git rev-parse HEAD)'])
  expect(git.before).toEqual(['$('])
  expect(s.map(c => c.sub)).toEqual([true, false, false, false])
  expect(rm.group).not.toBe(git.group)
})

test('here-doc bodies are never read as commands', () => {
  const s = parse("cat > f.md <<'EOF'\nrm -rf /\nEOF\necho done")
  expect(s.map(c => c.words[0])).toEqual(['cat', 'echo'])
  expect(s[0]!.redirects).toEqual(['f.md'])
})

test('input redirects: `< file` and `<> file` are inputs; here-strings, descriptors and <( ) are not', () => {
  expect(parse('wc -l < notes.md')[0]!.inputs).toEqual(['notes.md'])
  expect(parse('wc -l < notes.md')[0]!.words).toEqual(['wc', '-l'])
  expect(parse('cat <> rw.txt')[0]!.inputs).toEqual(['rw.txt'])
  expect(parse('grep x <<< "a b"')[0]!.inputs).toEqual([])
  expect(parse('grep x <<< "a b"')[0]!.words).toEqual(['grep', 'x'])
  expect(parse('read line <&3')[0]!.inputs).toEqual([])
  expect(parse('diff <(ls a) b').some(c => c.inputs.length > 0)).toBe(false)
})

test('never throws on odd input', () => {
  for (const odd of ['"unclosed', "it's", ')))', '$(', '<<', '\\', '']) expect(() => parse(odd)).not.toThrow()
})

test('unwrap takes off wrappers, keywords and xargs flags', () => {
  expect(unwrap(['sudo', '-E', 'rm', 'f'])).toEqual(['rm', 'f'])
  expect(unwrap(['env', 'A=1', 'git', 'push'])).toEqual(['git', 'push'])
  expect(unwrap(['then', 'git', 'push'])).toEqual(['git', 'push'])
  expect(unwrap(['xargs', '-I', '{}', 'rm', '{}'])).toEqual(['rm', '{}'])
})

test('paths: ~ and $HOME expand, .. folds, under is case-blind', () => {
  expect(expand('~/a', '/h')).toBe('/h/a')
  expect(expand('${HOME}/a', '/h')).toBe('/h/a')
  expect(resolve('../b/./c', '/x/y', '/h')).toBe('/x/b/c')
  expect(resolve('C:\\Work\\a', null, '/h')).toBe('C:/Work/a')
  expect(resolve('$X/a', '/x', '/h')).toBe(null)
  expect(resolve('rel', null, '/h')).toBe(null)
  expect(under('/Work/Brain/notes', ['/work/brain/'])).toBe(true)
  expect(under('/work/brainx', ['/work/brain'])).toBe(false)
  expect(under(null, ['/'])).toBe(false)
})

// Comments, arithmetic, wrappers with flag values, and folders per subshell.

test('a comment is skipped to the end of its line, so a quote in it hides nothing', () => {
  const words = (c: string) => parse(c).map(s => s.words).filter(w => w.length)
  expect(words("# don't lose the branch\ngit push --force origin main")).toEqual([['git', 'push', '--force', 'origin', 'main']])
  expect(words('ls # it\'s "here\nrm x')).toEqual([['ls'], ['rm', 'x']])
  expect(words("ls;# it's\nrm x")).toEqual([['ls'], ['rm', 'x']])
  expect(words('echo `# note` hi')).toEqual([['echo', '`# note`', 'hi']])
  // Not a comment: a # inside a word or in quotes.
  expect(words('git log a#b "# c" $#')).toEqual([['git', 'log', 'a#b', '# c', '$#']])
})

test('a command goes on after a substitution in it, whose commands come just before it', () => {
  const s = parse('cd a && git push $(git remote; pwd) `date` <(ls) --force || exit')
  expect(s.map(c => c.words)).toEqual([['cd', 'a'], ['git', 'remote'], ['pwd'], ['date'], ['ls'], ['git', 'push', '$(git remote; pwd)', '`date`', '<(ls)', '--force'], ['exit']])
  const push = s[5]!
  expect([push.group, push.before, push.after]).toEqual(['', ['&&'], ['||']])
  expect(s[0]!.after).toEqual(['&&'])
  expect(s.slice(1, 5).map(c => c.group)).toEqual(['1', '1', '2', '3'])
  expect(parse('x=$(rm a) y')[1]!.assigns).toEqual({ x: '$(rm a)' })
  expect(parse('tee > >(cat) < <(ls)').at(-1)).toMatchObject({ words: ['tee'], redirects: [], inputs: [] })
})

test('subs: the substitutions that run inside double quotes, not the ones that are text', () => {
  const subs = (c: string) => parse(c).flatMap(s => s.subs)
  expect(subs('echo "a $(rm x) `ls`"')).toEqual(['rm x', 'ls'])
  expect(subs('echo \'$(rm x)\' "\\$(rm x) \\`ls\\`"')).toEqual([])
  expect(subs('echo "$(echo "a ) b" "$(ls)")" c')).toEqual(['echo "a ) b" "$(ls)"'])
  expect(subs('git commit -m "$(cat <<\'EOF\'\nit\'s 1) `rm x`\nEOF\n)"')).toEqual(["cat <<'EOF'\nit's 1) `rm x`\nEOF\n"])
})

test('here-doc delimiters: a backslash, quotes around a part, and <<-', () => {
  for (const d of ['\\EOF', 'E"O"F', "'EOF'", '-EOF', '- \\EOF'])
    expect(parse(`cat <<${d}\nrm x\n\tEOF\nls`).map(c => c.words[0])).toEqual(['cat', 'ls'])
})

test('a here-doc body with a bare delimiter: its substitutions run, before the command it feeds', () => {
  const words = (c: string) => parse(c).map(s => s.words.join(' '))
  expect(words('cat <<EOF\n$(rm a) `rm b` \'$(rm c)\' "$(rm d)" # $(rm e)\nEOF\nls')).toEqual(['rm a', 'rm b', 'rm c', 'rm d', 'rm e', 'cat', 'ls'])
  expect(words('cat <<-EOF\n\t$(rm a)\n\tEOF\nls')).toEqual(['rm a', 'cat', 'ls'])
  expect(words('cat <<EOF\n${N:-$(rm a)}\nEOF')).toEqual(['rm a', 'cat'])
  expect(words('{ cat; } <<EOF\n$(rm a)\nEOF\nls')).toEqual(['cat', 'rm a', 'ls'])
  // Escaped ones are text; two backslashes are one backslash.
  expect(words('cat <<EOF\n\\$(rm a) \\`rm b\\` \\\\$(rm c)\nEOF\nls')).toEqual(['rm c', 'cat', 'ls'])
  // A backslash newline joins two lines, the delimiter's too.
  expect(words('cat <<EOF\nx\\\nEOF\n$\\\n(rm a) it\'s\nEOF\nls')).toEqual(['rm a', 'cat', 'ls'])
  // Any quote or backslash in the delimiter keeps the body as text.
  for (const d of ["'EOF'", '"EOF"', '\\EOF', 'E"O"F', "-'EOF'"]) expect(words(`cat <<${d}\n$(rm a) \`rm b\`\nEOF\nls`)).toEqual(['cat', 'ls'])
  expect(words("cat <<A - <<'B'\n$(rm a)\nA\n$(rm b)\nB\nls")).toEqual(['rm a', 'cat -', 'ls'])
  // The commands sit in a group of their own, in the folder the here-doc's command is in.
  const s = parse('(cd x; cat <<EOF && cd y\n$(rm a)\nEOF\n)')
  expect(s.map(c => [c.words[0], c.group, c.sub])).toEqual([['cd', '1', false], ['rm', '1.2', true], ['cat', '1', false], ['cd', '1', false]])
  for (const odd of ['cat <<EOF\n$(', 'cat <<EOF\n`', 'cat <<EOF\n\\', 'cat <<EOF', '<<EOF\n$(a)']) expect(() => parse(odd)).not.toThrow()
})

test('a here-doc or here-string a shell reads as its script: the body is commands, just before the shell', () => {
  const words = (c: string) => parse(c).map(s => s.words.join(' '))
  const doc = (line: string, delim = "'EOF'") => words(`${line.replace('<<', `<<${delim}`)}\nrm a\nEOF\nls`)
  // Quoted and bare delimiters, options, a full path, runners.
  for (const d of ["'EOF'", 'EOF', '\\EOF', '"EOF"', "-'EOF'"]) expect(doc('bash <<', d)).toEqual(['rm a', 'bash', 'ls'])
  for (const sh of ['sh', 'zsh', 'dash', 'ksh', '/bin/bash', '"C:/Git/bin/bash.exe"', 'bash -s', 'bash -s a b', 'bash -ex', 'bash -euo pipefail', 'bash -o pipefail -s x', 'bash +e -O extglob', 'bash --norc --rcfile f', 'bash -', 'bash --', 'bash -s -- a', 'bash /dev/stdin a', 'source /dev/stdin', 'sudo -u me bash -s', 'env A=1 timeout 5 sh', 'exec bash', 'if bash', 'A=1 bash'])
    expect([sh, doc(`${sh} <<`)[0]]).toEqual([sh, 'rm a'])
  expect(doc('bash 0<<')[0]).toBe('rm a')
  expect(doc('bash << && echo b')).toEqual(['rm a', 'bash', 'echo b', 'ls'])
  // Through a pipe, a filter, and a group.
  expect(doc('cat << | bash')).toEqual(['cat', 'rm a', 'bash', 'ls'])
  expect(doc('cat - << | tee log | sed s/x/y/ | sudo bash -s')).toEqual(['cat -', 'tee log', 'sed s/x/y/', 'rm a', 'sudo bash -s', 'ls'])
  expect(words("cat <<'EOF' |\nrm a\nEOF\nbash")).toEqual(['cat', 'rm a', 'bash'])
  expect(words("(cat <<'EOF'\nrm a\nEOF\n) | bash")).toEqual(['cat', 'rm a', 'bash'])
  expect(doc('cat << | (cd x && bash)')).toEqual(['cat', 'cd x', 'rm a', 'bash', 'ls'])
  expect(doc('{ cd x; bash; } << && echo b')).toEqual(['cd x', 'rm a', 'bash', 'echo b', 'ls'])
  // Here-strings.
  for (const c of ["bash <<< 'rm a'", 'bash -s <<<"rm a"', "cat <<< 'rm a' | sh"]) expect([c, words(c).includes('rm a')]).toEqual([c, true])
  // Not the script: a script file, -c, no-exec, another descriptor, xargs, no shell at all.
  for (const c of ['bash x.sh <<', 'bash -e x.sh <<', 'bash - x.sh <<', "bash -c 'echo' <<", "bash -ec 'echo' <<", 'bash -n <<', 'bash -o noexec <<', 'bash --version <<', 'bash 3<<', 'echo x | xargs bash <<', 'cat <<', 'cat > x.sh <<', 'cat << | bash x.sh', 'cat << | cat x.sh | bash', 'cat << | wc -l', 'cat <<; echo x | bash', 'git commit -F - <<', 'python - <<', 'ssh host bash -s <<', 'echo bash <<'])
    expect([c, doc(c).includes('rm a')]).toEqual([c, false])
  for (const c of ["cat <<< 'rm a'", "bash x.sh <<< 'rm a'", "bash -c 'cat' <<< 'rm a'"]) expect([c, words(c).includes('rm a')]).toEqual([c, false])
  // A bare delimiter: the outer shell runs $( ) first, once; an escaped one runs in the inner shell.
  expect(words('bash <<EOF\necho $(rm a) \\$(rm b) \\"\nEOF')).toEqual(['rm a', 'rm b', 'echo $() $(rm b) "', 'bash'])
  // One script in another, and the commands' own group, forked from the shell's.
  expect(words("bash <<'A'\nsh <<'B'\nrm a\nB\nA")).toEqual(['rm a', 'sh', 'bash'])
  const s = parse("(cd x; bash <<'EOF'\nrm a\nEOF\n)")
  expect(s.map(c => [c.words[0], c.group, c.sub])).toEqual([['cd', '1', false], ['rm', '1.2', true], ['bash', '1', false]])
  for (const odd of ['bash <<', 'bash <<EOF', 'bash <<<', '} <<EOF\nx\nEOF', '| bash <<EOF\n$(', 'cat <<EOF |\nx\nEOF']) expect(() => parse(odd)).not.toThrow()
})

test('a shift or a comparison in arithmetic is no here-doc and no redirect', () => {
  const s = parse('x=$((1<<4))\ngit push --force')
  expect(s.at(-1)!.words).toEqual(['git', 'push', '--force'])
  const t = parse('(( n = 8 >> 1, n > 2 ))\nrm x')
  expect(t.at(-1)!.words).toEqual(['rm', 'x'])
  expect(t.flatMap(c => c.redirects)).toEqual([])
  // A here-doc in two nested subshells is still one.
  expect(parse('( (cat <<EOF\nrm -rf /\nEOF\n) )\nls').map(c => c.words[0])).toEqual(['cat', 'ls'])
})

test('unwrap takes off timeout with its flags and duration, and the values of sudo, env and nice flags', () => {
  expect(unwrap(['timeout', '60', 'git', 'push'])).toEqual(['git', 'push'])
  expect(unwrap(['timeout', '-k', '5', '--signal=KILL', '2m', 'make'])).toEqual(['make'])
  expect(unwrap(['sudo', '-u', 'me', 'rm', '-rf', 'x'])).toEqual(['rm', '-rf', 'x'])
  expect(unwrap(['sudo', '-n', '--user', 'me', 'rm', 'x'])).toEqual(['rm', 'x'])
  expect(unwrap(['env', '-u', 'HOME', 'A=1', 'git', 'push'])).toEqual(['git', 'push'])
  expect(unwrap(['nice', '-n', '10', 'make'])).toEqual(['make'])
  expect(unwrap(['nice', '-10', 'make'])).toEqual(['make'])
  expect(unwrap(['xargs', '-0n', '1', 'rm'])).toEqual(['rm'])
  expect(unwrap(['flock', '-w', '5', '/tmp/l', 'nice', 'rm', 'x'])).toEqual(['rm', 'x'])
  // One that hands its command to a shell, or runs several, stays: openRunner reads those.
  expect(unwrap(['sudo', 'watch', 'rm x'])).toEqual(['watch', 'rm x'])
  expect(openRunner(['watch', '-n', '5', 'rm', 'x'])!.texts).toEqual(['rm x'])
  expect(openRunner(['find', 'a', 'b', '-exec', 'rm', '{}', ';'])!.commands).toEqual([['rm', 'a'], ['rm', 'b']])
  expect(unwrap(['constructor', 'x'])).toEqual(['constructor', 'x'])
})
