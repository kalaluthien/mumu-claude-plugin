import proofs.invariants
import proofs.landing

/-! The team's world: the board, the change records, the sessions (SM8) and the branches and worktrees (SM9), moved by one
event at a time. `run` keeps each event the step accepts and drops each it refuses, as a refused write posts nothing (G3).
`handWrite` is a change record written outside teamwork, which A2 assumes never happens. -/

open Std

namespace Proofs

inductive SState | starting | live | closed
  deriving DecidableEq, Repr, Inhabited

structure Branch where
  worktree : Bool := false
  landed : Bool := true
  deriving Repr, Inhabited

structure World where
  board : Board := {}
  changes : Changes := {}
  sessions : HashMap Name SState := {}
  branches : HashMap Name Branch := {}

inductive Event
  | file (n : Nat) (parts : List Nat) (criteria : Nat) (depends : List Nat) (body : Nat) (w : Writer)
  | edit (n : Nat) (parts : List Nat) (criteria body : Nat) (base : Option Nat) (droppedCriteria : Bool) (w : Writer)
  | resolve (n : Nat) (completed : Bool) (w : Writer)
  | reopen (n : Nat) (w : Writer)
  | depend (n : Nat) (depends : List Nat) (w : Writer)
  | comment (n : Nat) (c : Comment) (w : Writer) (quoted : Bool)
  | change (n : Nat) (branch base : Name) (w : Writer)
  | verdict (n sha : Nat) (approve atTip baseHolds : Bool) (since : Option Nat) (docs : Bool)
  | merge (n named head : Nat) (sameDiff ancestor movedBack clean pushOk : Bool) (earlier : Option Nat) (w : Writer) (cited : List Nat)  -- CITED: the tasks its record cites
  | abandon (n : Nat) (w : Writer) (reason : Bool)
  | handWrite (n : Nat) (c : Change)
  | ownerStart (name : Name)
  | start (name : Name) (kickoff : Role) (hasTask : Bool) (manager : Option Name)
  | ready (name : Name)
  | close (name closer : Name) (force exited : Bool)  -- EXITED: the session was seen gone within the wait
  | addWorktree (name branch : Name)
  | commit (branch : Name)
  | removeWorktree (name : Name) (clean inside : Bool)

/-- An event teamwork's own tools make. -/
def Event.tool : Event → Bool
  | .handWrite .. => false
  | _ => true

def onBoard (w : World) : Except String Board → Except String World
  | .ok b => .ok { w with board := b }
  | .error e => .error e

def onChanges (w : World) : Except String Changes → Except String World
  | .ok cs => .ok { w with changes := cs }
  | .error e => .error e

def gate (k : WriteKind) (wr : Writer) (r : Except String Board) : Except String Board :=
  if may k wr.role then r else .error "the role may not write this"

def live (w : World) (n : Name) : Bool := w.sessions[n]? == some .live

/-- `rules.MAY` for `merge`: `mayLand`, or a worker holding an open task the change cites, as on a handoff. -/
def mayMerge (w : World) (wr : Writer) (branch : Name) (cited : List Nat) : Bool :=
  mayLand wr branch || match wr.role with
    | some .worker => cited.any fun t => (w.board[t]?).any fun x => x.state == .open && ((holders x.comments).getD []).contains wr.name
    | _ => false

/-- close-session's wait: an open task whose recorded holders name N has an open question. -/
def waitsOnQuestion (w : World) (n : Name) : Bool :=
  w.board.toList.any fun kx => kx.2.state == .open && ((holders kx.2.comments).getD []).contains n &&
    !(openQuestions kx.2.comments).isEmpty

/-- remove-worktree: each branch the name owns leaves its worktree, and goes when it holds no unlanded commit. -/
def removeOwned (bs : HashMap Name Branch) (owned : List (Name × Branch)) : HashMap Name Branch :=
  owned.foldl (fun bs kb => if kb.2.landed then bs.erase kb.1 else bs.insert kb.1 { kb.2 with worktree := false }) bs

/-- D1: use-session's close of N by CLOSER drops N from the holders of each open task that names it, by a hold comment. -/
def release (closer n : Name) (t : Nat) (x : Task) : Task :=
  if x.state == .open && ((holders x.comments).getD []).contains n then
    { x with comments := x.comments ++ [{ kind := .event, ref := (t, x.comments.length + 1), author := closer,
                                          holders := some (((holders x.comments).getD []).filter (· != n)) }] }
  else x

/-- D5: the open changes on a branch the removal deleted end abandoned. -/
def dropRemoved (before after : HashMap Name Branch) (_ : Nat) (c : Change) : Change :=
  if c.state == .open && (before[c.branch]?).isSome && !(after[c.branch]?).isSome then { c with state := .abandoned } else c

def commentRefusals (b : Board) (n : Nat) (c : Comment) (wr : Writer) (quoted : Bool) : List String :=
  (if c.holders.isSome && !isOpen b n then ["a closed task takes no holders"] else []) ++
  gateRefusals wr c quoted ++ parkRefusals ((b[n]?).elim [] Task.comments) c ++
    (if c.kind == .decision then decisionRefusals b n c else [])

def step (w : World) : Event → Except String World
  | .file n ps cr ds body wr => onBoard w (gate .file wr (file w.board n ps cr ds body))
  | .edit n ps cr body base dc wr => onBoard w (gate .edit wr (edit w.board n ps cr body base dc))
  | .resolve n c wr => onBoard w (gate .resolve wr (resolve w.board n c))
  | .reopen n wr => onBoard w (gate .reopen wr (reopen w.board n))
  | .depend n ds wr => onBoard w (gate .depend wr (depend w.board n ds))
  | .comment n c wr q =>
    let c := { c with author := wr.name }
    match commentRefusals w.board n c wr q with
    | [] => onBoard w (post w.board n c)
    | r :: _ => .error r
  | .change n br base wr =>
    if !mayLand wr br then .error "only a worker on a branch it owns, or a session in no team, files a change"
    else onChanges w (fileChange w.changes n br base (w.branches[br]?).isSome)
  | .verdict n sha ap tip held since docs => onChanges w (verdict w.changes n sha ap tip held since docs)
  | .merge n named head sd an mb cl po ea wr cited =>
    if !((w.changes[n]?).any fun c => mayMerge w wr c.branch cited) then .error "only a worker on a branch it owns or citing a task it holds, or a session in no team, merges"
    else match merge w.changes n named head sd an mb cl po ea with
    | .ok cs =>
      let landedTip := (cs[n]?).any fun c => c.landed == some head
      let br := (cs[n]?).elim [] Change.branch
      .ok { w with changes := cs,
                   branches := if landedTip then (match w.branches[br]? with
                     | some x => w.branches.insert br { x with landed := true }
                     | none => w.branches) else w.branches }
    | .error e => .error e
  | .abandon n wr r => onChanges w (abandon w.changes n wr r)
  | .handWrite n c => .ok { w with changes := w.changes.insert n c }
  | .ownerStart n =>
    if w.sessions[n]? == some .live || w.sessions[n]? == some .starting then .error "a session of that name lives"
    else .ok { w with sessions := w.sessions.insert n .live }
  | .start n role hasTask manager =>
    if w.sessions[n]? == some .live || w.sessions[n]? == some .starting then .error "a session of that name lives"
    else if strictRole n != some role then .error "the name's role is not the kick-off's"
    else if role == .worker && !hasTask then .error "a worker starts on a task url"
    else if role != .manager && !(manager.any (live w)) then .error "no live manager"
    else .ok { w with sessions := w.sessions.insert n .starting }
  | .ready n =>
    if w.sessions[n]? == some .starting then .ok { w with sessions := w.sessions.insert n .live }
    else .error "no session starting under that name"
  | .close n closer force exited =>
    if closer != n && !force && waitsOnQuestion w n then .error "it waits on an open question; --force closes it"
    else if !exited then .error "it is still live after the wait; nothing closed"
    else .ok { w with sessions := w.sessions.insert n .closed, board := w.board.map (release closer n) }
  | .addWorktree name br =>
    if !owns name br then .error "the branch is not the name's own"
    else match w.branches[br]? with
    | some x => if !x.landed then .error "the branch holds unlanded commits"
                else .ok { w with branches := w.branches.insert br { worktree := true, landed := true } }
    | none => .ok { w with branches := w.branches.insert br { worktree := true, landed := true } }
  | .commit br =>
    match w.branches[br]? with
    | some x => .ok { w with branches := w.branches.insert br { x with landed := false } }
    | none => .error "no such branch"
  | .removeWorktree n clean inside =>
    if live w n then .error "its session lives; close it first"
    else if !clean then .error "the worktree is not clean"
    else if inside then .error "removing from inside the worktree"
    else
      let bs := removeOwned w.branches (w.branches.toList.filter fun kb => owns n kb.1)
      .ok { w with branches := bs, changes := w.changes.map (dropRemoved w.branches bs) }

def apply (w : World) (e : Event) : World :=
  match step w e with
  | .ok w' => w'
  | .error _ => w

def run (es : List Event) : World := es.foldl apply {}

/-! What every reachable world keeps. -/

theorem onBoard_board {w w' : World} {r : Except String Board} (h : onBoard w r = .ok w') : r = .ok w'.board := by
  unfold onBoard at h
  split at h
  · cases h; rfl
  · cases h

theorem gate_ok {k : WriteKind} {wr : Writer} {r : Except String Board} {b : Board} (h : gate k wr r = .ok b) : r = .ok b := by
  unfold gate at h
  split at h
  · exact h
  · cases h

theorem onChanges_board {w w' : World} {r : Except String Changes} (h : onChanges w r = .ok w') : w'.board = w.board := by
  unfold onChanges at h
  split at h
  · cases h; rfl
  · cases h

theorem onChanges_changes {w w' : World} {r : Except String Changes} (h : onChanges w r = .ok w') : r = .ok w'.changes := by
  unfold onChanges at h
  split at h
  · cases h; rfl
  · cases h

/-- A close's hold comments keep `BoardInv`: no task's state or parts move, and each comment lands at its task's next ref, no decision. -/
theorem release_inv {b : Board} (hi : BoardInv b) (closer n : Name) : BoardInv (b.map (release closer n)) := by
  have hget : ∀ t, (b.map (release closer n))[t]? = (b[t]?).map (release closer n t) := fun t => Std.HashMap.getElem?_map
  have hsp : ∀ t x, (release closer n t x).state = x.state ∧ (release closer n t x).parts = x.parts := by
    intro t x; unfold release; split <;> simp
  have hs : StatesSame b (b.map (release closer n)) := by
    intro t; rw [hget]; cases b[t]? <;> simp [hsp]
  have hp : PartsSame b (b.map (release closer n)) := by
    intro t; rw [hget]; cases b[t]? <;> simp [hsp]
  have keep : ∀ r e, findComment b r = some e → findComment (b.map (release closer n)) r = some e := by
    intro r e he
    rw [findComment_eq] at he ⊢
    rw [hget]
    cases hb : b[r.1]? with
    | none => simp [hb] at he
    | some x =>
      simp only [hb, Option.map_some, Option.bind_some] at he ⊢
      unfold release
      split
      · simp [List.find?_append, he]
      · exact he
  refine ⟨partsClosed_of_same hs hi.partsClosed, oneParent_of_same hp hi.oneParent, ?_, ?_⟩
  · intro t z hz
    rw [hget] at hz
    obtain ⟨x, hx, ex⟩ := map_some_inv hz
    subst ex
    have := hi.contiguous t x hx
    unfold release
    split
    · simp [List.range_succ, this]
    · exact this
  · intro t z hz d hd hk r hr
    rw [hget] at hz
    obtain ⟨x, hx, ex⟩ := map_some_inv hz
    subst ex
    have hd' : d ∈ x.comments := by
      unfold release at hd
      split at hd
      · simp only [List.mem_append, List.mem_singleton] at hd
        rcases hd with hd | hd
        · exact hd
        · subst hd; simp at hk
      · exact hd
    obtain ⟨e, he, hek, ho⟩ := hi.ownerKept t x hx d hd' hk r hr
    exact ⟨e, keep r e he, hek, ho⟩

theorem step_board {w w' : World} {e : Event} (hi : BoardInv w.board) (h : step w e = .ok w') : BoardInv w'.board := by
  cases e with
  | file n ps cr ds body wr => exact file_inv hi (gate_ok (onBoard_board h))
  | edit n ps cr body base dc wr => exact edit_inv hi (gate_ok (onBoard_board h))
  | resolve n c wr => exact resolve_inv hi (gate_ok (onBoard_board h))
  | reopen n wr => exact reopen_inv hi (gate_ok (onBoard_board h))
  | depend n ds wr => exact depend_inv hi (gate_ok (onBoard_board h))
  | comment n c wr q =>
    simp only [step] at h
    split at h
    · rename_i hr
      refine post_inv hi (fun hk => ?_) (onBoard_board h)
      unfold commentRefusals at hr
      simp only [List.append_eq_nil_iff] at hr
      simp at hk
      simpa [hk] using hr.2
    · cases h
  | change =>
    simp only [step] at h
    split at h
    · cases h
    · exact (onChanges_board h) ▸ hi
  | verdict => exact (onChanges_board h) ▸ hi
  | merge n named head sd an mb cl po ea wr =>
    simp only [step] at h
    split at h
    · cases h
    · split at h
      · cases h; exact hi
      · cases h
  | abandon => exact (onChanges_board h) ▸ hi
  | handWrite => simp only [step] at h; cases h; exact hi
  | ownerStart => simp only [step] at h; split at h <;> (try cases h) ; exact hi
  | start => simp only [step] at h; split at h <;> (try cases h) <;> split at h <;> (try cases h) <;> split at h <;> (try cases h) <;> split at h <;> (try cases h); exact hi
  | ready => simp only [step] at h; split at h <;> (try cases h); exact hi
  | close => simp only [step] at h; split at h <;> (try split at h) <;> (try cases h); exact release_inv hi _ _
  | addWorktree => simp only [step] at h; split at h <;> (try split at h) <;> (try split at h) <;> (try cases h) <;> exact hi
  | commit => simp only [step] at h; split at h <;> (try cases h); exact hi
  | removeWorktree =>
    simp only [step] at h; split at h <;> (try cases h) <;> split at h <;> (try cases h) <;> split at h <;> (try cases h); exact hi

theorem empty_inv : BoardInv ({} : Board) where
  partsClosed := fun t x h => by simp at h
  oneParent := fun t _ x _ _ h => by simp at h
  contiguous := fun t x h => by simp at h
  ownerKept := fun t x h => by simp at h

theorem apply_board {w : World} (hi : BoardInv w.board) (e : Event) : BoardInv (apply w e).board := by
  unfold apply
  split
  · rename_i w' h; exact step_board hi h
  · exact hi

/-- G2, G5, G9, SM1, SM5: every reachable board keeps `BoardInv`, whatever else the trace holds, a hand-written change record included. -/
theorem board_inv (es : List Event) : BoardInv (run es).board := by
  unfold run
  suffices ∀ (w : World), BoardInv w.board → BoardInv (es.foldl apply w).board from this {} empty_inv
  induction es with
  | nil => intro w h; exact h
  | cons e es ih => intro w h; exact ih _ (apply_board h e)

theorem step_changes {w w' : World} {e : Event} (ht : e.tool = true) (hi : ChangesInv w.changes) (h : step w e = .ok w') :
    ChangesInv w'.changes := by
  cases e with
  | change =>
    simp only [step] at h
    split at h
    · cases h
    · exact fileChange_inv hi (onChanges_changes h)
  | verdict => exact verdict_inv hi (onChanges_changes h)
  | abandon => exact abandon_inv hi (onChanges_changes h)
  | merge n named head sd an mb cl po ea wr =>
    simp only [step] at h
    split at h
    · cases h
    · split at h
      · rename_i cs hm; cases h; exact merge_inv hi hm
      · cases h
  | handWrite => cases ht
  | file | edit | resolve | reopen | depend =>
    simp only [step, onBoard] at h; split at h <;> (try cases h) <;> exact hi
  | comment =>
    simp only [step] at h; split at h
    · simp only [onBoard] at h; split at h <;> (try cases h) <;> exact hi
    · cases h
  | ownerStart => simp only [step] at h; split at h <;> (try cases h) ; exact hi
  | start => simp only [step] at h; split at h <;> (try cases h) <;> split at h <;> (try cases h) <;> split at h <;> (try cases h) <;> split at h <;> (try cases h); exact hi
  | ready => simp only [step] at h; split at h <;> (try cases h); exact hi
  | close => simp only [step] at h; split at h <;> (try split at h) <;> (try cases h); exact hi
  | addWorktree => simp only [step] at h; split at h <;> (try split at h) <;> (try split at h) <;> (try cases h) <;> exact hi
  | commit => simp only [step] at h; split at h <;> (try cases h); exact hi
  | removeWorktree =>
    simp only [step] at h; split at h <;> (try cases h) <;> split at h <;> (try cases h) <;> split at h <;> (try cases h)
    intro m d hd
    simp only [Std.HashMap.getElem?_map] at hd
    obtain ⟨c, hc, ec⟩ := map_some_inv hd
    subst ec
    have ok := hi m c hc
    unfold dropRemoved
    split
    · rename_i hcond
      have hop : c.state = .open := by simp only [Bool.and_eq_true, beq_iff_eq] at hcond; exact hcond.1.1
      exact ChangeOk.mk (fun e => by simp at e) (fun e => by simp at e) (fun _ => (ok.1 hop).1)
    · exact ok

/-- G10, G14, D3: in a trace of teamwork's own events every change record is merged at most once, of an approved sha
or of a judged sha a merge commit already named. -/
theorem changes_inv (es : List Event) (ht : ∀ e ∈ es, e.tool = true) : ChangesInv (run es).changes := by
  unfold run
  suffices ∀ (w : World), ChangesInv w.changes → ChangesInv (es.foldl apply w).changes from
    this {} (fun n c h => by simp at h)
  induction es with
  | nil => intro w h; exact h
  | cons e es ih =>
    intro w h
    apply ih (fun e' he' => ht e' (List.mem_cons_of_mem _ he'))
    unfold apply
    split
    · rename_i w' hs; exact step_changes (ht e List.mem_cons_self) h hs
    · exact h

/-! Each session and worktree step's promise. -/

/-- G19, A6: a start refuses a live name, a name of another role, a worker with no task, and a worker or sentinel with no live manager. -/
theorem start_refusals {w w' : World} {n : Name} {role : Role} {task : Bool} {m : Option Name}
    (h : step w (.start n role task m) = .ok w') :
    w.sessions[n]? ≠ some .live ∧ w.sessions[n]? ≠ some .starting ∧ strictRole n = some role ∧
      (role = .worker → task = true) ∧ (role ≠ .manager → ∃ mn, m = some mn ∧ live w mn = true) := by
  simp only [step] at h
  split at h
  · cases h
  · rename_i h1
    split at h
    · cases h
    · rename_i h2
      split at h
      · cases h
      · rename_i h3
        split at h
        · cases h
        · rename_i h4
          simp only [Bool.or_eq_true, beq_iff_eq, not_or] at h1
          refine ⟨h1.1, h1.2, by simpa using h2, fun hw => by simp_all, fun hr => ?_⟩
          simp only [bne_iff_ne, ne_eq, Bool.and_eq_true, Bool.not_eq_true', not_and, Bool.not_eq_false] at h4
          have := h4 hr
          cases m with
          | none => simp at this
          | some mn => exact ⟨mn, rfl, by simpa using this⟩

/-- G17: closing another session that waits on an open question needs `--force`. -/
theorem close_refuses_waiting {w w' : World} {n closer : Name}
    (h : step w (.close n closer false e) = .ok w') : closer = n ∨ waitsOnQuestion w n = false := by
  simp only [step] at h
  split at h
  · cases h
  · rename_i hc
    by_cases e : closer = n
    · exact .inl e
    · right; simp_all

/-- D1: a close drops the closed name from every open task's holders, so no open task names a closed session; and only a close that saw the
session exit is kept, so one that timed out leaves its holders as they were. -/
theorem closed_session_holds_nothing {w w' : World} {n closer : Name} {force exited : Bool}
    (h : step w (.close n closer force exited) = .ok w') {t : Nat} {x : Task} (hx : w'.board[t]? = some x) (ho : x.state = .open) :
    exited = true ∧ ((holders x.comments).getD []).contains n = false ∧ w'.sessions[n]? = some .closed := by
  simp only [step] at h
  split at h
  · cases h
  split at h
  · cases h
  · rename_i he
    cases h
    refine ⟨by simpa using he, ?_, by simp⟩
    dsimp only at hx
    rw [Std.HashMap.getElem?_map] at hx
    obtain ⟨x0, hx0, ex⟩ := map_some_inv hx
    subst ex
    unfold release at ho ⊢
    split <;> rename_i hc
    · simp [holders, List.filterMap_append]
    · rw [if_neg hc] at ho; simp_all

/-- D2: a comment that sets holders is kept only on an open task. -/
theorem closed_task_has_no_new_holders {w w' : World} {n : Nat} {c : Comment} {wr : Writer} {q : Bool}
    (h : step w (.comment n c wr q) = .ok w') (hh : c.holders.isSome = true) : isOpen w.board n = true := by
  simp only [step] at h
  split at h
  · rename_i hr
    unfold commentRefusals at hr
    simp only [List.append_eq_nil_iff] at hr
    have h1 := hr.1.1.1
    cases e : isOpen w.board n
    · simp [hh, e] at h1
    · rfl
  · cases h

/-- D6: a change is filed only on a branch no open change holds. -/
theorem one_open_change_per_branch {w w' : World} {n : Nat} {br base : Name} {wr : Writer}
    (h : step w (.change n br base wr) = .ok w') : openOn w.changes br = false := by
  simp only [step] at h
  split at h
  · cases h
  · unfold onChanges fileChange at h
    split at h <;> (try cases h)
    rename_i hr
    split at hr <;> (try cases hr)
    split at hr <;> (try cases hr)
    split at hr
    · cases hr
    · rename_i ho; simpa using ho

/-- D10: a merge is kept only from a worker on a branch it owns or holding an open task the change cites, or from a session in no team; never
from a manager or a sentinel. -/
theorem merge_requires_owner {w w' : World} {n named head : Nat} {sd an mb cl po : Bool} {ea : Option Nat} {wr : Writer} {cited : List Nat}
    (h : step w (.merge n named head sd an mb cl po ea wr cited) = .ok w') : ∃ c, w.changes[n]? = some c ∧ (mayLand wr c.branch = true ∨
      wr.role = some .worker ∧ ∃ t ∈ cited, ∃ x, w.board[t]? = some x ∧ x.state = .open ∧ ((holders x.comments).getD []).contains wr.name = true) := by
  simp only [step] at h
  split at h
  · cases h
  · rename_i hg
    cases hc : w.changes[n]? with
    | none => simp [hc] at hg
    | some c =>
      refine ⟨c, rfl, ?_⟩
      simp only [hc, Option.any_some, mayMerge, Bool.not_eq_true', Bool.not_eq_false] at hg
      cases hl : mayLand wr c.branch
      · rw [hl, Bool.false_or] at hg
        right
        split at hg
        · rename_i hr
          refine ⟨hr, ?_⟩
          obtain ⟨t, ht, hx⟩ := List.any_eq_true.mp hg
          cases hb : w.board[t]? with
          | none => simp [hb] at hx
          | some x => simp [hb] at hx; exact ⟨t, ht, x, hb, hx.1, by simpa using hx.2⟩
        · cases hg
      · exact .inl rfl

/-- D12: a change is filed, and a worktree made, only on a branch its session's name owns: `<name>` or `<name>-<word>`. -/
theorem branch_named_by_owner {w w' : World} :
    (∀ n br base wr, step w (.change n br base wr) = .ok w' → mayLand wr br = true) ∧
    (∀ name br, step w (.addWorktree name br) = .ok w' → owns name br = true) := by
  refine ⟨fun n br base wr h => ?_, fun name br h => ?_⟩
  · simp only [step] at h
    split at h
    · cases h
    · rename_i hg; simpa using hg
  · simp only [step] at h
    split at h
    · cases h
    · rename_i hg; simpa using hg

/-- D5, SM9: a removal is refused while the named session lives, and abandons each open change on a branch it deletes. -/
theorem removed_branch_has_no_open_change {w w' : World} {n : Name} {clean inside : Bool}
    (h : step w (.removeWorktree n clean inside) = .ok w') :
    live w n = false ∧ ∀ (m : Nat) (c : Change), w'.changes[m]? = some c → c.state = .open → (w.branches[c.branch]?).isSome = true →
      (w'.branches[c.branch]?).isSome = true := by
  simp only [step] at h
  split at h
  · cases h
  · rename_i hl
    split at h
    · cases h
    · split at h
      · cases h
      · cases h
        refine ⟨by simpa using hl, fun m c hc ho hb => ?_⟩
        simp only [Std.HashMap.getElem?_map] at hc
        obtain ⟨c0, _, ec⟩ := map_some_inv hc
        subst ec
        have hbr : ∀ a b, (dropRemoved a b m c0).branch = c0.branch := by intro a b; unfold dropRemoved; split <;> rfl
        rw [hbr] at hb ⊢
        unfold dropRemoved at ho
        split at ho
        · simp at ho
        · rename_i hd
          simp only [Bool.and_eq_true, beq_iff_eq, Bool.not_eq_true', not_and, Bool.not_eq_false] at hd
          exact hd ⟨ho, hb⟩

/-- A2, SM6: a change record written by hand is read as any other, so a merge with no approve verdict stands; the heartbeat's
`unapproved` line names such a record. -/
theorem ex_hand_record_merges_unapproved (w : World) (n : Nat) :
    let c : Change := { branch := [], base := [], state := .merged, verdicts := [{ sha := 1, approve := false }], named := some 1, mergeCommits := 1 }
    (∃ w', step w (.handWrite n c) = .ok w' ∧ w'.changes[n]? = some c) ∧ ¬ ChangeOk c := by
  refine ⟨⟨_, rfl, by simp⟩, fun h => ?_⟩
  rcases h.merged rfl with ⟨_, s, hs, ha⟩ | ⟨h1, _⟩
  · cases hs; simp [approved] at ha
  · cases h1

/-- G18: remove-worktree refuses an unclean worktree, or one removed from inside. -/
theorem remove_refuses_unclean (w : World) (n : Name) (inside : Bool) :
    ∀ w', step w (.removeWorktree n false inside) ≠ .ok w' := by
  intro w' h; simp only [step] at h; split at h <;> simp at h

theorem removeOwned_keeps (owned : List (Name × Branch)) :
    ∀ (bs : HashMap Name Branch) (k : Name) (x : Branch), bs[k]? = some x → (removeOwned bs owned)[k]? = none →
      ∃ y, (k, y) ∈ owned ∧ y.landed = true := by
  induction owned with
  | nil => intro bs k x h h'; change bs[k]? = none at h'; rw [h] at h'; cases h'
  | cons kb owned ih =>
    intro bs k x h h'
    have step' : removeOwned bs (kb :: owned) =
        removeOwned (if kb.2.landed then bs.erase kb.1 else bs.insert kb.1 { kb.2 with worktree := false }) owned := rfl
    rw [step'] at h'
    split at h'
    · rename_i hl
      by_cases e : kb.1 = k
      · exact ⟨kb.2, by rw [← e]; exact List.mem_cons_self, hl⟩
      · have h2 : (bs.erase kb.1)[k]? = some x := by simp [Std.HashMap.getElem?_erase, e, h]
        obtain ⟨y, hy, hyl⟩ := ih _ k x h2 h'
        exact ⟨y, List.mem_cons_of_mem _ hy, hyl⟩
    · by_cases e : kb.1 = k
      · have h2 : (bs.insert kb.1 { kb.2 with worktree := false })[k]? = some { kb.2 with worktree := false } := by
          simp [Std.HashMap.getElem?_insert, e]
        obtain ⟨y, hy, hyl⟩ := ih _ k _ h2 h'
        exact ⟨y, List.mem_cons_of_mem _ hy, hyl⟩
      · have h2 : (bs.insert kb.1 { kb.2 with worktree := false })[k]? = some x := by
          simp [Std.HashMap.getElem?_insert, e, h]
        obtain ⟨y, hy, hyl⟩ := ih _ k x h2 h'
        exact ⟨y, List.mem_cons_of_mem _ hy, hyl⟩

/-- G18: a branch remove-worktree deletes held no unlanded commit, and was the session's by `owns`. -/
theorem remove_deletes_only_landed {w w' : World} {n : Name} {clean inside : Bool}
    (h : step w (.removeWorktree n clean inside) = .ok w') {k : Name} {x : Branch}
    (hk : w.branches[k]? = some x) (gone : w'.branches[k]? = none) : x.landed = true ∧ owns n k = true := by
  simp only [step] at h
  split at h
  · cases h
  · split at h
    · cases h
    · split at h
      · cases h
      · cases h
        obtain ⟨y, hy, hyl⟩ := removeOwned_keeps _ _ k x hk gone
        have hm := (List.mem_filter.mp hy)
        have hy' := Std.HashMap.mem_toList_iff_getElem?_eq_some.mp hm.1
        rw [hk] at hy'; cases hy'
        exact ⟨hyl, by simpa using hm.2⟩

/-- G3: a refused event leaves the world as it was. -/
theorem refused_keeps (w : World) (e : Event) (msg : String) (h : step w e = .error msg) : apply w e = w := by
  simp [apply, h]

end Proofs
