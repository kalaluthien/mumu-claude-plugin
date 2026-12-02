import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { BoardTask } from '../types'
import { STATE_COLOR, drawRow } from './draw-task-row'
import { matchesIn } from './match-task-text'
import { begin, dismiss, layout, raisePane, readBoard, readName, remember, session, STALE, watch } from './watch-task-board'

// the tasks the manager folded, kept across redraws; every other is open, since the person reads the parts without a press
const folded = atom({ plugin: 'teamwork', key: 'folded' } as const, [] as number[])
// what the owner typed in the search box, a regular expression; empty is no search, which leaves the folds above as they were
const query = atom({ plugin: 'teamwork', key: 'query' } as const, '')
// the folds a person pressed during one search, kept apart from `folded` so emptying the box returns the folds as they were before it
const peeked = atom({ plugin: 'teamwork', key: 'peeked' } as const, [] as number[])
// the task whose Markdown the pane shows in place of the list, with the text read for it; null shows the list
const opened = atom({ plugin: 'teamwork', key: 'opened' } as const, null as { number: number; text: string } | null)

function first($: any, event: any, next: any) {
  void begin($).catch(() => { session.asked = false })  // a failed start must never fail the event it rode on
  return next(event)
}

export const register: Register = on => {
  // a reload of an unchanged module, or a compaction, may bring no session start, so the first of any of these events, or of a session start, starts the board watch
  on('session.compact', first)
  on('session.receive', first)
  on('turn.start', first)
  on('turn.complete', first)
  on('prompt.submit', first)
  on('tool.call', first)
  on('command.run', first)

  on('session.start', async ($, event, next) => {
    const started = await next(event)
    await remember($, event.cwd).catch(() => undefined)
    await begin($).catch(() => { session.asked = false })
    return started
  })

  // the manager runs raise-task-pane.py to open or bring forward its pane, since no event of the person's raises a pane they closed
  on('tool.call', { tool: 'Bash' }, async ($, event, next) => {
    const ran = await next(event)
    // a command that runs the script, alone or under python3, so a grep or git add that names it raises nothing
    if (/^\s*(?:python3?\s+)?\S*raise-task-pane\.py["']?\s*$/.test(String((event as any).command ?? ''))) {
      await begin($)
      await raisePane($)
    }
    return ran
  }).catch(($, event, next) => next(event))  // a failed raise must never fail the call

  // a session may take its manager name after it started, as a successor does
  on('command.run', { command: 'rename' }, async ($, event, next) => {
    const ran = await next(event)
    // a typed argument may land garbled, so a herdr name stands in unless the argument is already a manager name
    const typed = event.args.trim()
    const me = typed.endsWith('-manager') ? undefined : await readName($).catch(() => undefined)
    watch($, me?.stdout.trim() || typed)
    return ran
  }).catch(($, event, next) => next(event))  // a failed open must never fail the rename

  // the person closes the pane by its frame's x, and it stays closed until the next board change; an unload's close is a reload's, after which the pane opens again
  // each matcher names the pane id as a literal, watch-task-board.ts's PANE, since validate reads no imported value
  on('ui.close', { id: 'teamwork-tasks' }, async ($, event, next) => {
    const closed = await next(event)
    if (event.origin?.kind === 'person') await dismiss($).catch(() => undefined)
    return closed
  })

  on('ui.render', { component: 'Pane', requestId: 'teamwork-tasks' }, async ($, event) => {
    const width = event.props.bodyColumns
    if (width > 0 && width !== layout.width) {
      layout.width = width
      layout.relayout?.()
    }
    const { Box, Text, Button, Input, Markdown } = $.ui.resolve(event)
    const typed = await read($, query)
    let pattern: RegExp | undefined
    let invalid = ''
    try { pattern = typed ? new RegExp(typed, 'gi') : undefined } catch (error) { invalid = String((error as Error).message ?? error) }  // a bad pattern changes nothing and says so
    const flip = (old: number[], id: number) => old.includes(id) ? old.filter(item => item !== id) : [...old, id]
    // while a search is on a press flips the row on top of what the search opened, and leaves the folds the person kept untouched
    const searching = Boolean(typed)  // a box that holds text, whether or not it is a valid pattern
    // pressing a task's number reads its Markdown and shows it in place of the list
    const openTask = (number: number) => async () => {
      await update($, opened, () => ({ number, text: 'Reading…' }))
      const run = await $.process.run([`${$.plugin.root}/hooks/print-task-markdown.py`, String(number)], { cwd: session.startFolder, timeoutMs: 60000 }).catch((error: unknown) => ({ exitCode: 1, stdout: '', stderr: String(error) }))
      // Back may have been pressed during the read, or another number; the late text then has no view to fill
      await update($, opened, old => old?.number === number ? { number, text: run.exitCode === 0 ? run.stdout : `Could not read #${number}: ${(run.stderr ?? '').trim() || `exit ${run.exitCode}`}` } : old)
    }
    const context = {
      Box, Text, Button, pattern, searching, folded: new Set(await read($, folded)), pressed: new Set(await read($, peeked)), openTask,
      toggle: (id: number) => () => void (searching ? update($, peeked, old => flip(old, id)) : update($, folded, old => flip(old, id))),
    }
    // a row that cannot be drawn, such as one read by an older module from fields a newer lister dropped, says so instead of blanking the pane
    const safely = (task: BoardTask): JSX.Element => {
      try { return drawRow(context, task) } catch (error) { return <Text wrap="wrap" color="error">{`#${task?.number ?? '?'} could not be drawn: ${error}`}</Text> }
    }
    const task = await read($, opened)
    // the back control at the top left returns to the list, whose folds and search the atoms above kept
    if (task) return (
      <Box flexDirection="column">
        <Box flexDirection="row"><Button key="teamwork-back" plain onPress={() => void update($, opened, () => null)}>← Back</Button></Box>
        <Markdown text={task.text} />
      </Box>
    )
    const { rows: list, summary: lines, failure: error, loaded } = await readBoard($)
    const empty = loaded ? 'The board has no open tasks.' : 'No board read yet.'
    const shown = pattern ? list.filter(task => { try { return matchesIn(task, pattern!).found } catch { return true } }) : list
    return (
      <Box flexDirection="column">
        <Box borderStyle="round" paddingX={1}>
          <Input key="teamwork-search" value={typed} placeholder="search by regex" onInput={(value: string) => { void update($, peeked, () => []); void update($, query, () => value) }} onSubmit={() => undefined} />
        </Box>
        {invalid ? <Text wrap="wrap" color="error">{`Not a regular expression, so every task shows: ${invalid}`}</Text> : null}
        {error === STALE ? <Text wrap="wrap" color="error" weight="semibold">{STALE}</Text>
          : error ? <Text wrap="wrap" color="error" weight="semibold">{`Board read failed${list.length > 0 ? ' (showing the last good board)' : ''}: ${error}`}</Text> : null}
        {/* the summary answers at a look what waits on the owner, who does what, what is blocked and what landed; a search hides it, since it names no match */}
        {!pattern && list.length > 0 && lines.map(line => <Text color={STATE_COLOR[line.kind]} weight={line.kind === 'count' ? 'semibold' : undefined}>{line.line}</Text>)}
        {!pattern && list.length > 0 && lines.length > 0 && <Text dimColor>{'─'.repeat(Math.max(layout.width, 8))}</Text>}
        {list.length === 0 && error ? null : list.length === 0 ? <Text dimColor>{empty}</Text> : shown.length === 0 ? <Text dimColor>No task matches.</Text> : shown.map(safely)}
      </Box>
    )
  })
}
