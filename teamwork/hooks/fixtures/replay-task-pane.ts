#!/usr/bin/env bun
// Render a manager's task pane from the board in a nodes file at body widths 24 to 120, through stand-ins for `claude-code` and the JSX runtime and through
// `route-event.py rows`: in each tab, all of it opened, each line fits the body and each open task stands with its whole title and each worker's whole name; no resize or
// tab press reads the board, and a read is planned after one that worked: `same`, else `differ: <the first difference>`, exit 1.
// With `--styled`, once that holds, it prints instead each colored piece of both tabs as first drawn, one per line, as `color:<name> <text>`.
// With `--stale`, the lister's stated row shape is one higher than its own, as a lister newer than the pane module states it, and it prints the drawn lines.
// With `--parked` in place of the file, it draws a board with parked tasks and checks that both tabs show each on a line of its own, with no press to show or open it.
// With `--choices` in place of the file, it draws choices the team made alone, open and looked back on, and checks their lines, their press, when each leaves, and a board with no open task, and that the lister gives those a scratch board holds, printing each miss.
// With `--odd` in place of the file, it draws a small board per unhappy case, such as a gone worker, an unread session list or a read that moves a task under a press, and prints each miss.
// With `--forecast` in place of the file, it draws the Goals tab with a line of the week and where each goal stands as the lister gives it, wide and narrow, with an unread week and a goal nothing is told of, printing each miss.
// A lister that exits non-zero, or runs past 20 s, ends the run, exit 1, since the pane would retry its read for good; so does one that lists no task.
// With no argument, it checks deep-task-nodes.json beside it, whose text rows must be the ones written here, and prints `PASS` when all of these hold: that is `same` (`ok known-rows`),
// the same file drawn `--stale` shows the one line naming `/reload-plugins` and no task (`ok newer-lister`), `--odd`, `--parked`, `--choices` and `--forecast` miss nothing (`ok odd-boards`, `ok parked-shown`, `ok choices-shown`, `ok forecast-shown`), a run on a failing lister fails the
// known rows so (`ok failed-lister`), a hung lister is ended with every process under it and one printing `[]` fails, even while a child it left holds its output open (`ok lister-gaps`), and no
// hook file exports a function expression that takes `$`, else `FAIL <file or case>: <the failed run's error output, on one line>` for each, exit 1.
// TEAMWORK_REPLAY_LISTER names a lister to run in place of `route-event.py rows`, as the broken ones are, which leaves their cases and the odd boards out.
// usage: bun teamwork/hooks/fixtures/replay-task-pane.ts [--odd | --parked | --choices | --forecast | <nodes-file> [--styled | --stale]]
import { drawPane, handlers, on, store } from './stand-in-modules.ts'
import { closeSync, existsSync, mkdirSync, mkdtempSync, openSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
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
const replay = async (args: string[], env: Record<string, string> = {}, timeout?: number) => {
  const run = Bun.spawn(['bun', import.meta.path, ...args], { env: { ...process.env, ...env }, timeout, stdout: 'pipe', stderr: 'pipe' })
  const [said, failed] = await Promise.all([new Response(run.stdout).text(), new Response(run.stderr).text()])
  await run.exited
  const out = said.trim()
  return { ok: run.exitCode === 0, out, cause: (failed.trim() || out.split('\n').pop()!).replace(/\s*\n\s*/g, ' ') }
}

if (process.argv.length === 2) {
  const failed: string[] = []
  const fail = (name: string, cause: string) => failed.push(`${name}: ${cause}`)
  // a child run fails on its exit, and on output other than the expected where one is given
  const judge = async (name: string, args: string[], expected?: (out: string) => boolean) => {
    const run = await replay(args)
    if (!run.ok || expected?.(run.out) === false) fail(name, run.cause)
    else console.log(`ok ${name}`)
  }
  const judgeBroken = async () => {
    const broken = mkdtempSync(`${tmpdir()}/task-pane-broken-`)
    writeFileSync(`${broken}/lister`, '#!/bin/sh\necho boom >&2\nexit 3\n', { mode: 0o755 })
    // a lister that hangs with a grandchild in a session of its own, and one that answers every call with nothing and leaves a child holding its output
    writeFileSync(`${broken}/hung`, `#!/bin/sh\n(perl -MPOSIX -e 'setsid; exec "sleep", "600"' &\necho $! > '${broken}/hung.pid'\nwait) &\nwait\n`, { mode: 0o755 })
    writeFileSync(`${broken}/empty`, `#!/bin/sh\nsleep 600 &\necho $! >> '${broken}/empty.pid'\necho '[]'\n`, { mode: 0o755 })
    const nodesFile = `${import.meta.dir}/deep-task-nodes.json`
    const [run, hung, empty] = await Promise.all([replay([], { TEAMWORK_REPLAY_LISTER: `${broken}/lister` }),
      ...['hung', 'empty'].map(name => replay([nodesFile], { TEAMWORK_REPLAY_LISTER: `${broken}/${name}` }, 40000))])
    // the whole run carries each failed run's error on its `FAIL` line, of which the repository check shows the first 200 characters
    const named = ['known-rows', 'newer-lister']
      .every(name => run.out.split('\n').some(line => line.startsWith(`FAIL ${name}: error: `) && line.includes('rows probe --json exited 3: boom')))
    if (!run.ok && named) console.log('ok failed-lister')
    else fail('failed-lister', run.out.replace(/\n/g, ' '))
    const alive = (pid: string) => { try { process.kill(Number(pid), 0); return true } catch { return false } }
    const ended = (pid: string) => { try { process.kill(Number(pid), 'SIGKILL'); return false } catch { return true } }
    const child = readFileSync(`${broken}/hung.pid`, 'utf8')
    // asked without ending it, for 2 s, since one just killed takes longer to leave on a busy machine
    for (let asked = 0; asked < 40 && alive(child); asked++) await Bun.sleep(50)
    const left = !ended(child)
    readFileSync(`${broken}/empty.pid`, 'utf8').trim().split('\n').forEach(ended)
    rmSync(broken, { recursive: true, force: true })
    const gaps = [
      ...(!hung.ok && hung.cause.includes('rows probe --json exited 124: ran past 20 s') ? [] : [`a hung lister: ${hung.cause}`]),
      ...(left ? ["a hung lister's child outlived the run"] : []),
      ...(!empty.ok && empty.out === 'differ: the lister lists no task' ? [] : [`a lister printing []: ${empty.cause}`]),
    ]
    if (gaps.length) fail('lister-gaps', gaps.join('; '))
    else console.log('ok lister-gaps')
  }
  const runs = [judge('known-rows', [`${import.meta.dir}/deep-task-nodes.json`, '--known']),
    judge('newer-lister', [`${import.meta.dir}/deep-task-nodes.json`, '--stale'], out => out === 'This pane is older than the board it reads: run /reload-plugins to draw it.')]
  if (!standIn) runs.push(judge('odd-boards', ['--odd']), judge('parked-shown', ['--parked']), judge('choices-shown', ['--choices']), judge('forecast-shown', ['--forecast']), judgeBroken())
  await Promise.all(runs)
  // a stricter Claude Code follows `$` past an import only into a function declaration, and refuses to load the mod otherwise
  for (const file of new Bun.Glob('*.ts{,x}').scanSync(`${import.meta.dir}/..`))
    for (const [, name] of readFileSync(`${import.meta.dir}/../${file}`, 'utf8').matchAll(/export const (\w+)\s*=\s*(?:async\s+)?(?:function\s*\w*\s*)?(?:\([^)]*\$[\s:,)][^)]*\)|\$\s*=>)/g)) fail(file, `exports ${name}, taking $, as a function expression`)
  console.log([...failed.map(file => `FAIL ${file}`), failed.length ? 'FAIL' : 'PASS'].join('\n'))
  process.exit(failed.length ? 1 : 0)
}
// the rows of deep-task-nodes.json as text: every state, a worker in each status and one gone, a task held while it waits, and more waits than a row names
const KNOWN = `! #17 Note a root with no sections                                        unassigned
● #10 Let the owner steer the team from one pane                          pane-worker working
├ ● #11 Define the task graph and its two links                           graph-worker idle
│ └ ⊘ #12 Write the link sync script that reads Definition of done lines  unassigned
│   └ ⊘ #13 Refuse a cycle before any link is written                     unassigned  ← #14
│     └ ○ #14 Probe GitHub's dependency API for cycle refusal             unassigned
│       └ ○ #15 Record the probe's raw responses as fixtures              unassigned
└ ⊘ #16 Draw the graph in the tasks pane at narrow widths                 pane-worker working  ← #12 #13 #14 +1
○ #18 Say why a task waits                                                gone-worker gone
⊘ #19 Keep a long title readable when the pane wraps it                   unassigned  ← #15`
const parked = process.argv[2] === '--parked'
const choosing = process.argv[2] === '--choices'
const likely = process.argv[2] === '--forecast'
const odd = parked || choosing || likely || process.argv[2] === '--odd'
let nodes = odd ? '' : process.argv[2]
if (nodes.startsWith('-')) {
  console.error('usage: bun teamwork/hooks/fixtures/replay-task-pane.ts [--odd | --parked | --choices | --forecast | <nodes-file> [--styled | --stale]]')
  process.exit(2)
}
const lister = standIn ?? `${import.meta.dir}/../route-event.py`
// the lister keeps a recorded holder only while herdr lists it, so it runs with a home of its own and the fake herdr listing every holder the nodes record but `gone-worker`, never this machine's sessions
const work = mkdtempSync(`${tmpdir()}/task-pane-`)
process.on('exit', () => rmSync(work, { recursive: true, force: true }))
type Node = { number: number; title: string; body: string; state?: string; depends?: number[]; comments: { nodes: { kind: string; line: string; text: string; ref: string; url: string; author: string; created: string; fields: object }[] } }
const heldBy = (node: Node) => node.comments.nodes.flatMap(comment => (comment.fields as { holders?: string[] })?.holders ? [(comment.fields as { holders: string[] }).holders] : []).at(-1) ?? []
const STATUSES = ['working', 'done', 'blocked', 'idle']
let statuses: Record<string, string> = {}  // what herdr says each live session does
const listSessions = (found: Record<string, string>) => {
  statuses = found
  const agents = Object.entries(found).map(([name, agent_status], k) => ({ name, pane_id: `w1:p${k + 2}`, tab_id: `w1:t${k + 2}`, workspace_id: 'w1', agent: 'claude', agent_status, interactive_ready: true }))
  writeFileSync(`${work}/herdr.json`, JSON.stringify({ n: 20, agents, tabs: agents.map(agent => ({ tab_id: agent.tab_id, workspace_id: 'w1', label: agent.name })) }))
}
const tasks = odd ? [] : JSON.parse(readFileSync(nodes, 'utf8')) as Node[]
listSessions(Object.fromEntries([...new Set(tasks.flatMap(heldBy))].filter(name => name !== 'gone-worker').map((name, k) => [name, STATUSES[k % STATUSES.length]])))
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

type Drawn = { type?: string; key?: string; props?: { children?: unknown; color?: string; columnGap?: number; flexDirection?: string; onPress?: () => void } }
const text = (node: unknown): string =>
  node == null || typeof node === 'boolean' ? '' : typeof node === 'string' || typeof node === 'number' ? String(node)
    : Array.isArray(node) ? node.map(text).join('') : text((node as Drawn).props?.children)
const children = (node: unknown): unknown[] => [(node as Drawn).props?.children].flat(Infinity).filter(child => child != null && typeof child !== 'boolean')

let reads = 0
const opened: object[] = []
let failing = ''  // what the board read says as it fails
let told = {}  // what the lister says of the week and the goals, which it tells only of a real board
let again: (() => void) | undefined  // the read the pane plans after one that worked
const $ = {
  plugin: { root: '/plugin' },
  session: { id: async () => 'probe-session' },
  ui: { open: async (asked: object) => void opened.push(asked), close: async () => undefined, panes: async () => [],
        resolve: () => ({ Box: 'Box', Text: 'Text', Button: 'Button' }) },
  tool: { register: async () => undefined },
  clock: { after: (ms: number, tick: () => void) => {
    // the pane waits a minute or more only to retry a failed read
    if (ms >= 60000 && !odd) { console.error(`error: ${store.get('failure')}`); process.exit(1) }
    if (ms > 1000) { again = tick; return { cancel: () => { again = undefined } } }
    const timer = setTimeout(tick, ms)
    return { cancel: () => clearTimeout(timer) }
  } },
  process: {
    run: async (argv: string[]) => {
      if (argv[0] === 'git') return { exitCode: 0, stdout: '' }  // the start folder holds no board
      if (argv[1] === 'name') return { exitCode: 0, stdout: 'probe-manager\n' }
      reads++
      if (odd && failing) return { exitCode: 1, stdout: '', stderr: failing }
      const stdout = listed(...argv.slice(2))  // after the verb `rows`
      if (likely) return { exitCode: 0, stdout: JSON.stringify({ ...JSON.parse(stdout), ...told }), stderr: '' }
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

const nodesOf = (node: unknown, type: string): Drawn[] => node == null || typeof node !== 'object' ? [] : Array.isArray(node) ? node.flatMap(child => nodesOf(child, type))
  : [...((node as Drawn).type === type ? [node as Drawn] : []), ...nodesOf((node as Drawn).props?.children, type)]
const lines = (node: unknown): string[] => (node as Drawn).type !== 'Box' ? [text(node)] : (node as Drawn).props!.flexDirection === 'column' ? children(node).flatMap(lines)
  : [children(node).map(text).join(' '.repeat((node as Drawn).props!.columnGap ?? 0))]
const differ = (what: string) => { console.log(`differ: ${what}`); process.exit(1) }
const { register, session } = await import('../draw-task-pane.tsx')
register(on as any)
const press = async (pane: unknown, key: string) => {
  const found = nodesOf(pane, 'Button').find(button => button.key === key)
  if (!found) return false
  found.props!.onPress!()
  await Bun.sleep(0)
  return true
}
const glued = (said: string[]) => said.join('').replace(/\s+/g, '')  // wrapping moves only blanks

if (odd) {
  const missed: string[] = []
  const board = (...found: Node[]) => writeFileSync(nodes = `${work}/odd.json`, JSON.stringify(found))
  const task = (number: number, title: string, more: { by?: string[]; on?: number[]; parts?: number[]; asks?: string; state?: string } = {}): Node => ({
    number, title, state: more.state ?? 'open', depends: more.on ?? [], body: `## Goal\n\nx\n\n## Definition of done\n\n${(more.parts ?? []).map((part, k) => `${k + 1}. [task] #${part} x\n`).join('')}`,
    comments: { nodes: [...(more.by ? [{ kind: 'event', line: 'x', fields: { holders: more.by } }] : []), ...(more.asks ? [{ kind: 'question', line: more.asks, fields: { asks: 'owner' } }] : [])]
      .map((comment, k) => ({ text: '', author: 'o', created: '2026-11-01T00:00:00Z', ref: `${number}#comment-${k + 1}`, url: `u/${number}#comment-${k + 1}`, ...comment })) } })
  const read = async () => { const before = reads; again!(); await settle(before + 1) }
  const show = async (width = 60, isFocused = false) => drawPane($, { bodyColumns: width, isFocused })
  const seen = async (width = 60) => lines(await show(width))
  const expect = (name: string, ok: boolean, said: string[]) => { if (!ok) missed.push(`${name}: ${said.join(' / ')}`) }
  const under = (said: string[], head: string) => {  // the lines of a group, from its head to the next
    const at = said.findIndex(line => line.replace(/^[▸▾] /, '').startsWith(head))
    const end = said.findIndex((line, k) => k > at && /^([▸▾] )?(NEEDS YOU|DECIDED FOR YOU|WORKING|READY|WAITING|PARKED) \d/.test(line))
    return at < 0 ? [] : said.slice(at, end < 0 ? undefined : end)
  }
  const says = (said: string[], piece: string) => said.some(line => line.includes(piece))
  const fresh = () => { store.delete('marks'); store.delete('tab') }

  if (parked) {
    listSessions({ 'a-worker': 'working' })
    board(task(9, 'Root', { parts: [1, 2, 3, 4] }), task(1, 'One', { by: ['owner'], on: [3] }), task(2, 'Two', { by: ['owner'] }), task(3, 'Three', { by: ['a-worker'] }), task(4, 'Four', { on: [3] }))
    await handlers['session.start']($, { cwd: '/repo' }, async () => ({}))
    await settle(1)
    const keys = async () => nodesOf(await show(), 'Button').map(button => button.key).join()
    expect('Inbox', (await seen()).join('\n').endsWith('\n \nPARKED 2  until your word\n    #1 One\n    #2 Two') && await keys() === 'tab-inbox,tab-goals,task:3,group:waiting', await seen())
    for (const width of [18, 24]) expect(`Inbox at ${width}`, (await seen(width)).every(line => Bun.stringWidth(line) <= width) && glued(await seen(width)).includes('PARKED2untilyourword#1One#2Two'), await seen(width))
    await press(await show(), 'tab-goals')
    const goals = await seen()
    expect('Goals', goals.flatMap(line => line.match(/. #\d/) ?? []).join() === '⊘ #9,● #3,‖ #1,‖ #2' && says(goals, '▸ 1 more waiting') && await keys() === 'tab-inbox,tab-goals,goal:9,more:9', goals)
    if (missed.length) differ(missed.join(' | '))
    console.log('same')
    process.exit(0)
  }
  if (choosing) {
    const ago = (hours: number) => new Date(Date.now() - hours * 3600000).toISOString().slice(0, 19) + 'Z'
    // a task whose comments are CHOICES, each [what was decided, hours since a judge looked, what it found, hours since a decision superseded it, who made that one, what a judge found a day before]
    const chosen = (node: Node, ...choices: [string, number?, string?, number?, string?, string?][]) => {
      const add = (kind: string, line: string, created: string, fields: object) => {
        const ref = `${node.number}#comment-${node.comments.nodes.length + 1}`
        node.comments.nodes.push({ kind, line, text: '', author: 'o', created, ref, url: `u/${ref}`, fields } as any)
        return ref
      }
      choices.forEach(([decision, looked, result, replaced, by, before], k) => {
        const ref = add('decision', decision, ago(90 + node.number + k), { decision, by: 'probe-manager', undo: `go back ${k}`, wrong_if: `sign ${k}` })
        if (result) add('report', 'looked', ago(looked!), { looks_at: ref, result, found: `saw ${k}` })
        if (before) add('report', 'looked', ago(looked! + 24), { looks_at: ref, result: before, found: 'saw little' })
        if (replaced !== undefined) add('decision', 'Not so', ago(replaced), { decision: 'Not so', by: by ?? 'probe-manager', supersedes: ref })
      })
      return node
    }
    listSessions({ 'a-worker': 'working' })
    board(chosen(task(1, 'One', { asks: 'Which?' }), ['Leave the probe out']), task(2, 'Two', { by: ['a-worker'] }),
      chosen(task(3, 'Three', { state: 'completed' }), ['Keep it here', 23, 'keep'], ['Kept for long', 25, 'keep'], ['Cut the list', 50, 'correct'], ['Name it so', 50, 'report'], ['Too soon to tell', 50, 'early'],
        ['Mended now', 50, 'correct', 23], ['Mended long ago', 50, 'correct', 25], ['Undone by a word', undefined, undefined, 1], ['Undone once kept', 2, 'keep', 1], ['Confirmed though wrong', 50, 'correct', 1, 'owner'], ['Kept at the second look', 2, 'keep', undefined, undefined, 'early']))
    await handlers['session.start']($, { cwd: '/repo' }, async () => ({}))
    await settle(1)
    const rows = ['DECIDED FOR YOU 7  say "undo 1"', '  ▸ #1 Leave the probe out', '  ▸ #3 Keep it here  kept', '  ▸ #3 Cut the list  to correct', '  ▸ #3 Name it so  reported',
      '  ▸ #3 Too soon to tell  too early', '  ▸ #3 Mended now  corrected', '  ▸ #3 Kept at the second look  kept', ' ']
    let said = await seen()
    expect('a line each', under(said, 'DECIDED FOR YOU').join('\n') === rows.join('\n'), said)
    expect('after the questions', said.findIndex(line => line.startsWith('NEEDS YOU')) < said.indexOf(rows[0]) && said.indexOf(rows[0]) < said.findIndex(line => line.startsWith('WORKING')), said)
    await press(await show(), 'choice:1#comment-2')
    await press(await show(), 'choice:3#comment-1')
    said = await seen()
    expect('a press opens it', said.join('\n').includes('  ▾ #1 Leave the probe out\n      undo      go back 0\n      wrong if  sign 0\n  ▾ #3 Keep it here  kept\n      undo      go back 0\n      wrong if  sign 0\n      found     saw 0\n  ▸'), said)
    await read()
    expect('a read keeps it open', (await seen()).join('\n') === said.join('\n'), await seen())
    for (const width of [18, 24, 27, 28, 36]) {
      said = await seen(width)
      expect(`at ${width}`, said.every(line => Bun.stringWidth(line) <= width) && ['Leavetheprobeout', 'goback0', 'sign0', 'saw0', 'tocorrect'].every(piece => glued(said).includes(piece)), said)
    }
    board(chosen(task(1, 'One', { state: 'stopped' }), ['Leave the probe out']))
    await read()
    said = await seen()
    const held = Bun.spawnSync([`${import.meta.dir}/../../skills/kick-off/fixtures/replay-lone-choices.py`, '--case', 'rows'], { env: process.env, stdout: 'pipe', stderr: 'pipe' })
    expect('rows of a board', held.exitCode === 0, [`${held.stdout}${held.stderr}`.trim()])
    expect('no task open', says(said, 'DECIDED FOR YOU 1') && says(said, '#1 Leave the probe out') && !says(said, 'no open tasks') && !('choice:3#comment-1' in (store.get('marks') as object)), said)
    if (missed.length) differ(missed.join(' | '))
    console.log('same')
    process.exit(0)
  }
  if (likely) {
    listSessions({ 'a-worker': 'working', 'b-worker': 'blocked' })
    const [week, end] = ['Week 2.0% used · resets Tue 22:00 · open goals take 2.4–7.9%', '#1 in review · usually 2 h left']
    told = { week, likely: { 9: end, 3: 'being built · longer than usual', 6: 'after #3', 7: 'after #3', 10: 'parked', 11: 'parked', 12: 'being merged', 13: 'after #3' } }
    board(task(9, 'Root', { parts: [1, 2, 5] }), task(1, 'One', { by: ['a-worker'] }), task(2, 'Two', { on: [1] }), task(5, 'Five', { state: 'completed' }), task(3, 'Alone', { by: ['a-worker'] }), task(4, 'Untold'), task(6, 'Held behind', { by: ['a-worker'], on: [3] }), task(7, 'Behind', { on: [3] }),
      task(10, 'Kept', { by: ['owner'] }), task(11, 'Asking', { asks: 'Which?' }), task(12, 'Prompted', { by: ['b-worker'] }), task(13, 'Prompted behind', { by: ['b-worker'], on: [3] }))
    await handlers['session.start']($, { cwd: '/repo' }, async () => ({}))
    await settle(1)
    expect('not in the Inbox', !says(await seen(80), 'usual') && !says(await seen(80), 'Week'), await seen(80))
    await press(await show(), 'tab-goals')
    let said = await seen(100)
    const at = said.indexOf(week)
    expect('the week on top', at >= 0 && said[at + 1] === ' ' && said.findIndex(line => line.includes('#')) === at + 2, said)
    expect('at the end of the summary', said.includes(`    1 done · 1 working · 1 waiting · ${end}`) && said.includes('    being built · longer than usual') && said.filter(line => line.includes('usual')).length === 2, said)
    expect('a wait told once', said.filter(line => line.includes('after #3')).length === 2 && said[said.findIndex(line => line.includes('#6 Held behind')) + 1] === '    after #3', said)
    const below = (title: string) => said.slice(said.findIndex(line => line.includes(title)) + 1)
    expect('its row says it', ['#7 Behind', '#10 Kept', '#11 Asking'].every(title => says(said, title) && below(title)[0] === ' ' && (below(title).length < 2 || below(title)[1].includes('#'))), said)
    expect('stopped on a prompt', below('#12 Prompted')[0] === '    being merged' && below('#13 Prompted behind')[0] === '    after #3', said)
    expect('nothing told', said[said.findIndex(line => line.includes('#4 Untold')) + 1] === ' ', said)
    for (const width of [18, 24, 36, 60]) {
      said = await seen(width)
      expect(`at ${width}`, said.every(line => Bun.stringWidth(line) <= width) && [week, end].every(piece => glued(said).includes(glued([piece]))), said)
    }
    told = { week: "The week's usage cannot be read, so no share of it is shown.", likely: { 9: end } }
    await read()
    said = await seen(100)
    expect('an unread week', says(said, 'cannot be read') && says(said, `1 waiting · ${end}`) && !says(said, '%'), said)
    if (missed.length) differ(missed.join(' | '))
    console.log('same')
    process.exit(0)
  }
  let said = await seen()
  expect('not read yet', said.join() === 'No board read yet.', said)
  failing = 'boom'
  board(task(1, 'One'))
  await handlers['session.start']($, { cwd: '/repo' }, async () => ({}))
  await settle(1)
  said = await seen()
  expect('first read failed', said.length === 1 && said[0] === 'Board read failed: boom', said)
  failing = ''
  listSessions({ 'a-worker': 'working', 'b-worker': 'done' })
  board(task(1, 'One', { by: ['a-worker'] }), task(2, 'Two'))
  await read()
  said = await seen()
  expect('nothing asks', said[0].startsWith('[ Inbox ]  Goals') && said[1] === 'Nothing needs you.' && !says(said, 'NEEDS YOU') && says(said, 'WORKING 1') && says(said, 'READY 1'), said)
  failing = 'boom'
  await read()
  said = await seen()
  expect('a failed read keeps the board', /^Board read failed, so this is the board of \d\d:\d\d: boom$/.test(said[0]) && says(said, '#1 One'), said)
  failing = ''

  await press(await show(), 'tab-goals')
  const [before, opens] = [reads, opened.length]
  board(task(1, 'One', { by: ['a-worker'], asks: 'Which one?' }), task(2, 'Two'))
  await read()
  said = await seen()
  expect('a question while Goals is shown', !says(said, 'Nothing needs you') && said[0].startsWith('Inbox (1)  [ Goals ]') && opened.length === opens && reads === before + 1, said)
  await press(await show(), 'tab-inbox')
  said = await seen()
  expect('a question and a worker', said.filter(line => line.includes('#1 ')).length === 1 && says(under(said, 'NEEDS YOU 1'), '#1 Which one?') && says(under(said, 'NEEDS YOU 1'), 'One')
    && says(under(said, 'NEEDS YOU 1'), 'a-worker') && !says(said, 'WORKING'), said)

  board(task(1, 'One', { by: ['a-worker'], on: [2] }), task(2, 'Two'), task(3, 'Three', { by: ['owner'], on: [2] }))
  await read()
  said = await seen()
  expect('fits two groups', says(under(said, 'WORKING 1'), '#1 One') && !says(said, 'WAITING') && says(said, 'PARKED 1') && says(said, 'until your word'), said)

  listSessions({ 'a-worker': 'blocked', 'b-worker': 'working' })
  board(task(1, 'One', { by: ['a-worker'] }), task(2, 'Two', { by: ['b-worker'] }))
  await read()
  said = await seen()
  expect('a session stopped on a prompt', says(under(said, 'NEEDS YOU 1'), '#1 One') && says(under(said, 'NEEDS YOU 1'), 'a-worker stopped on a prompt') && says(under(said, 'WORKING 1'), '#2 Two'), said)

  listSessions({ 'b-worker': 'done' })
  board(task(1, 'One', { by: ['a-worker'] }), task(2, 'Two', { by: ['b-worker'] }), task(3, 'Three', { by: ['c-worker', 'b-worker'] }), task(4, 'Four', { by: ['b-worker'] }), task(5, 'Five', { by: ['c-worker'], on: [1] }))
  await read()
  said = await seen()
  expect('every worker gone', says(under(said, 'READY 1'), '#1 One') && says(under(said, 'READY 1'), 'a-worker gone'), said)
  expect('one worker gone', says(under(said, 'WORKING 3'), 'c-worker gone, b-worker idle'), said)
  expect('a worker idle', says(under(said, 'WORKING 3'), 'b-worker idle'), said)
  await press(await show(), 'group:waiting')
  said = await seen()
  expect('gone and waiting', says(under(said, 'WAITING 1'), '#5 Five') && says(under(said, 'WAITING 1'), 'c-worker gone · waits on #1'), said)
  fresh()

  listSessions({ 'a-worker': 'working', 'b-worker': 'done' })
  board(...[1, 2, 3, 4].map(number => task(number, `Task ${number}`, { by: [number % 2 ? 'a-worker' : 'b-worker'] })))
  await read()
  said = await seen()
  expect("a worker's tasks together", said.flatMap(line => line.match(/#\d/) ?? []).join() === '#1,#3,#2,#4', said)
  const herdr = `${work}/no-herdr`
  mkdirSync(herdr)
  writeFileSync(`${herdr}/herdr`, '#!/bin/sh\nexit 1\n', { mode: 0o755 })
  env.PATH = `${herdr}:${env.PATH}`
  await read()
  said = await seen()
  env.PATH = env.PATH.slice(herdr.length + 1)
  expect('the session list unread', says(said, 'The session list could not be read') && says(said, 'WORKING 4') && says(said, '      a-worker') && !/gone|idle/.test(said.join()), said)

  board(task(1, 'One', { by: ['owner'] }), task(2, 'Two', { on: [1] }))
  await read()
  said = await seen()
  expect('only folded groups left', says(said, '▾ WAITING 1') && says(said, '#2 Two') && says(said, 'waits on #1') && says(said, 'PARKED 1  until your word'), said)

  // a choice outlives the group's own opening and the group itself, but a group opened and folded again still opens alone
  const [idle, busy, none] = [[task(1, 'One', { by: ['owner'] }), task(2, 'Two', { on: [1] })], [task(1, 'One', { by: ['owner'] }), task(2, 'Two', { on: [1] }), task(3, 'Three')], [task(3, 'Three')]]
  const over = async (...boards: Node[][]) => { for (const found of boards) { board(...found); await read() } return seen() }
  await over(busy)
  await press(await show(), 'group:waiting')
  expect('an opened group stays open', says(await over(idle, busy), '▾ WAITING 1') && says(await over(none, busy), '▾ WAITING 1'), await seen())
  await press(await show(), 'group:waiting')
  expect('a group folded again opens alone', says(await over(busy), '▸ WAITING 1') && says(await over(idle), '▾ WAITING 1'), await seen())
  await press(await show(), 'group:waiting')
  expect('a folded group stays folded', says(await over(busy, idle), '▸ WAITING 1'), await seen())
  fresh()

  board(task(1, 'One', { state: 'completed' }))
  await read()
  said = await seen()
  expect('all closed', said.join() === 'The board has no open tasks.', said)

  listSessions({ 'a-worker': 'working' })
  listSessions({ 'a-worker': 'working', 'b-worker': 'working' })
  const order = (found: string[]) => under(found, 'WORKING').flatMap(line => line.match(/#\d/) ?? []).join()
  const trio = (asks?: string) => [task(7, 'Seven', { by: ['b-worker'], asks }), task(8, 'Eight', { by: ['a-worker'] }), task(9, 'Nine', { by: ['b-worker'] })]
  const orders = [order(await over(trio())), order(await over(trio('Which?'))), order(await over(trio().slice(1)))]
  expect('a steady order', orders.join(' ') === '#8,#7,#9 #8,#9 #8,#9', orders)
  said = await over([task(1, 'One', { by: ['b-worker'], asks: 'Which?' }), task(2, 'Two', { by: ['a-worker'], asks: 'Which?' }), task(7, 'Seven', { by: ['a-worker'] }), task(6, 'Six', { by: ['a-gone-worker', 'b-worker'] })])
  expect('only the running stand by a live worker', said.flatMap(line => line.match(/#\d/) ?? []).join() === '#1,#2,#7,#6', said)
  const marked = '✅ 📝 ⭐ 完了 한글 ✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅ ⏰⏰⏰⏰⏰⏰⏰⏰⏰⏰⏰⏰⏰ 🟢🟢🟢🟢🟢🟢🟢🟢🟢🟢'
  await over([task(1, marked)])
  for (const width of [20, 24, 31, 48]) expect(`emoji at ${width}`, (await seen(width)).every(line => Bun.stringWidth(line) <= width) && glued(await seen(width)).includes(glued([marked])), await seen(width))

  board(task(9, 'Root', { parts: [1, 2] }), task(1, 'One', { by: ['a-worker'] }), task(2, 'Two', { by: ['a-worker'] }), task(3, 'Three', { by: ['a-worker'] }))
  await read()
  await press(await show(), 'group:waiting')
  const drawn = await show()
  board(task(9, 'Root', { parts: [1, 2] }), task(1, 'One', { by: ['a-worker'] }), task(2, 'Two'), task(3, 'Three', { by: ['a-worker'] }))
  await read()
  await press(drawn, 'task:2')
  said = await seen()
  expect('a press after a read moved its task', says(under(said, 'READY 1'), '▾ #2 Two') && says(under(said, 'READY 1'), 'in #9 Root (waiting)') && says(said, '▸ #1 One') && says(said, '▾ WAITING 1'), said)

  await press(await show(), 'tab-goals')
  await press(await show(), 'goal:9')
  const kept = await seen()
  expect('a folded goal', says(kept, '▸ ⊘ #9 Root') && says(kept, '1 working · 1 ready') && !says(kept, '#1 '), kept)
  Object.assign(session, { startFolder: undefined, asked: false, watching: false })
  const count = reads
  await handlers['session.compact']($, {}, async () => ({}))
  await settle(count + 1)
  said = await seen()
  expect('a reload', said.join('\n') === kept.join('\n'), said)

  board(task(1, 'One', { by: ['a-worker'] }))
  await read()
  expect('a closed task is forgotten', Object.keys(store.get('marks') as object).join() === 'group:waiting', [JSON.stringify(store.get('marks'))])
  fresh()

  const korean = '작업 창을 탭 두 개로 나누어 지금 답할 일과 목표의 진행을 한눈에 보이게 합니다'
  board(task(9, 'Root', { parts: [1] }), task(1, korean, { by: ['a-worker'] }), task(2, 'Averyveryverylongwordwithnospaceatallinitanywhere', { on: [1] }))
  await read()
  await press(await show(), 'group:waiting')
  for (const width of [20, 24, 30, 36, 48, 60, 100]) for (const focused of [false, true]) for (const name of ['tab-goals', 'tab-inbox']) {
    await press(await show(width), name)
    said = lines(await show(width, focused))
    const wide = said.find(line => Bun.stringWidth(line) > width)
    expect(`width ${width}`, wide === undefined && glued(said).includes(glued([korean])) && said.some(line => line.includes('Goals')) && said.some(line => line.includes('Inbox')) && says(said, 'a-worker'), [wide ?? '', ...said])
  }
  const [wide, narrow, tight] = [await seen(60), await seen(36), await seen(24)]
  expect('a narrow pane drops the counts first', wide[0].endsWith('1 working · 2 waiting') && !says([narrow[0]], 'working') && says(narrow, 'a-worker · in #9 · unblocks 1') && says(tight, 'a-worker · in #9') && !says(tight, 'unblocks') && !says(await seen(20), 'in #9') && says(await seen(20), 'a-worker'), [...narrow, ...tight, ...await seen(20)])
  fresh()

  const asking = task(1, 'One', { asks: 'First?' })
  asking.comments.nodes.push(...['Second?', 'Third?'].map((line, k) => ({ ...asking.comments.nodes[0], line, ref: `1#comment-${k + 2}`, url: `u/1#comment-${k + 2}`, fields: k ? {} : { asks: 'owner' } })))
  const manager = task(2, 'Two')
  manager.comments.nodes.push({ ...asking.comments.nodes[0], ref: '2#comment-1', url: 'u/2#comment-1', fields: {} })
  board(asking, manager, task(3, 'Three', { by: ['far-away-gone-worker'], on: [2, 4, 5] }), task(4, 'Four', { state: 'stopped' }), task(5, 'Five'), task(6, 'Six', { on: [5] }), task(7, 'Goal', { parts: [8] }), task(8, 'Part', { by: ['b-worker'] }))
  await read()
  said = await seen()
  expect('several questions, one of them the manager\'s', says(said, '#1 First? (+1 more)') && says(under(said, 'READY 2'), '#2 Two') && says(said, 'NEEDS YOU 1'), said)
  expect('what holds the most first', says(said, '▸ WAITING 3  #5 holds 2 · #2 holds 1 · #4 stopped holds 1'), said)
  await press(await show(), 'group:waiting')
  for (const width of [24, 30, 48]) expect(`the waits kept at ${width}`, (await seen(width)).every(line => Bun.stringWidth(line) <= width) && glued(await seen(width)).includes('waitson#2#4stopped#5') && glued(await seen(width)).includes('far-away-gone-workergone'), await seen(width))
  await press(await show(), 'task:3')
  for (const width of [18, 20, 21, 24]) expect(`details at ${width}`, (await seen(width)).every(line => Bun.stringWidth(line) <= width) && glued(await seen(width)).includes('waitson#5Five(ready)'), await seen(width))
  const letters = nodesOf(await show(60, true), 'Button').map(button => (button.props as { hotkey?: string }).hotkey).filter(Boolean)
  expect('the letters of the tabs', letters.join() === 'i,g' && nodesOf(await show(), 'Button').every(button => !(button.props as { hotkey?: string }).hotkey), letters as string[])
  await press(await show(), 'tab-goals')
  said = await seen()
  expect('goals by need', said.filter(line => /^(  |▾ )[!●○⊘‖] #/.test(line)).flatMap(line => line.match(/#\d/) ?? []).join() === '#1,#7,#2,#5,#3,#6', said)
  fresh()

  board(task(1, 'One', { on: [2, 3, 4, 5, 6, 7] }), task(2, 'Two', { on: [1] }), task(3, 'Three', { state: 'completed' }), task(4, 'Four'), task(5, 'Five'), task(6, 'Six'), task(7, 'Seven', { state: 'stopped' }), task(8, 'Eight', { on: [7] }))
  await read()
  await press(await show(), 'group:waiting')
  said = await seen()
  expect('waits on many, a closed one, a circle', says(said, 'waits on #2 #4 #5 +2') && says(said, 'waits on #1') && !says(said, '#3') && says(said, 'waits on #7 stopped'), said)
  await press(await show(), 'task:1')
  said = await seen()
  expect('the waits opened', says(said, 'waits on #2 Two (waiting)') && says(said, 'and 2 more'), said)
  fresh()

  board(task(1, 'Alone'), task(2, 'Root', { parts: [3, 4, 6, 7] }), task(3, 'Mid', { parts: [5, 8] }), task(4, 'Leaf', { by: ['a-worker'] }), task(5, 'Deep', { on: [4] }), task(6, 'Done', { state: 'completed', parts: [9] }),
    task(7, 'Dropped', { state: 'stopped', parts: [10] }), ...[8, 9, 10].map(number => task(number, 'Done', { state: 'completed' })), task(11, 'Near', { parts: [12] }), task(12, 'Done', { state: 'completed' }), task(13, 'Solo', { by: ['a-worker'] }))
  await read()
  await press(await show(), 'group:waiting')
  await press(await show(), 'task:3')
  said = await seen()
  const mid = said.findIndex(line => line.includes('▾ #3 Mid'))
  expect('an opened task still waits on its parts', mid > 0 && says(said.slice(mid, mid + 3), 'waits on its parts') && says(said.slice(mid, mid + 3), 'in #2 Root'), said)
  await press(await show(), 'tab-goals')
  said = await seen()
  expect('parts of parts', says(said, '    3 done · 1 working · 2 waiting') && said[said.findIndex(line => line.includes('#11 Near')) + 1] === '    1 done' && says(said, '▸ 2 more waiting') && !says(said, '0 done') && said.filter(line => line.includes('#')).length === 5 && says(said, '#13 Solo  working · a-worker') && says(said, '#4 Leaf  a-worker') && says(said, '  ○ #1 Alone') && !says(said, '#6'), said)
  await press(await show(), 'more:2')
  said = await seen()
  expect('more opened', says(said, '#3 Mid') && says(said, '#5 Deep') && says(said, '▾ fold these'), said)
  fresh()

  board(...Array.from({ length: 60 }, (_, k) => task(k + 1, `Task ${k + 1}`, k < 12 ? { by: ['a-worker'] } : k < 50 ? { on: [1] } : { by: ['owner'] })))
  await read()
  said = await seen()
  expect('a long board', under(said, 'WORKING 12').filter(line => line.includes('#')).length === 12 && says(said, '▸ WAITING 38  #1 holds 38') && says(said, 'PARKED 10') && said.length < 56, said)

  if (opened.some(asked => 'focus' in asked)) missed.push('the pane was opened with focus')
  if (missed.length) differ(missed.join(' | '))
  console.log('same')
  process.exit(0)
}

await handlers['session.start']($, { cwd: '/repo' }, async () => ({}))
await settle(1)
if (process.argv.includes('--stale')) {
  console.log(lines(await drawPane($, { bodyColumns: 88 })).join('\n'))
  process.exit(0)
}
const board = store.get('board') as { tasks?: { number: number }[] }
if (!board?.tasks?.length) differ('the lister lists no task')
const styled = async () => nodesOf(await drawPane($, { bodyColumns: 120 }), 'Text').filter(piece => piece.props?.color).map(piece => `color:${piece.props!.color} ${text(piece).trim()}`)
const colors = await styled()
await press(await drawPane($, { bodyColumns: 120 }), 'tab-goals')
colors.push(...await styled())
store.set('marks', Object.fromEntries(['group:waiting', ...board.tasks!.map(task => `more:${task.number}`)].map(key => [key, true])))
for (const width of [24, 30, 40, 48, 60, 88, 100, 120]) for (const tab of ['tab-inbox', 'tab-goals']) {
  await press(await drawPane($, { bodyColumns: width }), tab)
  const said = lines(await drawPane($, { bodyColumns: width }))
  const wide = said.find(line => Bun.stringWidth(line) > width)
  if (wide !== undefined) differ(`${tab} at width ${width}: a line is wider than the body: ${JSON.stringify(wide)}`)
  for (const task of tasks.filter(task => board.tasks!.some(open => open.number === task.number))) {
    if (!said.some(line => line.includes(`#${task.number} `))) differ(`${tab} at width ${width}: no #${task.number}`)
    for (const piece of [task.title, ...heldBy(task).filter(name => name !== 'owner')]) if (!glued(said).includes(glued([piece]))) differ(`${tab} at width ${width}: #${task.number} lacks ${JSON.stringify(piece)}`)
  }
}
if (reads !== 1) differ(`a resize or a tab press read the board: ${reads} reads`)
again?.()
await Bun.sleep(0)
if (reads !== 2) differ('no read is planned after one that worked')  // a worker's turn starts and ends with no board change, so the pane reads again unasked
const rows = standIn ? '' : listed().trimEnd().split('\n').map(line => line.trimEnd()).join('\n')
if (existsSync(`${work}/refused.log`)) differ(`the fake herdr refused ${readFileSync(`${work}/refused.log`, 'utf8').trim()}`)
if (process.argv[3] === '--known' && rows !== KNOWN) differ(`the text rows are not the ones written here:\n${rows}`)
console.log(process.argv[3] === '--styled' ? colors.join('\n') : 'same')
process.exit(0)
