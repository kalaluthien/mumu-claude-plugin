#!/usr/bin/env bun
// Render a manager's task pane from the board in a nodes file at body widths 30, 40, 60, 88 and 120, through stand-ins for `claude-code` and the JSX
// runtime, and check it line for line against `route-event.py rows` laid out for that width less the fold mark: each line fits the body, and each row shows
// its mark, whole title and each worker's whole name, with what that worker does now, or `unassigned`. A press on a task
// with parts folds them and no other away, and a second press brings them back; a read is planned after one that worked: `same`, else `differ: <the first difference>`, exit 1.
// With `--styled`, once that holds, it prints instead each colored piece of the last draw, one per line, as `color:<name> <text>`.
// With `--stale`, the lister's stated row shape is one higher than its own, as a lister newer than the pane module states it, and it prints the drawn lines.
// A lister that exits non-zero, or runs past 20 s, ends the run, exit 1, since the pane would retry its read for good; so does one that lists no row to compare.
// With no argument, it checks deep-task-nodes.json beside it, whose rows at 120 columns must also be the ones written here, and prints `PASS` when that is `same` (`ok known-rows`),
// the same file drawn `--stale` shows the one line naming `/reload-plugins` and no row (`ok newer-lister`), a run on a failing lister fails each of those so (`ok failed-lister`), a hung lister is
// ended with every process under it and one printing `[]` fails, even while a child it left holds its output open (`ok lister-gaps`), and no hook file
// exports a function expression that takes `$`, else `FAIL <file or case>: <the failed run's error output, on one line>` for each, exit 1.
// TEAMWORK_REPLAY_LISTER names a lister to run in place of `route-event.py rows`, as the broken ones are, which leaves their cases out.
// usage: bun teamwork/hooks/fixtures/replay-task-pane.ts [<nodes-file> [--styled | --stale]]
import { drawPane, handlers, on, store } from './stand-in-modules.ts'
import { closeSync, existsSync, mkdtempSync, openSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'

const standIn = process.env.TEAMWORK_REPLAY_LISTER
// runs a command and, at the limit, kills it with every process under it, since a kill of a lister's `uv` launcher alone leaves its Python running;
// the command stays in the replay's process group, so a signal to that group reaches it
const BOUNDED = 'my $limit = shift; my $child = fork // die; if (!$child) { exec @ARGV; die "$!\\n" } ' +
  '$SIG{ALRM} = sub { my %under; for (`ps -A -o ppid=,pid=`) { my ($up, $pid) = split; push @{$under{$up}}, $pid } ' +
  'my @tree = ($child); for (my $at = 0; $at < @tree; $at++) { push @tree, @{$under{$tree[$at]} // []} } ' +
  'kill "KILL", @tree; warn "ran past $limit s\\n"; exit 124 }; alarm $limit; waitpid $child, 0; exit($? >> 8 || $? && 1)'
const SECONDS = 20  // a lister's call takes a few seconds at most

// a run of this replay, its cause being its error output, else the last line printed, on one line
const replay = (args: string[], env: Record<string, string> = {}, timeout?: number) => {
  const run = Bun.spawnSync(['bun', import.meta.path, ...args], { env: { ...process.env, ...env }, timeout })
  const out = run.stdout.toString().trim()
  return { ok: run.exitCode === 0, out, cause: (run.stderr.toString().trim() || out.split('\n').pop()!).replace(/\s*\n\s*/g, ' ') }
}

if (process.argv.length === 2) {
  const failed: string[] = []
  const fail = (name: string, cause: string) => failed.push(`${name}: ${cause}`)
  // a child run fails on its exit, and on output other than the expected where one is given
  const judge = (name: string, args: string[], expected?: (out: string) => boolean) => {
    const run = replay(args)
    if (!run.ok || expected?.(run.out) === false) fail(name, run.cause)
    else console.log(`ok ${name}`)
  }
  judge('known-rows', [`${import.meta.dir}/deep-task-nodes.json`, '--known'])
  judge('newer-lister', [`${import.meta.dir}/deep-task-nodes.json`, '--stale'],
    out => out === 'This pane is older than the board it reads: run /reload-plugins to draw it.')
  if (!standIn) {
    const broken = mkdtempSync(`${tmpdir()}/task-pane-broken-`)
    writeFileSync(`${broken}/lister`, '#!/bin/sh\necho boom >&2\nexit 3\n', { mode: 0o755 })
    // the whole run carries each failed run's error on its `FAIL` line, of which the repository check shows the first 200 characters
    const run = replay([], { TEAMWORK_REPLAY_LISTER: `${broken}/lister` })
    const named = ['known-rows', 'newer-lister']
      .every(name => run.out.split('\n').some(line => line.startsWith(`FAIL ${name}: error: `) && line.includes('rows probe --json --pane exited 3: boom')))
    if (!run.ok && named) console.log('ok failed-lister')
    else fail('failed-lister', run.out.replace(/\n/g, ' '))
    // a lister that hangs with a grandchild in a session of its own, and one that answers every call with nothing and leaves a child holding its output
    writeFileSync(`${broken}/hung`, `#!/bin/sh\n(perl -MPOSIX -e 'setsid; exec "sleep", "600"' &\necho $! > '${broken}/hung.pid'\nwait) &\nwait\n`, { mode: 0o755 })
    writeFileSync(`${broken}/empty`, `#!/bin/sh\nsleep 600 &\necho $! >> '${broken}/empty.pid'\necho '[]'\n`, { mode: 0o755 })
    const nodesFile = `${import.meta.dir}/deep-task-nodes.json`
    const hung = replay([nodesFile], { TEAMWORK_REPLAY_LISTER: `${broken}/hung` }, 40000)
    const ended = (pid: string) => { try { process.kill(Number(pid), 'SIGKILL'); return false } catch { return true } }
    const left = !ended(readFileSync(`${broken}/hung.pid`, 'utf8'))
    const empty = replay([nodesFile], { TEAMWORK_REPLAY_LISTER: `${broken}/empty` }, 40000)
    readFileSync(`${broken}/empty.pid`, 'utf8').trim().split('\n').forEach(ended)
    rmSync(broken, { recursive: true, force: true })
    const gaps = [
      ...(!hung.ok && hung.cause.includes('rows probe --json --pane exited 124: ran past 20 s') ? [] : [`a hung lister: ${hung.cause}`]),
      ...(left ? ["a hung lister's child outlived the run"] : []),
      ...(!empty.ok && empty.out === 'differ: width 30: the lister lists no row' ? [] : [`a lister printing []: ${empty.cause}`]),
    ]
    if (gaps.length) fail('lister-gaps', gaps.join('; '))
    else console.log('ok lister-gaps')
  }
  // a stricter Claude Code follows `$` past an import only into a function declaration, and refuses to load the mod otherwise
  for (const file of new Bun.Glob('*.ts{,x}').scanSync(`${import.meta.dir}/..`))
    for (const [, name] of readFileSync(`${import.meta.dir}/../${file}`, 'utf8').matchAll(/export const (\w+)\s*=\s*(?:async\s+)?(?:function\s*\w*\s*)?(?:\([^)]*\$[\s:,)][^)]*\)|\$\s*=>)/g)) fail(file, `exports ${name}, taking $, as a function expression`)
  console.log([...failed.map(file => `FAIL ${file}`), failed.length ? 'FAIL' : 'PASS'].join('\n'))
  process.exit(failed.length ? 1 : 0)
}
// the rows of deep-task-nodes.json at 120 columns: every state, a worker in each status and one gone, a task held while it waits, and more waits than a row names
const KNOWN = `! 1 asks you  ● 2 held  ⊘ 4 waits  ○ 3 free
! #17 Note a root with no sections                                        unassigned
● #10 Let the owner steer the team from one pane                          pane-worker working ▾
├ ● #11 Define the task graph and its two links                           graph-worker idle ▾
│ └ ⊘ #12 Write the link sync script that reads Definition of done lines  unassigned ▾
│   └ ⊘ #13 Refuse a cycle before any link is written                     unassigned  ← #14 ▾
│     └ ○ #14 Probe GitHub's dependency API for cycle refusal             unassigned ▾
│       └ ○ #15 Record the probe's raw responses as fixtures              unassigned
└ ⊘ #16 Draw the graph in the tasks pane at narrow widths                 pane-worker working  ← #12 #13 #14 +1
○ #18 Say why a task waits                                                gone-worker gone
⊘ #19 Keep a long title readable when the pane wraps it                   unassigned  ← #15`
const nodes = process.argv[2]
if (nodes.startsWith('-')) {
  console.error('usage: bun teamwork/hooks/fixtures/replay-task-pane.ts [<nodes-file> [--styled | --stale]]')
  process.exit(2)
}
const lister = standIn ?? `${import.meta.dir}/../route-event.py`
// the lister keeps a recorded holder only while herdr lists it, so it runs with a home of its own and the fake herdr listing every holder the nodes record but `gone-worker`, never this machine's sessions
const work = mkdtempSync(`${tmpdir()}/task-pane-`)
process.on('exit', () => rmSync(work, { recursive: true, force: true }))
const holders = [...new Set((JSON.parse(readFileSync(nodes, 'utf8')) as { comments: { nodes: { fields?: { holders?: string[] } }[] } }[])
  .flatMap(node => node.comments.nodes.flatMap(comment => comment.fields?.holders ?? [])))].filter(name => name !== 'gone-worker')
const STATUSES = ['working', 'done', 'blocked', 'idle']
const agents = holders.map((name, k) => ({ name, pane_id: `w1:p${k + 2}`, tab_id: `w1:t${k + 2}`, workspace_id: 'w1', agent: 'claude', agent_status: STATUSES[k % STATUSES.length], interactive_ready: true }))
writeFileSync(`${work}/herdr.json`, JSON.stringify({ n: 20, agents, tabs: agents.map(agent => ({ tab_id: agent.tab_id, workspace_id: 'w1', label: agent.name })) }))
const env = { ...Object.fromEntries(Object.entries(process.env).filter(([key]) => !/^(HERDR_|CLAUDE|TEAMWORK_|GH_|GIT_)/.test(key))), HOME: work, CLAUDE_CONFIG_DIR: `${work}/.claude`,
  PATH: `${import.meta.dir}/../../skills/kick-off/fixtures/fake-herdr:${process.env.PATH}`, TEAMWORK_FAKE_HERDR_STATE: `${work}/herdr.json`,
  TEAMWORK_FAKE_HERDR_REFUSED: `${work}/refused.log`, PYTHONDONTWRITEBYTECODE: '1' }
// a repository of its own too: the lister settles the store of the repository it runs in, which must never be this checkout's
const repository = `${work}/repository`
Bun.spawnSync(['git', 'init', '-q', repository], { env })
// the lister writes to files, since a pipe would hold the replay while any process the lister left keeps it open
const listed = (...args: string[]) => {
  const [out, err] = [`${work}/listed.out`, `${work}/listed.err`]
  const [outFile, errFile] = [openSync(out, 'w'), openSync(err, 'w')]
  const run = Bun.spawnSync(['perl', '-e', BOUNDED, String(SECONDS), lister, ...(standIn ? [] : ['rows']), '--nodes', nodes, ...args], { cwd: repository, env, stdout: outFile, stderr: errFile })
  closeSync(outFile)
  closeSync(errFile)
  if (run.exitCode !== 0) throw new Error(`rows ${args.join(' ')} exited ${run.exitCode}: ${readFileSync(err, 'utf8')}`)
  return readFileSync(out, 'utf8')
}

type Node = { type?: string; props?: { children?: unknown; color?: string; onPress?: () => void } }
const text = (node: unknown): string =>
  node == null || typeof node === 'boolean' ? '' : typeof node === 'string' || typeof node === 'number' ? String(node)
    : Array.isArray(node) ? node.map(text).join('') : text((node as Node).props?.children)
const children = (node: unknown): unknown[] => [(node as Node).props?.children].flat(Infinity).filter(child => child != null && typeof child !== 'boolean')

let reads = 0
let again: (() => void) | undefined  // the read the pane plans after one that worked
const $ = {
  plugin: { root: '/plugin' },
  session: { id: async () => 'probe-session' },
  ui: { open: async () => undefined, close: async () => undefined, panes: async () => [],
        resolve: () => ({ Box: 'Box', Text: 'Text', Button: 'Button' }) },
  tool: { register: async () => undefined },
  clock: { after: (ms: number, tick: () => void) => {
    // the pane waits a minute or more only to retry a failed read
    if (ms >= 60000) { console.error(`error: ${store.get('failure')}`); process.exit(1) }
    if (ms > 1000) { again = tick; return { cancel: () => { again = undefined } } }
    const timer = setTimeout(tick, ms)
    return { cancel: () => clearTimeout(timer) }
  } },
  process: {
    run: async (argv: string[]) => {
      if (argv[0] === 'git') return { exitCode: 0, stdout: '' }  // the start folder holds no board
      if (argv[0].endsWith('use-session.py')) return { exitCode: 0, stdout: 'probe-manager\n' }
      reads++
      const stdout = listed(...argv.slice(2))  // after the verb `rows`
      if (!process.argv.includes('--stale')) return { exitCode: 0, stdout, stderr: '' }
      const pane = JSON.parse(stdout)
      return { exitCode: 0, stdout: JSON.stringify({ ...pane, shape: pane.shape + 1 }), stderr: '' }
    },
    spawn: () => (async function* () { yield { text: 'changed' }; await new Promise(() => undefined) })(),  // a waiter never ends, since an end is drawn as a fault and started again
  },
}
const draw = (props: object) => drawPane($, props)
// a read's atoms change just after its run returns, so the render waits a little past it
const settle = async (count: number) => { while (reads < count) await new Promise(done => setTimeout(done, 5)); await new Promise(done => setTimeout(done, 50)) }

const { register } = await import('../draw-task-pane.tsx')
register(on as any)
await handlers['session.start']($, { cwd: '/repo' }, async () => ({}))
await settle(1)
type Row = { number: number; ancestors: number[]; parts: boolean; lines: [string, string][][] }
const nodesOf = (node: unknown, type: string): Node[] => node == null || typeof node !== 'object' ? [] : Array.isArray(node) ? node.flatMap(child => nodesOf(child, type))
  : [...((node as Node).type === type ? [node as Node] : []), ...nodesOf((node as Node).props?.children, type)]
const lines = (pane: unknown) => children(pane).flatMap(child => (child as Node).type === 'Box' ? children(child).map(text) : [text(child)])
const differ = (what: string) => { console.log(`differ: ${what}`); process.exit(1) }
const FOLD = 2  // the pane's ` ▾` or ` ▸` at a row's first line's end
const flat = (line: [string, string][]) => line.map(([piece]) => piece).join('')
const stale = process.argv.includes('--stale')
const tasks = JSON.parse(readFileSync(nodes, 'utf8')) as { number: number; title: string; comments: { nodes: { fields?: { holders?: string[] } }[] } }[]
let lastPane: unknown
for (const width of stale ? [] : [30, 40, 60, 88, 120]) {
  const laid = String(width - FOLD)
  const { rows, counts } = JSON.parse(listed('--json', '--pane', '--width', laid)) as { rows?: Row[]; counts: Row['lines'] }
  if (!rows?.length) differ(`width ${width}: the lister lists no row`)
  // the first draw at a new width reads the board again for it, and the draw after that read shows the rows
  const before = reads
  await drawPane($, { bodyColumns: width })
  await settle(before + 1)
  const pane = lastPane = await drawPane($, { bodyColumns: width })
  const wanted = (folded?: number) => [...counts.map(flat), ...rows!.filter(row => folded === undefined || !row.ancestors.includes(folded))
    .flatMap(row => row.lines.map((line, k) => flat(line) + (k || !row.parts ? '' : row.number === folded ? ' ▸' : ' ▾')))]
  const same = (drawn: string[], expected: string[], when: string) => {
    const at = Array.from({ length: Math.max(drawn.length, expected.length) }, (_, k) => k).find(k => drawn[k] !== expected[k])
    if (at !== undefined) differ(`width ${width}${when}, line ${at + 1}: drew ${JSON.stringify(drawn[at])}, listed ${JSON.stringify(expected[at])}`)
  }
  same(lines(pane), wanted(), '')
  const wide = lines(pane).find(line => Bun.stringWidth(line) > width)
  if (wide !== undefined) differ(`width ${width}: a line is wider than the body: ${JSON.stringify(wide)}`)
  for (const row of rows!) {
    const task = tasks.find(node => node.number === row.number)!
    const said = row.lines.map(line => line.filter(([, kind]) => kind !== 'guide').map(([piece]) => piece).join('')).join(' ').replace(/\s+/g, ' ')
    const holders = task.comments.nodes.flatMap(comment => comment.fields?.holders ? [comment.fields.holders] : []).at(-1) ?? []
    const known = holders.map(name => name === 'owner' ? name : `${name} ${{ done: 'idle' }[agents.find(agent => agent.name === name)?.agent_status ?? 'gone'] ?? agents.find(agent => agent.name === name)?.agent_status ?? 'gone'}`)
    const missing = [`#${task.number} ${task.title}`, ...(known.length ? known : ['unassigned'])].find(piece => !said.includes(piece))
    if (missing !== undefined) differ(`width ${width}: #${row.number} lacks ${JSON.stringify(missing)}: ${JSON.stringify(said)}`)
  }
  const uncolored = nodesOf(pane, 'Text').find(piece => /^\S+-worker$/.test(text(piece)) && piece.props!.color !== 'cyan')
  if (uncolored) differ(`width ${width}: ${text(uncolored)} is not in the workers' own color`)
  const folding = rows!.filter(row => row.parts)
  if (nodesOf(pane, 'Button').length !== folding.length) differ(`width ${width}: ${nodesOf(pane, 'Button').length} rows fold, ${folding.length} have parts`)
  for (const [k, row] of folding.entries()) {
    nodesOf(pane, 'Button')[k].props!.onPress!()
    await Bun.sleep(0)
    const folded = await drawPane($, { bodyColumns: width })
    same(lines(folded), wanted(row.number), ` with #${row.number} folded`)
    nodesOf(folded, 'Button')[k].props!.onPress!()
    await Bun.sleep(0)
    same(lines(await drawPane($, { bodyColumns: width })), wanted(), ` with #${row.number} unfolded again`)
  }
}
if (!stale) {
  // a worker's turn starts and ends with no board change, so the pane reads again unasked
  const before = reads
  again?.()
  await Bun.sleep(0)
  if (reads === before) differ('no read is planned after one that worked')
}
if (stale) {
  await drawPane($, { bodyColumns: 88 })
  await settle(reads)
  console.log(lines(await drawPane($, { bodyColumns: 88 })).join('\n'))
} else if (process.argv[3] === '--styled') nodesOf(lastPane, 'Text').filter(piece => piece.props?.color).forEach(piece => console.log(`color:${piece.props!.color} ${text(piece).trim()}`))
else if (existsSync(`${work}/refused.log`)) differ(`the fake herdr refused ${readFileSync(`${work}/refused.log`, 'utf8').trim()}`)
else if (process.argv[3] === '--known' && lines(lastPane).join('\n') !== KNOWN) differ(`the rows are not the ones written here:\n${lines(lastPane).join('\n')}`)
else console.log('same')
process.exit(0)
