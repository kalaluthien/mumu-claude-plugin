export type BoardTask = {
  number: number; title: string; group: 'owner' | 'working' | 'ready' | 'waiting' | 'parked'; asks: string[]; workers: [name: string, doing: string][]
  parent: number | null; root: number; done: number; waits: [number: number, state: string][]
}
// a choice the team made alone, `result` what a judge found of it, '' before that
export type LoneChoice = { ref: string; number: number; decision: string; undo: string; wrongIf: string; result: string; found: string }
export type Board = { read: string; listed: boolean; tasks: BoardTask[]; choices: LoneChoice[] }

declare module 'claude-code' {
  interface PluginState {
    teamwork: { board: Shaped<Board>; failure: string; folder: string; dismissed: boolean; tab: 'inbox' | 'goals'; marks: Record<string, boolean> }
  }
}
