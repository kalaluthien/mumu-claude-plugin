import type { BoardTask } from '../types'
import { matchesIn, type Spans } from './match-task-text'

// one colour per state, the same on a row's mark and number, its status part and a summary line
export const STATE_COLOR: Record<string, string> = { owner: 'yellow', parked: '#ff8700', blocked: 'red', held: 'green', ready: '#c8c8c8', landed: 'green', stopped: '#c8c8c8' }
// a status part takes its state's colour; the holder is the held state's, the parts' count stays dim
export const PART_COLOR: Record<string, string | undefined> = { holder: STATE_COLOR.held, owner: STATE_COLOR.owner, parked: STATE_COLOR.parked, word: undefined, blocked: STATE_COLOR.blocked, progress: undefined }

// what a row's drawing needs from the pane: the surface's elements, the search, the folds and the presses
export type RowContext = {
  Box: any; Text: any; Button: any
  pattern: RegExp | undefined; searching: boolean; folded: Set<number>; pressed: Set<number>
  toggle: (number: number) => () => void; openTask: (number: number) => () => void
}

export function drawRow(context: RowContext, task: BoardTask): JSX.Element {
  const { Box, Text, Button, pattern, searching, folded, pressed, toggle, openTask } = context
  // a text with its matched spans on a yellow background, from one offset to another
  const lit = (text: string, spans: Spans, from = 0, to = text.length) => {
    const out: (string | JSX.Element)[] = []
    let at = from
    for (const [start, end] of spans) {
      const [a, b] = [Math.max(start, at), Math.min(end, to)]
      if (b <= a) continue
      if (a > at) out.push(text.slice(at, a))
      out.push(<Text backgroundColor="yellow" color="black">{text.slice(a, b)}</Text>)
      at = b
    }
    if (at < to) out.push(text.slice(at, to))
    return out
  }
  // a task's number as a button that opens the task, at offset AT of its line, only the characters a match covers on a yellow background
  const numeral = (number: number, line: string, at: number, spans: Spans, color?: string) => {
    const label = `#${number}`
    const marked = spans.map(([start, end]): [number, number] => [Math.max(start - at, 0), Math.min(end - at, label.length)]).filter(([start, end]) => end > start)
    const pieces: JSX.Element[] = []
    let from = 0
    for (const [start, end] of marked) {
      if (start > from) pieces.push(<Text color={color} weight="semibold">{label.slice(from, start)}</Text>)
      pieces.push(<Text backgroundColor="yellow" color="black" weight="semibold">{label.slice(start, end)}</Text>)
      from = end
    }
    if (from < label.length || !pieces.length) pieces.push(<Text color={color} weight="semibold">{label.slice(from)}</Text>)
    return <Button key={`open-${number}`} plain onPress={openTask(number)}>{pieces}</Button>
  }
  // the space after a number, yellow when a match runs over it
  const gap = (spans: Spans, at: number) => <Text backgroundColor={spans.some(([start, end]) => start <= at && end > at) ? 'yellow' : undefined}> </Text>
  const lead = (text: string) => <Text dimColor>{text}</Text>
  // a status line's parts take the colours of their kinds, as the lister names them
  const status = (line: string, parts: [number, number, string][], spans: Spans) =>
    parts.flatMap(([start, end, kind], k) => [k ? gap(spans, start - 1) : null,
      <Text dimColor={!PART_COLOR[kind]} color={PART_COLOR[kind]} weight={kind === 'owner' ? 'semibold' : undefined}>{lit(line, spans, start, end)}</Text>])
  // a question to the owner takes the owner's colour; a question the team answers and a manager's or a worker's decision are dim, as the lister marks them in `quiet`
  const note = (pad: string, line: string, k: number, spans: Spans) =>
    <Text>{lead(pad)}<Text color={line.startsWith('?') && !task.lines.quiet.includes(k) ? STATE_COLOR.owner : undefined} dimColor={task.lines.quiet.includes(k)}>{lit(line, spans)}</Text></Text>

  // a row as list-task-board.py lays it out for the pane: its guide, then each line it wrapped; the guide is drawn text, so the tree reads at any width it fits.
  // While a search is on, every match is a top-level row with no guide, and one whose match sits in folded text is open
  const found = pattern ? matchesIn(task, pattern) : undefined
  const [guide, pad] = pattern ? ['', '  '] : [task.guide, task.pad]
  const open = searching ? (!folded.has(task.number) || Boolean(found?.hidden)) !== pressed.has(task.number) : !folded.has(task.number)
  const more = Boolean(task.lines.notes.length > task.lines.questions || task.done.length || task.closed.length || task.earlier)
  const [first, ...rest] = task.lines.title
  const color = STATE_COLOR[task.state]
  // the title's first line is `<mark> #<number> <title>`: the mark and the number take the task's state colour
  const at = first.indexOf('#')
  const after = at + `#${task.number}`.length
  const spans = (kind: 'title' | 'status' | 'notes', k: number): Spans => found?.[kind][k] ?? []
  return (
    <Box flexDirection="column">
      <Box flexDirection="row">
        {lead(guide)}
        <Text color={color}>{lit(first, spans('title', 0), 0, at)}</Text>
        {/* the number's button and the space after it sit outside the title's Button, so its press area and highlight start at the title's first letter */}
        {numeral(task.number, first, at, spans('title', 0), color)}
        {gap(spans('title', 0), after)}
        <Button key={`row-${task.number}`} plain onPress={toggle(task.number)}><Text weight="semibold">{lit(first, spans('title', 0), after + 1)}</Text></Button>
        <Box flexGrow={1} />
        {more && <Button key={`fold-${task.number}`} plain dimColor label={open ? ' ▾' : ' ▸'} onPress={toggle(task.number)} />}
      </Box>
      {rest.map((line, k) => <Text>{lead(pad)}<Text weight="semibold">{lit(line, spans('title', k + 1))}</Text></Text>)}
      {task.lines.status.map((line, k) => <Text>{lead(pad)}{status(line, task.lines.status_parts[k] ?? [], spans('status', k))}</Text>)}
      {/* a task folds to its title, status and open questions; opened, it adds every decision newest first, what keeps it open, its criteria and its closed parts, all flat */}
      {task.lines.notes.map((line, k) => (open || k < task.lines.questions) && note(pad, line, k, spans('notes', k)))}
      {/* opened, each criterion, closed part and earlier count is a line of its own after the row's guide, so a wrapped one stays under its own text */}
      {open && task.done.map((criterion, k) => <Box flexDirection="row">{lead(pad)}<Text wrap="wrap">{lit(criterion.line, found?.done[k] ?? [])}</Text></Box>)}
      {/* closed parts newest first, each led by its mark and the time it closed, so what landed last stays in view */}
      {open && task.closed.map((part, k) => {
        const marked = found?.closed[k] ?? []
        const start = part.line.indexOf(`#${part.number} `)
        const head = start + `#${part.number} `.length
        const tone = STATE_COLOR[part.stopped ? 'stopped' : 'landed']
        return <Box flexDirection="row">{lead(pad)}<Text color={tone}>{lit(part.line, marked, 0, start)}</Text>{numeral(part.number, part.line, start, marked, 'subtle')}{gap(marked, head - 1)}
          <Text wrap="wrap" dimColor strikethrough={part.stopped}>{lit(part.line, marked, head)}</Text></Box>
      })}
      {open && task.earlier > 0 && <Box flexDirection="row">{lead(pad)}<Text dimColor>{`+ ${task.earlier} earlier parts`}</Text></Box>}
    </Box>
  )
}
