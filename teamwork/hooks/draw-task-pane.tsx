import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { BoardLine, BoardTask } from '../types'

export const PANE = 'teamwork-tasks'
const RETRY_MS = 120000
const STATUS_MS = 30000  // a worker's turn starts and ends with no board change, so the rows are read again this often
const FOLD = 2  // the ` ▾` or ` ▸` fold mark at a row's first line's end
// the row shape `route-event.py rows` states; a lister of another shape is newer than this module, which a session keeps until /reload-plugins
const SHAPE = 3
const STALE = 'This pane is older than the board it reads: run /reload-plugins to draw it.'
const board = atom({ plugin: 'teamwork', key: 'board' } as const, [] as BoardTask[])
const counts = atom({ plugin: 'teamwork', key: 'counts' } as const, [] as BoardLine[])
const failure = atom({ plugin: 'teamwork', key: 'failure' } as const, '')  // why the last read failed, so a failed read never looks like an empty board
const loaded = atom({ plugin: 'teamwork', key: 'loaded' } as const, false)  // whether a read has worked yet, so an empty board never looks like one not read
const folder = atom({ plugin: 'teamwork', key: 'folder' } as const, '')  // the session's start folder, kept in state since a reload starts the module's variables over
const dismissed = atom({ plugin: 'teamwork', key: 'dismissed' } as const, false)  // the person closed the pane; the next board change opens it again
const folded = atom({ plugin: 'teamwork', key: 'folded' } as const, [] as number[])  // the tasks whose parts the person folded away; every other is open
// one colour per kind of span the lister names: a task's state, its worker and what that worker does now
const COLOR: Record<string, string | undefined> = { owner: 'yellow', parked: '#ff8700', blocked: 'red', held: 'green', ready: '#c8c8c8', worker: 'cyan', working: 'green', idle: 'yellow', gone: 'red' }

// a manager's watch, once per load, and the body width the rows are laid out for, kept outside state since a render may not write state
export const session = { startFolder: undefined as string | undefined, asked: false, watching: false }
const layout = { width: 0, relayout: undefined as (() => void) | undefined }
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
  return $.process.run([`${$.plugin.root}/skills/kick-off/scripts/use-session.py`, 'list', '--me'], { env: { CLAUDE_CODE_SESSION_ID: await $.session.id() } })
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
      const run = await $.process.run([`${$.plugin.root}/hooks/route-event.py`, 'rows', name.slice(0, -'-manager'.length), '--json', '--pane',
        ...(layout.width > FOLD ? ['--width', String(layout.width - FOLD)] : [])], { cwd: session.startFolder, timeoutMs: 60000 })
      if (turn !== started) return
      if (run.exitCode === 0) {
        const listed = JSON.parse(run.stdout) as { shape?: number; counts: BoardLine[]; rows: BoardTask[] }
        const known = listed.shape === SHAPE
        await update($, board, () => known ? listed.rows : [])
        await update($, counts, () => known ? listed.counts : [])
        await update($, loaded, () => true)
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
  layout.relayout = () => { retry?.cancel(); retry = $.clock.after(0, () => void load()) }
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

type Context = { Box: any; Text: any; Button: any; folded: number[]; toggle: (n: number) => () => void }

function drawLine(Text: any, line: BoardLine): JSX.Element {
  return <Text>{line.map(([text, kind]) => <Text color={COLOR[kind]} dimColor={kind === 'guide' || kind === 'none'} weight={kind === 'title' ? 'semibold' : undefined}>{text}</Text>)}</Text>
}

function drawRow({ Box, Text, Button, folded, toggle }: Context, task: BoardTask): JSX.Element {
  const [first, ...rest] = task.lines.map((line, k) => drawLine(Text, k || !task.parts ? line : [...line, [folded.includes(task.number) ? ' ▸' : ' ▾', 'guide']]))
  return (
    <Box flexDirection="column">
      {/* a press on a task with parts folds them away */}
      {task.parts ? <Box flexDirection="row"><Button key={`fold-${task.number}`} plain onPress={toggle(task.number)}>{first}</Button></Box> : first}
      {rest}
    </Box>
  )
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
    const width = event.props.bodyColumns
    if (width > 0 && width !== layout.width) {
      layout.width = width
      layout.relayout?.()
    }
    const { Box, Text, Button } = $.ui.resolve(event)
    const hidden = await read($, folded)
    const context = { Box, Text, Button, folded: hidden,
      toggle: (id: number) => () => void update($, folded, old => old.includes(id) ? old.filter(item => item !== id) : [...old, id]) }
    // a row an older module cannot draw says so instead of blanking the pane
    const safely = (row: BoardTask) => { try { return drawRow(context, row) } catch (error) { return <Text wrap="wrap" color="error">{`#${row?.number ?? '?'} could not be drawn: ${error}`}</Text> } }
    const [list, lines, error, done] = [await read($, board), await read($, counts), await read($, failure), await read($, loaded)]
    return (
      <Box flexDirection="column">
        {error === STALE ? <Text wrap="wrap" color="error" weight="semibold">{STALE}</Text>
          : error ? <Text wrap="wrap" color="error" weight="semibold">{`Board read failed${list.length > 0 ? ' (showing the last good board)' : ''}: ${error}`}</Text> : null}
        {lines.map(line => drawLine(Text, line))}
        {list.length === 0 && error ? null : list.length === 0 ? <Text dimColor>{done ? 'The board has no open tasks.' : 'No board read yet.'}</Text>
          : list.filter(row => !row.ancestors.some(number => hidden.includes(number))).map(safely)}
      </Box>
    )
  })
}
