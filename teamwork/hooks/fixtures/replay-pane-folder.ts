#!/usr/bin/env bun
// Drive the task pane module's `session.start` handler through stand-ins for `claude-code` and the JSX runtime: the first start's folder is the one the
// board is read and the change waiter started in, a later start in another folder keeps it, as does the first start after a module reload, whose board
// read runs there; a start whose state write fails still starts the change waiter in its folder.
// Prints `ok <case>` or `fail <case>: <the folder it kept>` per case, then `PASS pane folder` or `FAIL pane folder`; exit 1 on any failure.
// usage: bun teamwork/hooks/fixtures/replay-pane-folder.ts
import { handlers, on, store } from './stand-in-modules.ts'

if (process.argv.length > 2) {
  const asked = process.argv.slice(2).some(word => word === '-h' || word === '--help')
  ;(asked ? console.log : console.error)('usage: bun teamwork/hooks/fixtures/replay-pane-folder.ts')
  process.exit(asked ? 0 : 2)
}

const { register, session } = await import('../draw-task-pane.tsx')
register(on as any, {} as any)

const reads: string[] = []  // the folder of each board read
const waits: string[] = []  // the folder each change waiter starts in
const $ = {
  plugin: { root: '/plugin' },
  session: { id: async () => 'probe' },
  ui: { panes: async () => [], open: async () => undefined, close: async () => undefined },
  clock: { after: () => ({ cancel: () => undefined }) },
  process: {
    run: async (argv: string[], options: { cwd?: string } = {}) => {
      if (argv[1] === 'name') return { exitCode: 0, stdout: 'probe-manager\n', stderr: '' }
      reads.push(options.cwd ?? '')
      return { exitCode: 0, stdout: '{"shape":4,"read":"09:00","listed":true,"tasks":[]}', stderr: '' }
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
const step = (name: string, wanted: string, read = false) => {
  const kept = [session.startFolder, store.get('folder'), read ? reads.at(-1) : wanted, waits.at(-1)]
  const ok = kept.every(folder => folder === wanted)
  failed ||= !ok
  console.log(ok ? `ok ${name}` : `fail ${name}: kept, saved, read and waited in ${kept.join(' ')}`)
}
await start('/first')
step('first-start-taken', '/first', true)
await start('/nested')
step('later-start-keeps', '/first')
reload()
reads.length = 0
await start('/nested')
step('reload-keeps', '/first', true)
reload()
store.delete('folder')
const set = store.set.bind(store)
store.set = () => { store.set = set; throw new Error('state write refused') }
await start('/plain')
if (waits.at(-1) !== '/plain') { failed = true; console.log(`fail failed-write-watches: waiters in ${waits.join(' ')}`) } else console.log('ok failed-write-watches')
console.log(`${failed ? 'FAIL' : 'PASS'} pane folder`)
process.exit(failed ? 1 : 0)
