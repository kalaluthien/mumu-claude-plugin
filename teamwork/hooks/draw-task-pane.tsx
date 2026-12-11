import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { BoardLine, BoardTask } from '../types'

export const PANE = 'teamwork-tasks'
const RETRY_MS = 120000
const FOLD = 2  // the ` ▾` or ` ▸` fold mark at a row's first line's end
// the row shape `route-event.py rows` states; a lister of another shape is newer than this module, which a session keeps until /reload-plugins
const SHAPE = 2
const STALE = 'This pane is older than the board it reads: run /reload-plugins to draw it.'
const board = atom({ plugin: 'teamwork', key: 'board' } as const, [] as BoardTask[])
const summary = atom({ plugin: 'teamwork', key: 'summary' } as const, [] as BoardLine[])
const failure = atom({ plugin: 'teamwork', key: 'failure' } as const, '')  // why the last read failed, so a failed read never looks like an empty board
const loaded = atom({ plugin: 'teamwork', key: 'loaded' } as const, false)  // whether a read has worked yet, so an empty board never looks like one not read
const folder = atom({ plugin: 'teamwork', key: 'folder' } as const, '')  // the session's start folder, kept in state since a reload starts the module's variables over
const dismissed = atom({ plugin: 'teamwork', key: 'dismissed' } as const, false)  // the person closed the pane; the next board change opens it again
const folded = atom({ plugin: 'teamwork', key: 'folded' } as const, [] as number[])  // the tasks the person folded; every other is open
const query = atom({ plugin: 'teamwork', key: 'query' } as const, '')  // the search box's regular expression
const opened = atom({ plugin: 'teamwork', key: 'opened' } as const, null as { number: number; text: string } | null)  // the task whose Markdown shows in place of the list
// one colour per state, the same on a row's mark and number, its status part and a summary line
const STATE_COLOR: Record<string, string> = { owner: 'yellow', parked: '#ff8700', blocked: 'red', held: 'green', ready: '#c8c8c8', landed: 'green', stopped: '#c8c8c8' }
const PART_COLOR: Record<string, string | undefined> = { holder: STATE_COLOR.held, owner: STATE_COLOR.owner, parked: STATE_COLOR.parked, blocked: STATE_COLOR.blocked }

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
        const listed = JSON.parse(run.stdout) as { shape?: number; summary: BoardLine[]; rows: BoardTask[] }
        const known = listed.shape === SHAPE
        await update($, board, () => known ? listed.rows : [])
        await update($, summary, () => known ? listed.summary : [])
        await update($, loaded, () => true)
        await update($, failure, () => known ? '' : STALE)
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

type Context = { Box: any; Text: any; Button: any; searching: boolean; folded: Set<number>; toggle: (n: number) => () => void; openTask: (n: number) => () => void }

function drawRow({ Box, Text, Button, searching, folded, toggle, openTask }: Context, task: BoardTask): JSX.Element {
  const lead = (text: string) => <Text dimColor>{text}</Text>
  // a task's number is a button that opens its Markdown
  const numeral = (number: number, color?: string) => <Button key={`open-${number}`} plain onPress={openTask(number)}><Text color={color} weight="semibold">{`#${number}`}</Text></Button>
  // while a search is on, every match is a top-level row with no guide
  const [guide, pad] = searching ? ['', '  '] : [task.guide, task.pad]
  const open = !folded.has(task.number)
  const more = Boolean(task.lines.notes.length > task.lines.questions || task.done.length || task.closed.length || task.earlier)
  const [line, ...rest] = task.lines.title
  const at = line.indexOf('#')
  const color = STATE_COLOR[task.state]
  const quiet = (k: number) => task.lines.quiet.includes(k)
  return (
    <Box flexDirection="column">
      <Box flexDirection="row">
        {lead(guide)}<Text color={color}>{line.slice(0, at)}</Text>{numeral(task.number, color)}<Text> </Text>
        <Button key={`row-${task.number}`} plain onPress={toggle(task.number)}><Text weight="semibold">{line.slice(at + `#${task.number} `.length)}</Text></Button>
        <Box flexGrow={1} />
        {more && <Button key={`fold-${task.number}`} plain dimColor label={open ? ' ▾' : ' ▸'} onPress={toggle(task.number)} />}
      </Box>
      {rest.map(text => <Text>{lead(pad)}<Text weight="semibold">{text}</Text></Text>)}
      {/* each status part takes its kind's colour, as the lister names its span */}
      {task.lines.status.map((text, k) => <Text>{lead(pad)}{(task.lines.status_parts[k] ?? []).flatMap(([start, end, kind], i) => [i ? ' ' : null,
        <Text dimColor={!PART_COLOR[kind]} color={PART_COLOR[kind]} weight={kind === 'owner' ? 'semibold' : undefined}>{text.slice(start, end)}</Text>])}</Text>)}
      {/* a row folds to its title, status and open questions; a question to the owner takes the owner's colour, the team's notes are dim */}
      {task.lines.notes.map((text, k) => (open || k < task.lines.questions) &&
        <Text>{lead(pad)}<Text color={text.startsWith('?') && !quiet(k) ? STATE_COLOR.owner : undefined} dimColor={quiet(k)}>{text}</Text></Text>)}
      {open && task.done.map(criterion => <Box flexDirection="row">{lead(pad)}<Text wrap="wrap">{criterion.line}</Text></Box>)}
      {open && task.closed.map(part => {
        const start = part.line.indexOf(`#${part.number} `)
        return <Box flexDirection="row">{lead(pad)}<Text color={STATE_COLOR[part.stopped ? 'stopped' : 'landed']}>{part.line.slice(0, start)}</Text>{numeral(part.number, 'subtle')}<Text> </Text>
          <Text wrap="wrap" dimColor strikethrough={part.stopped}>{part.line.slice(start + `#${part.number} `.length)}</Text></Box>
      })}
      {open && task.earlier > 0 && <Box flexDirection="row">{lead(pad)}<Text dimColor>{`+ ${task.earlier} earlier parts`}</Text></Box>}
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
    const { Box, Text, Button, Input, Markdown } = $.ui.resolve(event)
    const task = await read($, opened)
    if (task) return (
      <Box flexDirection="column">
        <Box flexDirection="row"><Button key="teamwork-back" plain onPress={() => void update($, opened, () => null)}>← Back</Button></Box>
        <Markdown text={task.text} />
      </Box>
    )
    const typed = await read($, query)
    let pattern: RegExp | undefined
    let invalid = ''
    try { pattern = typed ? new RegExp(typed, 'i') : undefined } catch (error) { invalid = String((error as Error).message ?? error) }
    const openTask = (number: number) => async () => {
      await update($, opened, () => ({ number, text: 'Reading…' }))
      const run = await $.process.run([`${$.plugin.root}/hooks/route-event.py`, 'task', String(number)], { cwd: session.startFolder, timeoutMs: 60000 })
        .catch((error: unknown) => ({ exitCode: 1, stdout: '', stderr: String(error) }))
      // Back may have been pressed during the read, or another number
      await update($, opened, old => old?.number === number ? { number, text: run.exitCode === 0 ? run.stdout : `Could not read #${number}: ${(run.stderr ?? '').trim() || `exit ${run.exitCode}`}` } : old)
    }
    const kept = new Set(await read($, folded))
    const context = { Box, Text, Button, searching: Boolean(pattern), folded: kept, openTask,
      toggle: (id: number) => () => void update($, folded, old => old.includes(id) ? old.filter(item => item !== id) : [...old, id]) }
    // a row an older module cannot draw says so instead of blanking the pane
    const safely = (row: BoardTask) => { try { return drawRow(context, row) } catch (error) { return <Text wrap="wrap" color="error">{`#${row?.number ?? '?'} could not be drawn: ${error}`}</Text> } }
    const [list, lines, error, done] = [await read($, board), await read($, summary), await read($, failure), await read($, loaded)]
    // a search matches a row's whole text, a question or decision cut to the width included
    const words = (row: BoardTask) => [...row.lines.title, ...row.lines.status, ...row.lines.notes, ...row.done.map(item => item.line), ...row.closed.map(part => part.line),
      ...(row.questions ?? []), ...(row.decided ?? []).map(item => item.decision)].join(' ')
    const shown = pattern ? list.filter(row => pattern!.test(words(row))) : list
    return (
      <Box flexDirection="column">
        <Box borderStyle="round" paddingX={1}>
          <Input key="teamwork-search" value={typed} placeholder="search by regex" onInput={(value: string) => void update($, query, () => value)} onSubmit={() => undefined} />
        </Box>
        {invalid ? <Text wrap="wrap" color="error">{`Not a regular expression, so every task shows: ${invalid}`}</Text> : null}
        {error === STALE ? <Text wrap="wrap" color="error" weight="semibold">{STALE}</Text>
          : error ? <Text wrap="wrap" color="error" weight="semibold">{`Board read failed${list.length > 0 ? ' (showing the last good board)' : ''}: ${error}`}</Text> : null}
        {!pattern && list.length > 0 && lines.map(line => <Text color={STATE_COLOR[line.kind]} weight={line.kind === 'count' ? 'semibold' : undefined}>{line.line}</Text>)}
        {!pattern && list.length > 0 && lines.length > 0 && <Text dimColor>{'─'.repeat(Math.max(layout.width, 8))}</Text>}
        {list.length === 0 && error ? null : list.length === 0 ? <Text dimColor>{done ? 'The board has no open tasks.' : 'No board read yet.'}</Text>
          : shown.length === 0 ? <Text dimColor>No task matches.</Text> : shown.map(safely)}
      </Box>
    )
  })
}
