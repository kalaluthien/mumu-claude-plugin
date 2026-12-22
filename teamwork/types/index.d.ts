export type BoardLine = [text: string, kind: string][]
export type BoardTask = { number: number; state: 'owner' | 'parked' | 'blocked' | 'held' | 'ready'; ancestors: number[]; parts: boolean; lines: BoardLine[] }

declare module 'claude-code' {
  interface PluginState {
    teamwork: { board: BoardTask[]; counts: BoardLine[]; folded: number[]; failure: string; loaded: boolean; folder: string; dismissed: boolean }
  }
}
