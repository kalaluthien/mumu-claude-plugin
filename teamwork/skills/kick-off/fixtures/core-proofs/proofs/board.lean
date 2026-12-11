import Std.Data.HashMap
import proofs.records

/-! The board's tasks (SM1) and the writes `board.py` makes of them: `file`, `edit_whole`, `resolve_whole`, `reopen_up`,
`depend` and a comment, each refused whole or kept whole, as one compare-and-swap commit keeps it (G3).
The recursion of `resolve_whole` and `reopen_up` is modelled by the set it reaches plus a check that the set is closed,
so a refusal stands for a walk the code would never end. -/

open Std

namespace Proofs

inductive TState | «open» | completed | stopped
  deriving DecidableEq, Repr, Inhabited

structure Task where
  state : TState := .open
  parts : List Nat := []
  criteria : Nat := 0
  depends : List Nat := []
  body : Nat := 0
  comments : List Comment := []
  deriving Repr, Inhabited

abbrev Board := HashMap Nat Task

def isOpen (b : Board) (n : Nat) : Bool := match b[n]? with | some x => x.state == .open | none => false
def isCompleted (b : Board) (n : Nat) : Bool := match b[n]? with | some x => x.state == .completed | none => false
def partsCompleted (b : Board) (ps : List Nat) : Bool := ps.all (isCompleted b)

/-- The tasks whose body names N as a part. -/
def listers (b : Board) (n : Nat) : List Nat :=
  b.toList.filterMap fun kx => if kx.2.parts.contains n then some kx.1 else none

/-- `board.parent_of`. -/
def parentOf (b : Board) (n : Nat) : Option Nat := (listers b n).head?

def setState (b : Board) (n : Nat) (s : TState) : Board :=
  match b[n]? with
  | some x => b.insert n { x with state := s }
  | none => b

def setAll (b : Board) (ns : List Nat) (s : TState) : Board := ns.foldl (fun b n => setState b n s) b

/-- N, then its ancestors by `parent_of`, as far as FUEL reaches. -/
def chainUp (b : Board) : Nat → Nat → List Nat
  | 0, n => [n]
  | f + 1, n => n :: match parentOf b n with
    | some p => chainUp b f p
    | none => []

/-- Every task that names a member of C as a part is in C. -/
def upClosed (b : Board) (c : List Nat) : Bool :=
  b.toList.all fun kx => !(kx.2.parts.any c.contains) || c.contains kx.1

/-- `reopen_up`: N and each closed task above it opened. -/
def reopenUp (b : Board) (n : Nat) : Option Board :=
  let c := chainUp b 64 n
  if upClosed b c then some (setAll b c .open) else none

/-- The open tasks below the frontier NS by open parts, as far as FUEL reaches. -/
def openBelow (b : Board) : Nat → List Nat → List Nat
  | 0, _ => []
  | f + 1, ns => ns ++ openBelow b f (ns.flatMap fun n => match b[n]? with
      | some x => x.parts.filter (isOpen b)
      | none => [])

/-- Every member of S is open and every open part of a member is a member. -/
def downClosed (b : Board) (s : List Nat) : Bool :=
  s.all fun t => match b[t]? with
    | some x => x.state == .open && x.parts.all fun p => !isOpen b p || s.contains p
    | none => false

def completeOne (b : Board) (n : Nat) : Board :=
  match b[n]? with
  | some x => if x.state == .open && partsCompleted b x.parts then setState b n .completed else b
  | none => b

/-- `resolve_whole`'s last step: a parent with no criterion completes with its last part, and so on up. -/
def autoUp (b : Board) : Nat → Nat → Board
  | 0, _ => b
  | f + 1, n => match parentOf b n with
    | some p => match b[p]? with
      | some y => if y.state == .open && y.criteria == 0 && partsCompleted b y.parts then autoUp (completeOne b p) f p else b
      | none => b
    | none => b

/-- `resolve_whole(n, completed)`. -/
def resolve (b : Board) (n : Nat) (completed : Bool) : Except String Board :=
  match b[n]? with
  | none => .error "no such task"
  | some x =>
    if x.state != .open then .error "the task is closed; reopen it first"
    else if completed then
      if partsCompleted b x.parts then .ok (autoUp (completeOne b n) 64 n)
      else .error "a part is not closed as completed"
    else
      let s := openBelow b 64 [n]
      if downClosed b s then .ok (setAll b s .stopped) else .error "the parts below do not end"

/-- `link_refusals` for a body naming PS as parts of N; a cycle through parts is left to the replay's case. -/
def partRefusals (b : Board) (n : Nat) (ps : List Nat) : List String :=
  (if ps.all (fun p => (b[p]?).isSome) then [] else ["a part does not exist"]) ++
  (if ps.contains n then ["a cycle: the task names itself"] else []) ++
  (if ps.all (fun p => (listers b p).all (· == n)) then [] else ["a part already has a parent"])

/-- `file`: a new open task N. -/
def file (b : Board) (n : Nat) (ps : List Nat) (criteria : Nat) (deps : List Nat) (body : Nat) : Except String Board :=
  if (b[n]?).isSome then .error "the number is taken"
  else match partRefusals b n ps ++ (if deps.all (fun d => (b[d]?).isSome) then [] else ["a dependency does not exist"]) with
    | [] => .ok (b.insert n { parts := ps, criteria := criteria, depends := deps, body := body })
    | r :: _ => .error r

/-- `edit_whole`: the new body, then a closed task that gained a part opens with its ancestors, and an open task whose
edit dropped every item left open completes. BASE is the body the writer read, checked inside the swap (G4). -/
def edit (b : Board) (n : Nat) (ps : List Nat) (criteria : Nat) (body : Nat) (base : Option Nat) (droppedCriteria : Bool) :
    Except String Board :=
  match b[n]? with
  | none => .error "no such task"
  | some x =>
    if base.isSome && base != some x.body then .error "the body changed since it was read"
    else match partRefusals b n ps with
      | r :: _ => .error r
      | [] =>
        let b1 := b.insert n { x with parts := ps, criteria := criteria, body := body }
        let gained := ps.any fun p => !x.parts.contains p
        let dropped := x.parts.any (fun p => !ps.contains p) || droppedCriteria
        if x.state != .open && gained then
          match reopenUp b1 n with
          | some b2 => .ok b2
          | none => .error "the parents above do not end"
        else if x.state == .open && dropped && !ps.isEmpty && criteria == 0 && partsCompleted b1 ps then
          .ok (autoUp (completeOne b1 n) 64 n)
        else .ok b1

def reopen (b : Board) (n : Nat) : Except String Board :=
  if (b[n]?).isSome then
    match reopenUp b n with
    | some b' => .ok b'
    | none => .error "the parents above do not end"
  else .error "no such task"

def depend (b : Board) (n : Nat) (deps : List Nat) : Except String Board :=
  match b[n]? with
  | none => .error "no such task"
  | some x =>
    if !deps.all (fun d => (b[d]?).isSome) then .error "a dependency does not exist"
    else if deps.contains n then .error "a cycle: the task waits on itself"
    else .ok (b.insert n { x with depends := deps })

/-- The comment at R, as `stored` names it. -/
def findComment (b : Board) (r : Ref) : Option Comment :=
  (b[r.1]?).bind fun x => x.comments.find? (·.ref == r)

def rootOf (b : Board) : Nat → Nat → Nat
  | 0, n => n
  | f + 1, n => match parentOf b n with
    | some p => rootOf b f p
    | none => n

def isOwnerDecider (c : Comment) : Bool := deciderRole (c.decider.getD []) == .owner

/-- Whether a decision in N's root tree already supersedes R. -/
def supersededIn (b : Board) (n : Nat) (r : Ref) : Bool :=
  b.toList.any fun kx => rootOf b 64 kx.1 == rootOf b 64 n && kx.2.comments.any fun d => d.kind == .decision && d.supersedes == some r

/-- `model.decision_refusals` of a decision C on task N. -/
def decisionRefusals (b : Board) (n : Nat) (c : Comment) : List String :=
  let cs := (b[n]?).elim [] Task.comments
  let qs := questions cs
  let answered := (c.answers.getD []).flatMap fun r =>
    match qs.find? (·.links.contains r) with
    | some q => if q.ask.asksOwner && !isOwnerDecider c then ["an owner question needs the owner's decision"] else []
    | none => ["`--answers` names no question of the task"]
  let superseded := match c.supersedes with
    | none => []
    | some r => (match findComment b r with
      | some e =>
        if e.kind == .decision && rootOf b 64 r.1 == rootOf b 64 n then
          (if isOwnerDecider e && !isOwnerDecider c then ["only the owner supersedes the owner"] else [])
        else ["`--supersedes` names no decision in the tree"]
      | none => ["`--supersedes` names no decision in the tree"]) ++
      (if supersededIn b n r then ["the target is superseded already"] else [])
  answered ++ superseded

/-- `write_comment`: C as N's next comment, its ref the next index (G2). -/
def post (b : Board) (n : Nat) (c : Comment) : Except String Board :=
  match b[n]? with
  | none => .error "no such task"
  | some x => .ok (b.insert n { x with comments := x.comments ++ [{ c with ref := (n, x.comments.length + 1) }] })

/-! Invariants. -/

/-- A closed task's parts are closed, a completed one's completed, and every part exists (G5). -/
def PartsClosed (b : Board) : Prop :=
  ∀ (t : Nat) (x : Task), b[t]? = some x → ∀ p ∈ x.parts, ∃ y : Task, b[p]? = some y ∧
    (x.state ≠ .open → y.state ≠ .open) ∧ (x.state = .completed → y.state = .completed)

/-- A task has one parent (G9). -/
def OneParent (b : Board) : Prop :=
  ∀ (t u : Nat) (x y : Task) (p : Nat), b[t]? = some x → b[u]? = some y → p ∈ x.parts → p ∈ y.parts → t = u

/-- Comment refs are `<t>#comment-1` … in order (G2). -/
def Contiguous (b : Board) : Prop :=
  ∀ (t : Nat) (x : Task), b[t]? = some x → x.comments.map (·.ref) = (List.range x.comments.length).map fun i => (t, i + 1)

/-- Every decision's superseded target is a decision on the board, and an owner's only when the superseder is the owner (SM5). -/
def OwnerKept (b : Board) : Prop :=
  ∀ (t : Nat) (x : Task), b[t]? = some x → ∀ d ∈ x.comments, d.kind = .decision → ∀ r : Ref, d.supersedes = some r →
    ∃ e, findComment b r = some e ∧ e.kind = .decision ∧ (isOwnerDecider e = true → isOwnerDecider d = true)

structure BoardInv (b : Board) : Prop where
  partsClosed : PartsClosed b
  oneParent : OneParent b
  contiguous : Contiguous b
  ownerKept : OwnerKept b

end Proofs
