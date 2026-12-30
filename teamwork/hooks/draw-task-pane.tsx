import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Board, BoardTask, LoneChoice } from '../types'

export const PANE = 'teamwork-tasks'
const RETRY_MS = 120000
const STATUS_MS = 30000  // a worker's turn starts and ends with no board change, so the rows are read again this often
// the row shape `route-event.py rows` states; a lister of another shape is newer than this module, which a session keeps until /reload-plugins
const SHAPE = 6
const STALE = 'This pane is older than the board it reads: run /reload-plugins to draw it.'
// the board as last read, `read` its local time and '' before the first, so an empty board never looks like one not read; a shape stored by an older module is declined
const board = atom({ plugin: 'teamwork', key: 'board' } as const, { read: '', listed: true, tasks: [], choices: [], week: '', likely: {} } as Board, { shape: `board-${SHAPE}` })
const failure = atom({ plugin: 'teamwork', key: 'failure' } as const, '')  // why the last read failed, so a failed read never looks like an empty board
const folder = atom({ plugin: 'teamwork', key: 'folder' } as const, '')  // the session's start folder, kept in state since a reload starts the module's variables over
const dismissed = atom({ plugin: 'teamwork', key: 'dismissed' } as const, false)  // the person closed the pane; the next board change opens it again
const tab = atom({ plugin: 'teamwork', key: 'tab' } as const, 'inbox' as 'inbox' | 'goals')
const marks = atom({ plugin: 'teamwork', key: 'marks' } as const, {} as Record<string, boolean>)  // what the person opened (true) or folded (false), by `<kind>:<task or group>`

// a manager's watch, once per load
export const session = { startFolder: undefined as string | undefined, asked: false, watching: false }
let starting: Promise<void> | undefined  // the name read in flight, which the raise waits for

async function openPane($: any, force = false) {
  // unasked, never with focus, which takes the prompt's keys; asked, by closing and opening again, since a plain open leaves the pane behind
  const up = (await $.ui.panes()).some((pane: { id: string }) => pane.id === PANE)
  if (force) await update($, dismissed, () => false)
  if (force && up) await $.ui.close({ id: PANE })
  if (force || !up && !await read($, dismissed)) await $.ui.open({ id: PANE, title: 'Tasks' })
}

// this session's name, read with its id, since Claude Code sets CLAUDE_CODE_SESSION_ID only in a tool's shell
async function readName($: any) {
  return $.process.run([`${$.plugin.root}/hooks/route-event.py`, 'name'], { env: { CLAUDE_CODE_SESSION_ID: await $.session.id() } })
}

async function begin($: any) {
  if (session.asked) return starting
  session.asked = true
  starting = (async () => {
    session.startFolder ||= (await read($, folder)) || undefined
    const me = await readName($).catch(() => undefined)
    if (!me || me.exitCode !== 0) session.asked = false  // a failed name read lets the next event ask again
    watch($, me?.stdout.trim() ?? '')
  })()
  return starting
}

function watch($: any, name: string) {
  if (session.watching || !name.endsWith('-manager')) return
  session.watching = true
  void openPane($).catch(() => undefined)
  let retry: { cancel: () => void } | undefined
  let started = 0  // a read a later one overtook leaves the board the later one drew
  const load = async () => {
    retry?.cancel()
    const turn = ++started
    try {
      const run = await $.process.run([`${$.plugin.root}/hooks/route-event.py`, 'rows', name.slice(0, -'-manager'.length), '--json'], { cwd: session.startFolder, timeoutMs: 60000 })
      if (turn !== started) return
      if (run.exitCode === 0) {
        const { shape, ...listed } = JSON.parse(run.stdout) as Board & { shape?: number }
        const known = shape === SHAPE
        if (known) {
          await update($, board, () => listed)
          await update($, marks, old => keepMarks(old, listed.tasks, listed.choices))
        }
        await update($, failure, () => known ? '' : STALE)
        retry = $.clock.after(STATUS_MS, () => void load())
        return
      }
      await update($, failure, () => (run.stderr ?? '').trim() || `the board read exited ${run.exitCode}`)
    } catch (error) {  // a failed read must not end the loop, whose end kills the waiter
      await update($, failure, () => `the board read failed: ${error}`).catch(() => undefined)
    }
    retry = $.clock.after(RETRY_MS, () => void load())
  }
  // a waiter that ends is said in the pane and started again, since the pane would otherwise keep a board no change rereads
  const wait = async () => {
    try {
      let changes = 0  // the waiter's first line comes at its start, every later one at a board change, which opens a pane the person closed
      for await (const piece of $.process.spawn({ argv: [`${$.plugin.root}/hooks/route-event.py`, 'wait'], cwd: session.startFolder })) {
        if (!('text' in piece)) break
        await load()
        if (changes++ === 0) continue
        await update($, dismissed, () => false).catch(() => undefined)
        await openPane($).catch(() => undefined)
      }
    } catch (error) {
      await update($, failure, () => `the change waiter failed: ${error}`).catch(() => undefined)
    }
    await update($, failure, old => old || 'the change waiter ended; it starts again shortly').catch(() => undefined)
    $.clock.after(RETRY_MS, () => void wait())
  }
  void wait()
}

function first($: any, event: any, next: any) {
  void begin($).catch(() => { session.asked = false })  // a failed start must never fail the event it rode on
  return next(event)
}

// --- the drawing: each tab is laid out as lines of styled spans no wider than the pane, a line with a `fold` being what a press opens or folds

type Kind = 'ask' | 'run' | 'free' | 'park' | 'gone' | 'worker' | 'big' | 'dim'
type Span = [text: string, kind?: Kind]
type Fold = { mark: string; open: boolean }
type Line = { spans: Span[]; fold?: Fold }
const STYLE: Record<Kind, object> = { ask: { color: 'yellow', weight: 'bold' }, run: { color: 'green', weight: 'bold' }, free: { weight: 'bold' }, park: { color: '#ff8700' }, gone: { color: 'red' },
  worker: { color: 'cyan' }, big: { weight: 'semibold' }, dim: { dimColor: true } }
// each group's head in Inbox, its word in a count, and the mark its tasks carry in Goals, so that no state is told by color alone
const GROUPS: Record<BoardTask['group'], { head: string; word: string; mark: string; kind: Kind }> = {
  owner: { head: 'NEEDS YOU', word: 'needs you', mark: '!', kind: 'ask' }, working: { head: 'WORKING', word: 'working', mark: '●', kind: 'run' },
  ready: { head: 'READY', word: 'ready', mark: '○', kind: 'free' }, waiting: { head: 'WAITING', word: 'waiting', mark: '⊘', kind: 'dim' },
  parked: { head: 'PARKED', word: 'parked', mark: '‖', kind: 'park' } }
const ORDER = Object.keys(GROUPS) as BoardTask['group'][]
const SHOWN_WAITS = 3
const BLANK: Line = { spans: [[' ']] }
const WIDE = /[\p{Emoji_Presentation}\u1100-\u115f\u20e3\u2329\u232a\u2630-\u2637\u268a-\u268f\u2e80-\ua4cf\ua960-\ua97c\uac00-\ud7a3\uf900-\ufaff\ufe10-\ufe19\ufe30-\ufe6f\uff00-\uff60\uffe0-\uffe6\u{16fe0}-\u{18dff}\u{1aff0}-\u{1b2ff}\u{1d300}-\u{1d376}\u{1f200}-\u{1faff}\u{20000}-\u{3fffd}]/u

const cells = (text: string) => [...text].reduce((sum, char) => sum + (WIDE.test(char) ? 2 : 1), 0)
const spanCells = (spans: Span[]) => spans.reduce((sum, [text]) => sum + cells(text), 0)

function wrap(text: string, room: number): string[] {
  const lines = ['']
  for (let word of text.split(/\s+/).filter(Boolean)) {
    const last = lines.length - 1
    if (lines[last] && cells(lines[last]) + 1 + cells(word) <= room) { lines[last] += ` ${word}`; continue }
    if (lines[last]) lines.push('')
    for (; cells(word) > room && [...word].length > 1; lines.push('')) {  // a word wider than a line is cut
      let head = ''
      for (const char of word) { if (head && cells(head + char) > room) break; head += char }
      lines[lines.length - 1] = head
      word = word.slice(head.length)
    }
    lines[lines.length - 1] = word
  }
  return lines
}

// TEXT after LEAD, wrapped whole under its own first letter
function lay(lead: Span[], text: string, kind: Kind | undefined, width: number, fold?: Fold): Line[] {
  const indent = spanCells(lead)
  return wrap(text, Math.max(width - indent, 2)).map((piece, k) => ({ spans: k ? [[' '.repeat(indent)], [piece, kind]] : [...lead, [piece, kind]], fold: k ? undefined : fold }))
}

// PIECES on one line with ` · ` between, where the line is too narrow the last dropped first; the first HELD are never dropped, but stand on lines of their own
function join(indent: number, pieces: Span[], width: number, held = 1): Line[] {
  const kept = [...pieces]
  const fits = () => indent + spanCells(kept) + 3 * (kept.length - 1) <= width
  while (kept.length > held && !fits()) kept.pop()
  if (kept.length < 2 || !fits()) return kept.flatMap(([text, kind]) => lay([[' '.repeat(indent)]], text, kind, width))
  return [{ spans: [[' '.repeat(indent)], ...kept.flatMap((piece, k): Span[] => k ? [[' · ', 'dim'], piece] : [piece])] }]
}

const inGroup = (tasks: BoardTask[], group: BoardTask['group']) => tasks.filter(task => task.group === group)
const summary = (tasks: BoardTask[], groups = ORDER) => groups.filter(group => inGroup(tasks, group).length).map(group => `${inGroup(tasks, group).length} ${GROUPS[group].word}`).join(' · ')
const mark = (open: boolean) => open ? '▾ ' : '▸ '

// what a worker does now: its name alone while it works, or while the session list could not be read
const doing = ([name, does]: BoardTask['workers'][number]) => !does || does === 'working' ? name : does === 'blocked' ? `${name} stopped on a prompt` : `${name} ${does}`
const workersOf = (task: BoardTask): Span[] => {
  const named = task.workers.filter(([name]) => name !== 'owner')
  return named.length ? [[named.map(doing).join(', '), named.every(([, does]) => does === 'gone') ? 'gone' : 'worker']] : []
}

function waitsOf(task: BoardTask): string {
  const more = task.waits.length - SHOWN_WAITS
  return `waits on ${task.waits.length ? task.waits.slice(0, SHOWN_WAITS).map(([number, state]) => `#${number}${state && ` ${state}`}`).join(' ') + (more > 0 ? ` +${more}` : '') : 'its parts'}`
}

// only the waiting tasks fold, unless the person said otherwise or no task runs, is ready or needs the owner
const FOLDED = 'group:waiting'
const startsOpen = (key: string, tasks: BoardTask[]) => key.startsWith('goal:') || key === FOLDED && tasks.every(task => task.group === 'waiting' || task.group === 'parked')

// the marks still worth keeping: that of a closed task or of a choice no longer shown is forgotten, the waiting group's stays while the group is empty
export function keepMarks(old: Record<string, boolean>, tasks: BoardTask[], choices: LoneChoice[]): Record<string, boolean> {
  return Object.fromEntries(Object.entries(old).filter(([key]) => key === FOLDED || tasks.some(task => key.endsWith(`:${task.number}`)) || choices.some(choice => key === `choice:${choice.ref}`)))
}

// the marks after a press: a press back to how the line starts leaves no mark, so a group folded again still opens by itself later
function pressed(old: Record<string, boolean>, { mark, open }: Fold, tasks: BoardTask[]): Record<string, boolean> {
  const { [mark]: _, ...others } = old
  return !open === startsOpen(mark, tasks) ? others : { ...others, [mark]: !open }
}

type View = { tasks: BoardTask[]; choices: LoneChoice[]; week: string; likely: Record<string, string>; width: number; fold: (key: string) => Fold }

// a task's parent and the tasks it waits on, in place under it
function details({ tasks, width }: View, task: BoardTask): Line[] {
  const named = (word: string, number: number, state = '') => {
    const found = tasks.find(other => other.number === number)
    const said = [found?.title, found ? `(${GROUPS[found.group].word})` : state && `(${state})`].filter(Boolean).join(' ')
    const lead: Span[] = [['      '], [`${word} `, 'dim'], [`#${number} `]]
    // a pane too narrow for a column beside the number wraps the whole under the word
    return width - spanCells(lead) < 8 ? lay([['      ']], `${word} #${number} ${said}`, 'dim', width) : lay(lead, said, 'dim', width)
  }
  const more = task.waits.length - SHOWN_WAITS
  return [...(task.parent === null ? [] : named('in', task.parent)), ...task.waits.slice(0, SHOWN_WAITS).flatMap(([number, state]) => named('waits on', number, state)),
    ...(more > 0 ? lay([['      ']], `and ${more} more`, 'dim', width) : [])]
}

function inboxTask(view: View, task: BoardTask): Line[] {
  const { tasks, width } = view
  const fold = task.group !== 'parked' && (task.parent !== null || task.waits.length) ? view.fold(`task:${task.number}`) : undefined
  const large = task.group === 'owner' || task.group === 'working'
  const lead: Span[] = [['  '], [fold ? mark(fold.open) : '  ', 'dim'], [`#${task.number} `, GROUPS[task.group].kind]]
  const more = task.asks.length - 1
  const lines = task.asks.length ? [...lay(lead, task.asks[0] + (more > 0 ? ` (+${more} more)` : ''), 'big', width, fold), ...lay([['      ']], task.title, 'dim', width)]
    : lay(lead, task.title, large ? 'big' : undefined, width, fold)
  const holds = tasks.filter(other => other.waits.some(([number]) => number === task.number)).length
  const pieces: Span[] = [...workersOf(task), ...(task.group === 'waiting' && !(fold?.open && task.waits.length) ? [[waitsOf(task), 'dim'] as Span] : []),
    ...(large && task.parent !== null && !fold?.open ? [[`in #${task.parent}`, 'dim'] as Span] : []), ...(large && holds ? [[`unblocks ${holds}`, 'dim'] as Span] : [])]
  return [...lines, ...join(6, pieces, width, large ? 1 : 2), ...(fold?.open ? details(view, task) : []), ...(large ? [BLANK] : [])]
}

// why the waiting tasks wait: the tasks that hold the most of them, as many as the line has room for
function why(tasks: BoardTask[], room: number): string {
  const asked = new Map(inGroup(tasks, 'waiting').flatMap(task => task.waits))
  const held = [...asked].map(([number, state]) => ({ number, state, count: tasks.filter(task => task.waits.some(([on]) => on === number)).length })).sort((a, b) => b.count - a.count || a.number - b.number)
  if (!held.length) return 'on their parts'
  const said = held.map(({ number, state, count }) => `#${number}${state && ` ${state}`} holds ${count}`)
  let shown = said.length
  const text = () => said.slice(0, shown).join(' · ') + (shown < said.length ? ' · …' : '')
  while (shown > 1 && cells(text()) > room) shown--
  return text()
}

// what the team decided in place of a question to the owner, a line each, whose press shows how to go back, what would show it wrong and what a judge found
function layChoices({ choices, width, fold }: View): Line[] {
  if (!choices.length) return []
  const rows = choices.flatMap(({ ref, number, decision, undo, wrongIf, result, found }) => {
    const press = fold(`choice:${ref}`)
    const kind: Kind = result === 'kept' || result === 'corrected' ? 'run' : 'park'
    const row = lay([['  '], [mark(press.open), 'dim'], [`#${number} `, 'free']], decision, undefined, width, press)
    const last = row[row.length - 1]
    const beside = spanCells(last.spans) + 2 + cells(result) <= width
    if (result && beside) last.spans.push(['  '], [result, kind])
    const more = press.open ? [['undo', undo], ['wrong if', wrongIf], ['found', found]].filter(([, said]) => said) : []
    return [...row, ...(result && !beside ? lay([['      ']], result, kind, width) : []),
      // a pane too narrow for a column beside the word wraps the whole under it
      ...more.flatMap(([word, said]) => width < 28 ? lay([['      ']], `${word} ${said}`, 'dim', width) : lay([['      '], [word.padEnd(10), 'dim']], said, undefined, width))]
  })
  const [head, hint] = [`DECIDED FOR YOU ${choices.length}`, `say "undo ${choices[0].number}"`]
  return [...(cells(head) + 2 + cells(hint) <= width ? [{ spans: [[head, 'free'], [`  ${hint}`, 'dim']] } as Line] : [...lay([], head, 'free', width), ...lay([['  ']], hint, 'dim', width)]), ...rows, BLANK]
}

export function layInbox(view: View): Line[] {
  return [...layGroups(view, ORDER.slice(0, 1)), ...layChoices(view), ...layGroups(view, ORDER.slice(1))]
}

function layGroups(view: View, groups: BoardTask['group'][]): Line[] {
  const { tasks, width } = view
  return groups.filter(group => inGroup(tasks, group).length).flatMap(group => {
    const [found, { head, kind }] = [inGroup(tasks, group), GROUPS[group]]
    const drawn = found.flatMap(task => inboxTask(view, task))
    if (group === 'parked') return [...lay([[`${head} ${found.length}  `, kind]], 'until your word', 'dim', width), ...drawn]
    if (group !== 'waiting') return [{ spans: [[`${head} ${found.length}`, kind]] } as Line, ...drawn, ...(group === 'ready' ? [BLANK] : [])]
    const fold = view.fold(FOLDED)
    const lead: Span[] = [[`${mark(fold.open)}${head} ${found.length}  `, kind]]
    const [reason, room] = [why(tasks, width - spanCells(lead)), width - spanCells(lead)]
    const top: Line[] = cells(reason) <= room ? [{ spans: [...lead, [reason, 'dim']], fold }] : [{ spans: lead, fold }, ...lay([['  ']], reason, 'dim', width)]
    return [...top, ...(fold.open ? drawn : []), BLANK]
  })
}

export function layGoals(view: View): Line[] {
  const { tasks, week, likely, width } = view
  const goals = tasks.filter(task => task.root === task.number).map(goal => ({ goal, below: tasks.filter(task => task.root === goal.number && task !== goal).sort((a, b) => a.number - b.number) }))
  const need = ({ goal, below }: typeof goals[number]) => Math.min(...[goal, ...below].map(task => ORDER.indexOf(task.group)))
  // what a row says beside its title: its state in a word, but a running part's worker says that alone; a goal says it too, since one with no parts has no summary
  const note = (task: BoardTask): Span => {
    const { word, kind } = GROUPS[task.group]
    const said = task.group === 'waiting' ? waitsOf(task) : task.group === 'working' && task.root !== task.number ? '' : word
    return [[said, ...workersOf(task).map(([text]) => text)].filter(Boolean).join(' · '), task.group === 'working' ? 'worker' : kind]
  }
  const top = week ? [...lay([], week, 'dim', width), BLANK] : []
  return [...top, ...goals.sort((a, b) => need(a) - need(b) || a.goal.number - b.goal.number).flatMap(({ goal, below }) => {
    const [fold, more] = [view.fold(`goal:${goal.number}`), view.fold(`more:${goal.number}`)]
    const done = [goal, ...below].reduce((sum, task) => sum + task.done, 0)
    const rest = inGroup(below, 'waiting')
    const shown = fold.open ? [...below.filter(task => task.group !== 'waiting' && task.group !== 'parked'), ...inGroup(below, 'parked'), ...(more.open ? rest : [])] : []
    const head = (task: BoardTask): Span[] => [[task === goal ? below.length ? mark(fold.open) : '  ' : '    ', 'dim'], [`${GROUPS[task.group].mark} #${task.number} `, GROUPS[task.group].kind]]
    // the notes of one goal share a column where every row of it holds its own, else each stands under its title
    const column = Math.max(...[goal, ...shown].map(task => spanCells(head(task)) + cells(task.title))) + 2
    const beside = [goal, ...shown].every(task => column + cells(note(task)[0]) <= width)
    // the row of a goal with no parts says such a wait beside its title; one that needs the owner may only have a worker stopped on a prompt, which tells no stage
    const told = !below.length && (goal.group === 'waiting' || goal.group === 'parked' || goal.group === 'owner' && likely[goal.number] === 'parked')
    const stands = told ? '' : likely[goal.number]
    const row = (task: BoardTask): Line[] => {
      const [lead, kind, press] = [head(task), task === goal ? 'big' as const : undefined, task === goal && below.length ? fold : undefined]
      if (beside) return [{ spans: [...lead, [task.title, kind], [' '.repeat(column - spanCells(lead) - cells(task.title))], note(task)], fold: press }]
      return [...lay(lead, task.title, kind, width, press), ...lay([[task === goal ? '    ' : '      ']], ...note(task), width)]
    }
    return [...row(goal), ...lay([['    ']], [done ? `${done} done` : '', summary(below), stands].filter(Boolean).join(' · '), 'dim', width).filter(() => done || below.length || stands), ...shown.flatMap(row),
      ...(fold.open && rest.length ? lay([['    '], [mark(more.open), 'dim']], more.open ? 'fold these' : `${rest.length} more waiting`, 'dim', width, more) : []), BLANK]
  })]
}

export const register: Register = on => {
  // a reload, or a compaction, may bring no session start, so the first of any of these events starts the board watch;
  // each event name is a literal, since Claude Code refuses to load a module whose on() takes a variable
  on('session.compact', first)
  on('session.receive', first)
  on('turn.start', first)
  on('turn.complete', first)
  on('prompt.submit', first)
  on('tool.call', first)
  on('command.run', first)

  on('session.start', async ($, event, next) => {
    const started = await next(event)
    session.startFolder ||= (await read($, folder)) || event.cwd  // the session's first folder, kept across a reload
    await update($, folder, () => session.startFolder!).catch(() => undefined)
    await begin($).catch(() => { session.asked = false })
    return started
  })

  // the manager runs `use-session.py pane` to open or bring forward its pane, since no event of the person's raises a pane they closed
  on('tool.call', { tool: 'Bash' }, async ($, event, next) => {
    const ran = await next(event)
    if (/^\s*(?:python3?\s+)?\S*use-session\.py["']?\s+pane\s*$/.test(String((event as any).command ?? ''))) {
      await begin($)
      if (session.watching) await openPane($, true)
    }
    return ran
  }).catch(($, event, next) => next(event))

  // a session may take its manager name after it started, as a successor does; a typed argument may land garbled, so herdr's name stands in
  on('command.run', { command: 'rename' }, async ($, event, next) => {
    const ran = await next(event)
    const typed = event.args.trim()
    const me = typed.endsWith('-manager') ? undefined : await readName($).catch(() => undefined)
    watch($, me?.stdout.trim() || typed)
    return ran
  }).catch(($, event, next) => next(event))

  // the person closes the pane by its frame's x, and it stays closed until the next board change; a reload's close is no person's
  on('ui.close', { id: 'teamwork-tasks' }, async ($, event, next) => {
    const closed = await next(event)
    if (event.origin?.kind === 'person') await update($, dismissed, () => true).catch(() => undefined)
    return closed
  })

  on('ui.render', { component: 'Pane', requestId: 'teamwork-tasks' }, async ($, event) => {
    const { bodyColumns, isFocused } = event.props
    const { Box, Text, Button } = $.ui.resolve(event)
    const [{ read: at, listed, tasks, choices, week, likely }, error, shown, kept] = [await read($, board), await read($, failure), await read($, tab), await read($, marks)]
    const width = Math.max(bodyColumns || 40, 12)
    const fold = (key: string): Fold => ({ mark: key, open: kept[key] ?? startsOpen(key, tasks) })
    const drawSpans = (spans: Span[]) => spans.map(([text, kind]) => <Text {...(kind ? STYLE[kind] : {})}>{text}</Text>)
    const drawLine = ({ spans, fold }: Line) => fold
      ? <Box flexDirection="row"><Button key={fold.mark} plain onPress={() => void update($, marks, old => pressed(old, fold, tasks))}>{drawSpans(spans)}</Button></Box>
      : <Text>{drawSpans(spans)}</Text>
    const asking = inGroup(tasks, 'owner').length
    // the letters press a tab only while the pane holds the keyboard, so they are drawn only then
    const drawTab = (name: 'inbox' | 'goals', label: string, hotkey: string) => {
      const here = name === shown
      return { size: cells(label) + (here ? 4 : 0) + (isFocused ? 3 : 0), drawn: (
        <Box flexDirection="row" flexShrink={0}>
          {here ? <Text weight="bold">{'[ '}</Text> : null}
          <Button key={`tab-${name}`} plain hotkey={isFocused ? hotkey : undefined} onPress={() => void update($, tab, () => name)}><Text weight={here ? 'bold' : undefined} dimColor={!here}>{label}</Text></Button>
          {here ? <Text weight="bold">{' ]'}</Text> : null}
        </Box>) }
    }
    const [inbox, goals] = [drawTab('inbox', asking ? `Inbox (${asking})` : 'Inbox', 'i'), drawTab('goals', 'Goals', 'g')]
    const used = inbox.size + 2 + goals.size
    const said = summary(tasks, ['working', 'ready', 'waiting'])
    // a layout that fails says so instead of blanking the pane
    const body = () => { try { return (shown === 'goals' ? layGoals : layInbox)({ tasks, choices, week, likely, width, fold }).map(drawLine) } catch (failed) { return <Text wrap="wrap" color="error">{`The board could not be drawn: ${failed}`}</Text> } }
    return (
      <Box flexDirection="column">
        {error === STALE ? <Text wrap="wrap" color="error" weight="semibold">{STALE}</Text>
          : error ? <Text wrap="wrap" color="error" weight="semibold">{`Board read failed${at ? `, so this is the board of ${at}` : ''}: ${error}`}</Text> : null}
        {error === STALE || !at && error ? null : !at ? <Text dimColor>No board read yet.</Text> : tasks.length + choices.length === 0 ? <Text dimColor>The board has no open tasks.</Text> : [
          <Box flexDirection={used <= width ? 'row' : 'column'} columnGap={2}>
            {inbox.drawn}{goals.drawn}
            {used + 3 + cells(said) <= width ? <Text dimColor>{' '.repeat(width - used - 2 - cells(said)) + said}</Text> : null}
          </Box>,
          listed ? null : <Text wrap="wrap" dimColor>The session list could not be read, so no worker's state is shown.</Text>,
          asking ? null : <Text dimColor>Nothing needs you.</Text>,
          <Text>{' '}</Text>,
          ...[body()].flat(),
        ]}
      </Box>
    )
  })
}
