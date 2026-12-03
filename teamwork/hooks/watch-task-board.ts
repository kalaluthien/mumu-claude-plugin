import { atom, read, update } from 'claude-code'

import type { BoardLine, BoardTask } from '../types'

export const PANE = 'teamwork-tasks'
const RETRY_MS = 120000
const board = atom({ plugin: 'teamwork', key: 'board' } as const, [] as BoardTask[])
// the lines above the tree that answer at a look what waits, who does what, what is blocked and what landed
const summary = atom({ plugin: 'teamwork', key: 'summary' } as const, [] as BoardLine[])
// why the last read failed, empty when it worked; shown so a failed read never looks like an empty board
const failure = atom({ plugin: 'teamwork', key: 'failure' } as const, '')
// whether a read has worked yet, so an empty board never looks like one not read
const loaded = atom({ plugin: 'teamwork', key: 'loaded' } as const, false)
// the session's start folder, kept in session state since a reload starts the module's variables over and the current folder may be a worktree removed since
const folder = atom({ plugin: 'teamwork', key: 'folder' } as const, '')
// whether the person closed the pane by its frame's x, so a reload that took the pane down leaves it closed until the next board change opens it
const dismissed = atom({ plugin: 'teamwork', key: 'dismissed' } as const, false)
// the ` ▾` or ` ▸` fold mark at a row's first line's end
export const FOLD = 2
// the row shape list-task-board.py's SHAPE states; a lister of another shape is newer than this module, which a session keeps until /reload-plugins
const SHAPE = 2
export const STALE = 'This pane is older than the board it reads: run /reload-plugins to draw it.'

// a manager's pane and its waiter, once per load
export const session = { startFolder: undefined as string | undefined, asked: false, watching: false }
// the pane body's width the rows are laid out for, 0 before the pane is drawn; a row laid out for another width wraps a word alone.
// Kept outside state, since a render may not write state, and read again on a clock tick, an event of its own
export const layout = { width: 0, relayout: undefined as (() => void) | undefined }

// the last start folder being settled, which a board watch an event starts meanwhile waits for, so its waiter and its reads take one folder
let remembering: Promise<unknown> = Promise.resolve()

// the session's start folder, for a board read after a reload
export async function remember($: any, cwd: string) {
  const kept = keep($, cwd)
  remembering = kept.catch(() => undefined)
  return kept
}

async function keep($: any, cwd: string) {
  // a session start that a reload brings carries the folder the session moved to, such as a nested repository with no board; keep the folder that has one
  if (!await holdsBoard($, cwd) && await holdsBoard($, session.startFolder || await read($, folder))) return
  session.startFolder = cwd
  await update($, folder, () => cwd)
}

// whether the git repository at `cwd` keeps a team board, the refs list-task-board.py reads
async function holdsBoard($: any, cwd: string | undefined) {
  if (!cwd) return false
  const run = await $.process.run(['git', 'for-each-ref', '--count=1', 'refs/teamwork-blackboard'], { cwd, timeoutMs: 10000 }).catch(() => undefined)
  return run?.exitCode === 0 && run.stdout.trim() !== ''
}

// the person closed the pane; the next board change opens it again
export async function dismiss($: any) {
  await update($, dismissed, () => true)
}

// what the pane draws from the last board read
export async function readBoard($: any) {
  return { rows: await read($, board), summary: await read($, summary), failure: await read($, failure), loaded: await read($, loaded) }
}

// unasked, so never with focus, which takes the prompt's keys; a pane still up, or one the person closed, is left as it is, so a reload takes no tab
async function openPane($: any) {
  if ((await $.ui.panes()).some((pane: { id: string }) => pane.id === PANE) || await read($, dismissed)) return
  await $.ui.open({ id: PANE, title: 'Tasks' })
}

// asked by the manager's raise-task-pane.py: open the pane even if the person closed it, and bring it forward by closing and opening it again,
// since a plain open leaves it behind and focus may take the prompt's keys
export async function raisePane($: any) {
  if (!session.watching) return
  await update($, dismissed, () => false)
  if ((await $.ui.panes()).some((pane: { id: string }) => pane.id === PANE)) await $.ui.close({ id: PANE })
  await $.ui.open({ id: PANE, title: 'Tasks' })
}

// this session's name, read with its id, since Claude Code sets CLAUDE_CODE_SESSION_ID only in a tool's shell, and without it list-sessions.py finds no session renamed after its start
export async function readName($: any) {
  return $.process.run([`${$.plugin.root}/skills/kick-off/scripts/list-sessions.py`, '--me'], { env: { CLAUDE_CODE_SESSION_ID: await $.session.id() } })
}

// the session's name decides whether it is a manager; a failed name read lets the next event ask again
// the read in flight, so a caller that needs its outcome, as the raise does, waits for the one an earlier event started
let starting: Promise<void> | undefined

export async function begin($: any) {
  if (session.asked) return starting
  session.asked = true
  starting = (async () => {
    await remembering
    session.startFolder ||= (await read($, folder)) || undefined
    const me = await readName($).catch(() => undefined)
    if (!me || me.exitCode !== 0) session.asked = false
    watch($, me?.stdout.trim() ?? '')  // outside a team's host no session is a manager
  })()
  return starting
}

export function watch($: any, name: string) {
  if (session.watching || !name.endsWith('-manager')) return
  session.watching = true
  const project = name.slice(0, -'-manager'.length)
  void openPane($).catch(() => undefined)
  // a failed read is tried again after a pause, since the next team change may be far off
  let retry: { cancel: () => void } | undefined
  // the reads started, so a read that a later one overtook leaves the board the later one drew
  let started = 0
  const load = async () => {
    retry?.cancel()
    const turn = ++started
    try {
      const width = layout.width
      const run = await $.process.run([`${$.plugin.root}/hooks/list-task-board.py`, project, '--json', '--pane', ...(width > FOLD ? ['--width', String(width - FOLD)] : [])],
        { cwd: session.startFolder, timeoutMs: 60000 })
      if (turn !== started) return  // a later read, for a new width or a new change, draws instead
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
      retry = $.clock.after(RETRY_MS, () => void load())
    } catch (error) {  // a failed read must not end the loop, whose end kills the waiter
      await update($, failure, () => `the board read failed: ${error}`).catch(() => undefined)
      retry = $.clock.after(RETRY_MS, () => void load())
    }
  }
  layout.relayout = () => { retry?.cancel(); retry = $.clock.after(0, () => void load()) }
  // a waiter that ends is said in the pane and started again, since the pane would otherwise keep a board no change rereads
  const wait = async () => {
    try {
      const waiter = $.process.spawn({ argv: [`${$.plugin.root}/hooks/wait-team-change.py`], cwd: session.startFolder })
      let changes = 0  // the waiter's first line comes at its start, every later one at a board change
      for await (const piece of waiter) {
        if (!('text' in piece)) break
        await load()
        if (changes++ === 0) continue
        // a board change opens a pane the person closed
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
