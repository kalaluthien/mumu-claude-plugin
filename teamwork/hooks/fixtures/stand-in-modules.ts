// Stand-ins for `claude-code` and the JSX runtime, loaded by a pane's render fixture under bun; as Claude Code does, a state write during a render is refused.
import { plugin } from 'bun'

export const store = new Map<string, unknown>()
let drawing = false
plugin({
  name: 'stand-ins',
  setup(build) {
    build.module('claude-code', () => ({
      loader: 'object',
      exports: {
        atom: (id: { key: string }, initial: unknown) => ({ key: id.key, initial }),
        read: async (_: unknown, entry: { key: string; initial: unknown }) => (store.has(entry.key) ? store.get(entry.key) : entry.initial),
        update: async (_: unknown, entry: { key: string; initial: unknown }, change: (old: unknown) => unknown) => {
          if (drawing) throw new Error('state.set: denied: it was made while ui.render is being dispatched, and drawing is pure')
          store.set(entry.key, change(store.has(entry.key) ? store.get(entry.key) : entry.initial))
        },
      },
    }))
    const jsx = (type: unknown, props: Record<string, unknown>, key?: string) => ({ type, props, key })
    build.module('react/jsx-dev-runtime', () => ({ loader: 'object', exports: { jsxDEV: jsx, Fragment: 'Fragment' } }))
    build.module('react/jsx-runtime', () => ({ loader: 'object', exports: { jsx, jsxs: jsx, Fragment: 'Fragment' } }))
  },
})

export const handlers: Record<string, (...args: any[]) => Promise<unknown>> = {}
export const on = (event: string, ...rest: any[]) => {
  handlers[[event, ...rest.slice(0, -1).map(argument => Object.values(argument)[0])].join(' ')] = rest[rest.length - 1]
  return { catch: () => undefined }
}
export const drawPane = async ($: object, props: object) => { drawing = true; try { return await handlers['ui.render Pane']($, { props }) } finally { drawing = false } }
