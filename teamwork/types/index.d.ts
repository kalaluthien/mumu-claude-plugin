export type BoardLine = { line: string; kind: string }
export type BoardTask = {
  number: number; title: string; url: string; state: 'owner' | 'parked' | 'blocked' | 'held' | 'ready'
  holder: string; wait: string; progress: string; done: { met: boolean | null; kind: string; name: string; line: string }[]; next: string; tasks: BoardTask[]
  guide: string; pad: string; home: number | null; ancestors: number[]
  lines: { title: string[]; status: string[]; status_parts: [number, number, string][][]; notes: string[]; questions: number; quiet: number[] }
  questions: string[]; decided: { decision: string }[]; blockers: { number: number; closed: boolean }[]
  closed: { number: number; title: string; url: string; stopped: boolean; time: string; line: string; blockers: { number: number; closed: boolean }[] }[]; earlier: number
}

declare module 'claude-code' {
  interface PluginState {
    teamwork: { board: BoardTask[]; summary: BoardLine[]; folded: number[]; query: string; peeked: number[]; opened: { number: number; text: string } | null; failure: string; loaded: boolean; folder: string; dismissed: boolean }
  }
}
