import Lean.Data.Json
import proofs

abbrev Json := Lean.Json

/-! Replays model events, one JSON object per line on stdin, through `Proofs.step`, and prints one plain line per event the
model refuses (`refuse`), per record that breaks A2, written outside the tools (`breaks`), and per task,
change and session its final state (`final`). Board events of one commit share a `seq`; a state event the commit's own
cascade already made (a part stopped with its parent, a parent completed with its last part) is the model's, not a new write.
`import` and `legacy` records predate the tools and are kept as written. -/

open Proofs Std

structure Replay where
  world : World := {}
  seq : Int := -1
  moved : List Nat := []
  shas : HashMap String Nat := {}
  lines : Array String := #[]
  /-- Each trace comment's ref to the ref the model gave it, since a close's hold comments take refs the trace never had. -/
  refs : HashMap Ref Ref := {}

abbrev M := StateT Replay IO

def say (line : String) : M Unit := modify fun r => { r with lines := r.lines.push line }

def str (j : Json) (k : String) : Option String := (j.getObjValAs? String k).toOption
def num (j : Json) (k : String) : Nat := ((j.getObjValAs? Nat k).toOption).getD 0
def flag (j : Json) (k : String) : Bool := ((j.getObjValAs? Bool k).toOption).getD false
def nums (j : Json) (k : String) : List Nat := ((j.getObjValAs? (Array Nat) k).toOption).getD #[] |>.toList
def name (j : Json) (k : String) : Name := ((str j k).getD "").toList
def refOf : Json → Option Ref
  | .arr xs => match xs[0]?, xs[1]? with
    | some a, some b => match a.getNat?.toOption, b.getNat?.toOption with
      | some x, some y => some (x, y)
      | _, _ => none
    | _, _ => none
  | _ => none
def refAt (j : Json) (k : String) : Option Ref := (j.getObjVal? k).toOption.bind refOf
def refsAt (j : Json) (k : String) : Option (List Ref) :=
  match (j.getObjVal? k).toOption with
  | some (.arr xs) => some (xs.toList.filterMap refOf)
  | _ => none
def names (j : Json) (k : String) : Option (List Name) :=
  ((j.getObjValAs? (Array String) k).toOption).map fun xs => xs.toList.map String.toList

def writerOf (n : Name) : Writer := { name := n, role := strictRole n }

def sha (s : String) : M Nat := do
  let r ← get
  match r.shas[s]? with
  | some k => pure k
  | none =>
    let k := r.shas.size + 1
    set { r with shas := r.shas.insert s k }
    pure k

def stateWord : TState → String
  | TState.open => "open" | .completed => "completed" | .stopped => "stopped"

def stateOf : String → TState
  | "completed" => .completed | "stopped" => .stopped | _ => TState.open

def kindOf : String → Kind
  | "question" => .question | "report" => .report | "decision" => .decision | "event" => .event | _ => .note

def nameText (n : Name) : String := String.ofList n

def commentOf (j : Json) : Comment :=
  { kind := kindOf ((str j "kind").getD "note"), ref := (num j "task", num j "index"), author := name j "by",
    holders := names j "holders", decider := (str j "decider").map String.toList,
    asksOwner := str j "asks" == some "owner", answers := refsAt j "answers", again := refAt j "again",
    supersedes := refAt j "supersedes" }

/-- Runs EV for the line LABEL; on a refusal prints it and keeps the world. -/
def attempt (label : String) (ev : Event) : M Bool := do
  let r ← get
  match step r.world ev with
  | .ok w => set { r with world := w }; pure true
  | .error e => say s!"refuse {label}: {e}"; pure false

def setTask (n : Nat) (f : Task → Task) : M Unit :=
  modify fun r => { r with world := { r.world with board := r.world.board.insert n (f ((r.world.board[n]?).getD {})) } }

def stateNow (n : Nat) : M (Option TState) := do
  return ((← get).world.board[n]?).map (·.state)

/-- A commit's state event the cascade of an earlier event of that commit already made. -/
def consequence (n : Nat) (target : TState) : M Bool := do
  let r ← get
  return r.moved.contains n && (← stateNow n) == some target

def noteMoved (before : List (Nat × Option TState)) : M Unit := do
  let r ← get
  let changed := before.filterMap fun (n, s) => if (r.world.board[n]?).map (·.state) != s then some n else none
  set { r with moved := r.moved ++ changed }

def snapshot : M (List (Nat × Option TState)) := do
  let r ← get
  return r.world.board.toList.map fun (n, x) => (n, some x.state)

/-- Runs a board EV, then marks each task whose state it moved, so the commit's later state events read as its cascade. -/
def boardStep (label : String) (ev : Event) : M Unit := do
  let before ← snapshot
  let _ ← attempt label ev
  noteMoved before

def handle (i : Nat) (j : Json) : M Unit := do
  let e := (str j "e").getD ""
  let r ← get
  let seq : Int := ((j.getObjValAs? Int "seq").toOption).getD (-1)
  if seq != r.seq then set { r with seq := seq, moved := [] }
  let task := num j "task"
  let label := s!"{i} {e} " ++ (if (j.getObjVal? "change").toOption.isSome then s!"change {num j "change"}" else s!"#{task}")
  let w := writerOf (name j "by")
  match e with
  | "import" =>
    let st := stateOf ((str j "state").getD "")
    let ps := nums j "parts"
    let ds := nums j "depends"
    let cr := num j "criteria"
    setTask task fun x => { x with state := st, parts := ps, criteria := cr, depends := ds }
  | "file" =>
    boardStep label (.file task (nums j "parts") (num j "criteria") (nums j "depends") (num j "body") w)
  | "body" =>
    boardStep label (.edit task (nums j "parts") (num j "criteria") (num j "body") none (flag j "dropped") w)
  | "resolve" =>
    let target := stateOf ((str j "to").getD "completed")
    if (← consequence task target) then pure ()
    else boardStep label (.resolve task (target == .completed) w)
  | "reopen" =>
    if (← consequence task TState.open) then pure ()
    else boardStep label (.reopen task w)
  | "depends" => boardStep label (.depend task (nums j "depends") w)
  | "comment" =>
    let r ← get
    let moved (k : Ref) : Ref := (r.refs[k]?).getD k
    let c0 := commentOf j
    let c := { c0 with answers := c0.answers.map (·.map moved), again := c0.again.map moved, supersedes := c0.supersedes.map moved }
    let slot := ((r.world.board[task]?).elim 0 (·.comments.length)) + 1
    let kept ← if flag j "legacy" then do
        if (r.world.board[task]?).isSome then
          setTask task fun x => { x with comments := x.comments ++ [{ c with ref := (task, slot) }] }
        pure (r.world.board[task]?).isSome
      else attempt label (.comment task c w true)
    if kept then modify fun r => { r with refs := r.refs.insert (task, num j "index") (task, slot) }
  | "change" =>
    let n := num j "change"
    let br := name j "branch"
    let r ← get
    unless (r.world.branches[br]?).isSome do
      set { r with world := { r.world with branches := r.world.branches.insert br {} } }
    let _ ← attempt label (.change n br (name j "base") w)
  | "verdict" =>
    let _ ← attempt label (.verdict (num j "change") (← sha ((str j "sha").getD "")) (flag j "approve") true true none true)
  | "merge" =>
    let named ← sha ((str j "named").getD "")
    let head ← sha ((str j "head").getD "")
    let _ ← attempt label (.merge (num j "change") named head true true false true true none w (nums j "cites"))
  | "abandon" =>
    let _ ← attempt label (.abandon (num j "change") { name := "manager".toList, role := some .manager } true)
  | "record" =>
    let n := num j "change"
    let st := ((← get).world.changes[n]?).map (·.state)
    let shown := match st with | some CState.open => "OPEN" | some _ => "CLOSED" | none => "absent"
    if shown != (str j "state").getD "" then say s!"breaks {label} A2: the record says {(str j "state").getD ""}, the model {shown}"
  | "seen" =>
    let n := name j "name"
    if !live (← get).world n then
      modify fun r => { r with world := { r.world with sessions := r.world.sessions.insert n .live } }
  | "start" =>
    let n := name j "name"
    let manager := (str j "manager").map String.toList
    match roles.find? fun ro => String.ofList ro.word == (str j "role").getD "" with
    | none => say s!"refuse {label}: no such role"
    | some role =>
      if (← attempt label (.start n role (flag j "assigned") manager)) then
        let _ ← attempt label (.ready n)
  | "close" =>
    let _ ← attempt label (.close (name j "name") (name j "by") (flag j "force") !(flag j "live"))
  | "merge_call" =>
    let n := num j "change"
    match (← get).world.changes[n]? with
    | some c =>
      if !mayMerge (← get).world w c.branch (nums j "cites") then say s!"refuse {label}: only a worker on a branch it owns or citing a task it holds, or a session in no team, merges"
    | none => pure ()
  | other => say s!"refuse {i} {other}: no such event"

def holdersText : Option (List Name) → String
  | none => "none"
  | some [] => "-"
  | some ns => ",".intercalate (ns.map nameText)

def waitWord : Wait → String
  | .owner => "owner" | .parked => "parked" | .blocked => "blocked" | .held => "held" | .ready => "ready"

def changeWord : CState → String
  | CState.open => "open" | .merged => "merged" | .abandoned => "abandoned"

def sessionWord : SState → String
  | .starting => "starting" | .live => "live" | .closed => "closed"

def finals (w : World) : List String :=
  let tasks := (w.board.toList.toArray.qsort (fun a b => a.1 < b.1)).toList.map fun (n, x) =>
    let blocked (y : Task) := y.depends.any fun d => !isCompleted w.board d
    let parts := (x.parts.filter (isOpen w.board)).map fun p => (w.board[p]?).elim false blocked
    s!"final task {n} state={stateWord x.state} holders={holdersText (holders x.comments)} parked={if parked x.comments then 1 else 0} " ++
    s!"questions={(openQuestions x.comments).length} owner={if ownerAsked x.comments then 1 else 0} wait={waitWord (wait x.comments (blocked x) parts)}"
  let changes := (w.changes.toList.toArray.qsort (fun a b => a.1 < b.1)).toList.map fun (n, c) =>
    let ok := match c.landed with
      | some l => if approved c l then "1" else "0"
      | none => "-"
    s!"final change {n} state={changeWord c.state} verdicts={c.verdicts.length} approved={ok}"
  let sessions := (w.sessions.toList.map fun (n, s) => s!"final session {nameText n} state={sessionWord s}").toArray.qsort (· < ·)
  tasks ++ changes ++ sessions.toList

partial def readLines (h : IO.FS.Stream) (acc : Array String) : IO (Array String) := do
  let line ← h.getLine
  if line.isEmpty then pure acc else readLines h (acc.push (String.ofList (line.toList.filter (· != '\n'))))

def main : IO UInt32 := do
  let lines ← readLines (← IO.getStdin) #[]
  let mut r : Replay := {}
  let mut i := 0
  for line in lines do
    i := i + 1
    if line.isEmpty then continue
    match Lean.Json.parse line with
    | .error e => r := { r with lines := r.lines.push s!"refuse {i} unreadable: {e}" }
    | .ok j =>
      let ((), r') ← (handle i j).run r
      r := r'
  let out ← IO.getStdout
  for l in r.lines do out.putStrLn l
  for l in finals r.world do out.putStrLn l
  return 0
