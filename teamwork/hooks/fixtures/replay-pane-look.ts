// Draw a manager's task pane over glance-board-nodes.json, a frozen board of 31 open tasks, through replay-task-pane.ts, and judge how it looks.
// usage: bun teamwork/hooks/fixtures/replay-pane-look.ts [draw | lines | edges | layout | states | modules | kept]
// - no case, as the repository check runs it: layout, states, then modules, printing `PASS` when all pass; kept is left to the repository check, which runs those fixtures itself.
// - draw: prints the pane as it first opens, 60 columns wide, every row unfolded, one drawn line per line; its first 40 lines are the sample a glance is scored on.
// - lines: prints what list-task-board.py lays out for the board: its `--check`, its text at 24, 40, 60 and 80 cells, and its `--json --pane` at 58 cells.
// - edges: prints what list-task-board.py lays out for edge-board-nodes.json, a board of eight tasks no live board showed at once (a worker holding a parent
//   and its part, two tasks held alike, a task with no status, wide and unbreakable words, an owner's question cut to three lines, an owner's question on a
//   blocked task, a stopped part), down to 3 cells wide, and for an empty board.
// - layout: prints `PASS` when lines prints glance-board-layout.txt and edges prints edge-board-layout.txt, the layouts as last accepted, else `FAIL` and the
//   first line that differs; a look changed on purpose is accepted by writing lines' or edges' output to its file.
// - states: prints `PASS` when each mark draws in one colour wherever it shows, a row's mark and number share it, the owner's wait and an open blocker in a
//   status line take their mark's colour, the owner's mark yellow, a blocked one red and a held one green, a task with an open blocker is marked blocked even when held, `blocked by` is written one way, and each criterion draws on a line of its own; else `FAIL <why>`.
// - modules: prints `PASS` when each pane and board module is at most 300 lines and the pane module reaches each pane module by its imports; else `FAIL <why>`.
// - kept: prints `PASS` when replay-pane-refresh.ts, replay-task-pane.ts and replay-empty-pane.ts each print `PASS`; else `FAIL <fixture>`.
// Exit 1 on `FAIL`, 2 on an unknown case.
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'

const HERE = import.meta.dir
const HOOKS = `${HERE}/..`
const NODES = `${HERE}/glance-board-nodes.json`
const EDGES = `${HERE}/edge-board-nodes.json`
const pane = (...args: string[]) => {
  const run = Bun.spawnSync(['bun', `${HERE}/replay-task-pane.ts`, NODES, ...args])
  if (run.exitCode !== 0) throw new Error(`replay-task-pane.ts ${args.join(' ')} exited ${run.exitCode}: ${run.stdout.toString().slice(-300)}${run.stderr.toString().slice(-300)}`)
  return run.stdout.toString().split('\n')
}
// every case's failures, printed and exited on once the cases asked for have run
const failed: string[] = []
const verdict = (failures: string[]) => { failed.push(...failures) }
const finish = () => {
  console.log(failed.length ? failed.map(failure => `FAIL ${failure}`).join('\n') : 'PASS')
  process.exit(failed.length ? 1 : 0)
}

const draw = () => {
  for (const line of pane('--fresh', '--search', '', '--press', 'none', '--columns', '60')) {
    const text = line.replace(/^\d+\|/, '')
    if (line && !/^0\|(box|input): /.test(line)) console.log(text)
  }
}

const LISTER = `${HOOKS}/list-task-board.py`
// the lister keeps a recorded holder only while herdr lists it and reads a part the nodes lack from the board of its folder, so it runs in a folder and home
// of its own with the fake herdr listing every holder the nodes record, never this machine's sessions or board
const work = mkdtempSync(`${tmpdir()}/pane-look-`)
process.on('exit', () => rmSync(work, { recursive: true, force: true }))
Bun.spawnSync(['git', 'init', '-q', work])  // an empty board, so a part the nodes lack is read as missing
const holders = [...new Set([NODES, EDGES].flatMap(file => (JSON.parse(readFileSync(file, 'utf8')) as { comments: { nodes: { fields?: { holders?: string[] } }[] } }[])
  .flatMap(node => node.comments.nodes.flatMap(comment => comment.fields?.holders ?? []))))]
const agents = holders.map((name, k) => ({ name, pane_id: `w1:p${k + 2}`, tab_id: `w1:t${k + 2}`, workspace_id: 'w1', agent: 'claude', agent_status: 'idle', interactive_ready: true }))
writeFileSync(`${work}/herdr.json`, JSON.stringify({ n: 20, agents, tabs: agents.map(agent => ({ tab_id: agent.tab_id, workspace_id: 'w1', label: agent.name })) }))
const env = { ...Object.fromEntries(Object.entries(process.env).filter(([key]) => !/^(HERDR_|CLAUDE|TEAMWORK_|GH_|GIT_)/.test(key))), HOME: work, CLAUDE_CONFIG_DIR: `${work}/.claude`,
  PATH: `${HOOKS}/../skills/kick-off/fixtures/fake-herdr:${process.env.PATH}`, TEAMWORK_FAKE_HERDR_STATE: `${work}/herdr.json`,
  TEAMWORK_FAKE_HERDR_REFUSED: `${work}/refused.log`, PYTHONDONTWRITEBYTECODE: '1' }
const EMPTY = `${work}/empty-board-nodes.json`
writeFileSync(EMPTY, '[]')
const listed = (nodes: string, ...args: string[]) => {
  const run = Bun.spawnSync(['python3', LISTER, '--nodes', nodes, ...args], { env, cwd: work })
  return `$ list-task-board.py ${nodes === NODES ? '' : `--nodes ${nodes.split('/').pop()} `}${args.join(' ')}\nexit ${run.exitCode}\n${run.stdout.toString()}${run.stderr.toString()}`
}
const laidOut = () => [listed(NODES, '--check'), ...['24', '40', '60', '80'].map(width => listed(NODES, '--width', width)), listed(NODES, '--json', '--pane', '--width', '58')].join('')
const edgesLaidOut = () => [listed(EDGES, '--check'), ...['3', '8', '13', '16', '24', '40'].map(width => listed(EDGES, '--width', width)),
  ...['0', '3', '24'].map(width => listed(EDGES, '--json', '--pane', '--width', width)), listed(EMPTY, '--check')].join('')
const lines = () => process.stdout.write(laidOut())
const edges = () => process.stdout.write(edgesLaidOut())
const layout = () => {
  for (const [file, drawn] of [['glance-board-layout.txt', laidOut()], ['edge-board-layout.txt', edgesLaidOut()]] as const) {
    const [now, kept] = [drawn.split('\n'), readFileSync(`${HERE}/${file}`, 'utf8').split('\n')]
    const k = now.findIndex((line, k) => line !== kept[k])
    verdict(k < 0 && now.length === kept.length ? [] : [`${file} line ${k + 1} is ${JSON.stringify(now[k] ?? '')}, not ${JSON.stringify(kept[k] ?? '')}`])
  }
}

const MARKS = ['!', '⊘', '●', '○', '✓', '✗']
const states = () => {
  const pieces = pane('--styled').filter(Boolean).map(piece => {
    const [style, ...rest] = piece.split(' ')
    return { style, text: rest.join(' ') }
  })
  const colour = (style: string) => style.startsWith('color:') ? style.slice('color:'.length) : style
  const failures: string[] = []
  const seen = new Map<string, Set<string>>()
  pieces.forEach(({ style, text }, k) => {
    const mark = MARKS.find(mark => text === mark || text.startsWith(`${mark} `))
    if (mark && style !== 'press') seen.set(mark, (seen.get(mark) ?? new Set()).add(colour(style)))
    // a row draws its mark, then its number's button, then the number in its colour
    if (mark && text === mark && pieces[k + 1]?.style === 'press' && pieces[k + 2] && colour(pieces[k + 2].style) !== colour(style))
      failures.push(`${pieces[k + 2].text}'s number is ${colour(pieces[k + 2].style)} but its mark ${mark} is ${colour(style)}`)
  })
  for (const [mark, colours] of seen) if (colours.size > 1) failures.push(`the mark ${mark} draws in ${[...colours].join(' and ')}`)
  const of = (mark: string) => [...(seen.get(mark) ?? [])][0]
  for (const [mark, want] of [['!', 'yellow'], ['⊘', 'red'], ['●', 'green'], ['✓', 'green']]) if (of(mark) !== want) failures.push(`the mark ${mark} draws in ${of(mark)}, not ${want}`)
  const owner = pieces.filter(({ text }) => text === 'waits on the owner')
  if (!owner.length) failures.push('no status line says the task waits on the owner')
  for (const { style } of owner) if (colour(style) !== of('!')) failures.push(`the owner's wait is ${colour(style)} but its mark ! is ${of('!')}`)
  const blocked = pieces.filter(({ text }) => /^blocked by #\d/.test(text))
  if (!blocked.length) failures.push('no status line names an open blocker as `blocked by #n`')
  for (const { style } of blocked) if (colour(style) !== of('⊘')) failures.push(`an open blocker is ${colour(style)} but its mark ⊘ is ${of('⊘')}`)
  // #1580 is held by audit-worker and blocked by #1517, which is open
  const held = pieces.findIndex(({ style, text }) => style === 'press' && text === '#1580')
  if (held < 0 || pieces[held - 1]?.text !== '⊘') failures.push(`#1580, held and blocked, is marked ${pieces[held - 1]?.text ?? 'nothing'}, not ⊘`)
  const drawn = pane('--fresh', '--search', '', '--press', 'none', '--columns', '60').join('\n')
  if (drawn.includes('(blocked by')) failures.push('`blocked by` is also written as `(blocked by …)`')
  verdict(failures)
  criteria()
}

const PANE_FILES = ['draw-task-pane.tsx', 'draw-task-row.tsx', 'match-task-text.ts', 'watch-task-board.ts']
const BOARD_FILES = ['list-task-board.py', '../lib/task_board.py', '../lib/board_rows.py', '../lib/board_summary.py', '../lib/text_cells.py']
const modules = () => {
  const failures: string[] = []
  for (const file of [...PANE_FILES, ...BOARD_FILES]) {
    let lines: number
    try { lines = readFileSync(`${HOOKS}/${file}`, 'utf8').split('\n').length - 1 } catch { failures.push(`${file} is missing`); continue }
    if (lines > 300) failures.push(`${file} has ${lines} lines, over 300`)
  }
  const reached = new Set<string>()
  const visit = (file: string) => {
    if (reached.has(file)) return
    reached.add(file)
    let text = ''
    try { text = readFileSync(`${HOOKS}/${file}`, 'utf8') } catch { return }
    for (const [, path] of text.matchAll(/from '\.\/([\w-]+)'/g)) visit(PANE_FILES.find(name => name.replace(/\.tsx?$/, '') === path) ?? path)
  }
  visit('draw-task-pane.tsx')
  for (const file of PANE_FILES) if (!reached.has(file)) failures.push(`draw-task-pane.tsx does not reach ${file}`)
  verdict(failures)
}

const kept = () => verdict(['replay-pane-refresh.ts', 'replay-task-pane.ts', 'replay-empty-pane.ts']
  .filter(file => Bun.spawnSync(['bun', `${HERE}/${file}`]).stdout.toString().trim().split('\n').at(-1) !== 'PASS'))

// each criterion is drawn on a line of its own; #1586 has two
const criteria = () => {
  const drawn = pane('--fresh', '--search', '', '--press', 'none', '--columns', '60').map(line => line.replace(/^\d+\|/, ''))
  const failures = drawn.filter(line => line.split('☐').length > 2).map(line => `two criteria share a line: ${line}`)
  const start = drawn.findIndex(line => /^\S #1586 Pace /.test(line))
  const own = drawn.slice(start + 1).findIndex(line => /^\S/.test(line))
  const lines = drawn.slice(start + 1, own < 0 ? undefined : start + 1 + own).filter(line => line.includes('☐'))
  if (lines.length !== 2) failures.push(`#1586 draws its two criteria on ${lines.length} lines`)
  verdict(failures)
}

const CASES: Record<string, () => void> = { draw, lines, edges, layout, states, modules, kept }
const asked = process.argv.length === 2 ? [layout, states, modules] : process.argv.length === 3 && CASES[process.argv[2]!] ? [CASES[process.argv[2]!]!] : undefined
if (!asked) {
  console.error('usage: bun teamwork/hooks/fixtures/replay-pane-look.ts [draw | lines | edges | layout | states | modules | kept]')
  process.exit(2)
}
for (const run of asked) run()
if (asked[0] !== draw && asked[0] !== lines) finish()
