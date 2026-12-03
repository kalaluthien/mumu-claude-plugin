#!/usr/bin/env bun
// Drive the task pane module's `session.start` handler on real git repositories, through stand-ins for `claude-code` and the JSX runtime: after a start in a
// repository that keeps a team board, a start in a nested repository with none keeps the board's folder, as does the first start after a module reload,
// whose board read runs there; a start in another repository with a board moves to it, and an event that comes while that start's folder is checked, after a
// reload, starts the change waiter in it; a start after the earlier folder was removed takes the new folder; with no earlier board the new folder is kept, from a runner standing in a folder with a board; a start whose state
// write fails still starts the change waiter.
// Prints `ok <case>` or `fail <case>: <the folder it kept>` per case, then `PASS pane folder` or `FAIL pane folder`; exit 1 on any failure.
// usage: bun teamwork/hooks/fixtures/replay-pane-folder.ts
import { handlers, on, store } from './stand-in-modules.ts'
import { mkdirSync, mkdtempSync, realpathSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'

if (process.argv.length > 2) {
  const asked = process.argv.slice(2).some(word => word === '-h' || word === '--help')
  ;(asked ? console.log : console.error)('usage: bun teamwork/hooks/fixtures/replay-pane-folder.ts')
  process.exit(asked ? 0 : 2)
}

const { register } = await import('../draw-task-pane.tsx')
const { session } = await import('../watch-task-board.ts')
register(on as any, {} as any)

const work = realpathSync(mkdtempSync(`${tmpdir()}/pane-folder-`))
const git = (cwd: string, ...args: string[]) => {
  const run = Bun.spawnSync(['git', '-c', 'user.name=probe', '-c', 'user.email=probe@example.com', ...args], { cwd })
  if (run.exitCode !== 0) throw new Error(run.stderr.toString())
  return run.stdout.toString().trim()
}
const repository = (path: string, board: boolean) => {
  mkdirSync(path, { recursive: true })
  git(path, 'init', '-q')
  if (board) git(path, 'update-ref', 'refs/teamwork-blackboard', git(path, 'commit-tree', git(path, 'mktree'), '-m', 'board'))
  return path
}
const first = repository(`${work}/first`, true)
const nested = repository(`${first}/nested`, false)
const other = repository(`${work}/other`, true)
const bare = repository(`${work}/bare`, false)
const plain = repository(`${work}/plain`, false)
git(nested, 'update-ref', 'refs/heads/main', git(nested, 'commit-tree', git(nested, 'mktree'), '-m', 'work'))  // a repository with refs, none a board's

process.chdir(repository(`${work}/own`, true))  // a read with no folder finds a board here, whatever folder the runner was called from

const reads: string[] = []  // the folder of each board read
const waits: string[] = []  // the folder each change waiter starts in
let during: (() => void) | undefined  // an event to send as the next `git` read runs
const $ = {
  plugin: { root: '/plugin' },
  session: { id: async () => 'probe' },
  ui: { panes: async () => [], open: async () => undefined, close: async () => undefined },
  clock: { after: () => ({ cancel: () => undefined }) },
  process: {
    run: async (argv: string[], options: { cwd?: string } = {}) => {
      if (argv[0] === 'git') {
        await Bun.sleep(5)  // a real `git` takes a while, in which an event runs
        during?.()
        during = undefined
        await Bun.sleep(5)
        const run = Bun.spawnSync(argv, { cwd: options.cwd })
        return { exitCode: run.exitCode, stdout: run.stdout.toString(), stderr: run.stderr.toString() }
      }
      if (argv[0].endsWith('list-sessions.py')) return { exitCode: 0, stdout: 'probe-manager\n', stderr: '' }
      reads.push(options.cwd ?? '')
      return { exitCode: 0, stdout: '{"shape":2,"summary":[],"rows":[]}', stderr: '' }
    },
    spawn: ({ cwd }: { cwd: string }) => {
      waits.push(cwd)
      return (async function* () { yield { text: 'start' }; await new Promise(() => undefined) })()
    },
  },
}
const start = async (cwd: string) => {
  await handlers['session.start']($, { cwd }, async () => ({}))
  await Bun.sleep(20)
}
const reload = () => Object.assign(session, { startFolder: undefined, asked: false, watching: false })

let failed = false
const step = (name: string, wanted: string) => {
  const kept = [session.startFolder, store.get('folder'), reads.at(-1)]
  const ok = kept[0] === wanted && kept[1] === wanted && (name !== 'reload-keeps-board' || kept[2] === wanted)
  failed ||= !ok
  console.log(ok ? `ok ${name}` : `fail ${name}: kept, saved and read ${kept.join(' ')}`)
}
await start(bare)
step('no-earlier-board', bare)
await start(plain)
step('no-earlier-board-moves', plain)
await start(first)
step('board-folder-taken', first)
await start(nested)
step('nested-keeps-board', first)
reload()
reads.length = 0
await start(nested)
step('reload-keeps-board', first)
await start(other)
step('other-board-moves', other)
reload()
waits.length = 0
during = () => void handlers['turn.start']($, {}, async () => ({}))
await start(first)
step('event-during-start', first)
if (waits.join() !== first) { failed = true; console.log(`fail event-during-start-waiter: waiters in ${waits.join(' ')}`) } else console.log('ok event-during-start-waiter')
rmSync(first, { recursive: true, force: true })
await start(bare)
step('removed-folder-left', bare)
reload()
waits.length = 0
const set = store.set.bind(store)
store.set = () => { store.set = set; throw new Error('state write refused') }
await start(plain)
if (waits.join() !== plain) { failed = true; console.log(`fail failed-write-watches: waiters in ${waits.join(' ')}`) } else console.log('ok failed-write-watches')
rmSync(work, { recursive: true, force: true })
console.log(`${failed ? 'FAIL' : 'PASS'} pane folder`)
process.exit(failed ? 1 : 0)
