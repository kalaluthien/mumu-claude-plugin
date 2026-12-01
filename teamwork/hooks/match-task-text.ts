import type { BoardTask } from '../types'

export type Spans = [number, number][]
// the matches of a pattern in each line of a block of wrapped lines that read as one text: a wrapped line's indent is dropped and a wrap reads as the one space it
// replaced, so a phrase matches at any pane width; `starts` says which later line opens a block of its own
export const spansOf = (lines: string[], starts: (line: string) => boolean, pattern: RegExp): Spans[] => {
  const found: Spans[] = lines.map(() => [])
  for (let from = 0; from < lines.length;) {
    let to = from + 1
    while (to < lines.length && !starts(lines[to])) to++
    const parts = lines.slice(from, to).map(line => line.trimStart())
    const begin = parts.map((_, k) => parts.slice(0, k).reduce((sum, part) => sum + part.length + 1, 0))
    for (const match of parts.join(' ').matchAll(pattern)) {
      if (match[0] === '') {  // an empty match keeps its task in the search and paints nothing
        if (!found[from].length) found[from].push([0, 0])
        continue
      }
      const [start, end] = [match.index!, match.index! + match[0].length]
      parts.forEach((part, k) => {
        const [a, b] = [Math.max(start, begin[k]), Math.min(end, begin[k] + part.length)]
        const indent = lines[from + k].length - part.length
        if (b > a) found[from + k].push([a - begin[k] + indent, b - begin[k] + indent])
      })
    }
    from = to
  }
  return found
}
// where a pattern matches in a task's lines: `hidden` is true when a match sits in text a folded task does not draw
export const matchesIn = (task: BoardTask, pattern: RegExp) => {
  const title = spansOf(task.lines.title, () => false, pattern)
  const status = spansOf(task.lines.status, () => true, pattern)
  const notes = spansOf(task.lines.notes, line => !line.startsWith(' '), pattern)
  const done = task.done.map(criterion => spansOf([criterion.line], () => true, pattern)[0])
  const closed = task.closed.map(part => spansOf([part.line], () => true, pattern)[0])
  const any = (found: Spans[]) => found.some(spans => spans.length > 0)
  // a decision or a question the lister cut to its width still counts, so a search finds the same tasks at any width; only the drawn part is painted
  const said = (text: string) => (text.match(pattern) ?? []).some(match => match !== '')
  const cut = (task.questions ?? []).some(said)
  const cutDecision = (task.decided ?? []).some(decision => said(decision.decision))
  const painted = (found: Spans[]) => found.some(spans => spans.some(([start, end]) => end > start))
  return { title, status, notes, done, closed, found: any(title) || any(status) || any(notes) || any(done) || any(closed) || cut || cutDecision,
           hidden: painted(notes.slice(task.lines.questions)) || painted(done) || painted(closed) || cutDecision }
}
