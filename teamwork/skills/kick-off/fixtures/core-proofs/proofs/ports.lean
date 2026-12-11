import proofs.world

/-! The ports around the core: the board ref's compare-and-swap (SM12), the record forms (SM13), the live-run cap
(SM11), the heartbeat's wake (SM10) and the hook's `cd` guard, each as small as its promise. -/

namespace Proofs

/-! SM12, G1: a write commits on the tip it read, else is run again from the new tip. -/

/-- The ref's history, newest first; a write read at a history of length READ. -/
def swap (history : List Nat) (read : Nat) (commit : Nat) : Option (List Nat) :=
  if read == history.length then some (commit :: history) else none

def swapRun : List Nat → List (Nat × Nat) → List Nat
  | h, [] => h
  | h, (read, c) :: ws => swapRun ((swap h read c).getD h) ws

theorem swap_on_tip {h h' : List Nat} {read c : Nat} (s : swap h read c = some h') : read = h.length ∧ h' = c :: h := by
  unfold swap at s
  split at s
  · rename_i e; cases s; exact ⟨by simpa using e, rfl⟩
  · cases s

/-- G1: no write is lost: every history a run passes keeps every commit before it, as a suffix. -/
theorem no_lost_write : ∀ (ws : List (Nat × Nat)) (h : List Nat), h <:+ swapRun h ws
  | [], h => List.suffix_refl h
  | (read, c) :: ws, h => by
    simp only [swapRun]
    cases e : swap h read c with
    | none => exact no_lost_write ws h
    | some h' =>
      have := (swap_on_tip e).2
      subst this
      exact (List.suffix_cons c h).trans (no_lost_write ws _)

/-- G4: an edit with a base keeps the new body only over the body that base names. -/
theorem edit_checks_base {b b' : Board} {n : Nat} {ps : List Nat} {cr body base : Nat} {dc : Bool}
    (h : edit b n ps cr body (some base) dc = .ok b') : ∃ x, b[n]? = some x ∧ x.body = base := by
  unfold edit at h
  split at h
  · cases h
  · rename_i x hn
    split at h
    · cases h
    · rename_i hb
      refine ⟨x, hn, ?_⟩
      simp at hb
      exact hb.symm

/-- A3: a filed number is never one the board holds. -/
theorem file_fresh_number {b b' : Board} {n : Nat} {ps : List Nat} {cr : Nat} {ds : List Nat} {body : Nat}
    (h : file b n ps cr ds body = .ok b') : b[n]? = none := by
  unfold file at h
  split at h
  · cases h
  · rename_i e; simpa using e

/-- A4: a comment is only ever appended; the comments before it stay as they were. -/
theorem post_appends {b b' : Board} {n : Nat} {c : Comment} (h : post b n c = .ok b') :
    ∃ x y, b[n]? = some x ∧ b'[n]? = some y ∧ x.comments <+: y.comments := by
  unfold post at h
  split at h
  · cases h
  · rename_i x hn
    cases h
    exact ⟨x, { x with comments := x.comments ++ [{ c with ref := (n, x.comments.length + 1) }] }, hn, by simp [get_insert],
      List.prefix_append _ _⟩

/-- A15: a task holders name has a comment, since holders are set only by a comment. -/
theorem holders_need_comment (cs : List Comment) (names : List Name) (h : holders cs = some names) : cs ≠ [] := by
  intro e; subst e; simp [holders] at h

/-! SM13, A17: a record in a form before records carried their kind is refused on read. -/

inductive Form | old | mid | new
  deriving DecidableEq, Repr

def readRecord (f : Form) : Except String Unit :=
  if f == .new then .ok () else .error "a record in the old form: run the migration"

theorem old_form_refused (f : Form) (h : f ≠ .new) : ∃ e, readRecord f = .error e := by
  cases f <;> simp_all [readRecord]

/-! SM11: run-criteria.py keeps no pass since stage 2, so every check runs; only a live stage's saved transcripts count against a cap. -/

structure Cache where
  live : Nat := 0
  deriving Repr

/-- G23: a live stage starts only below the cap, so the count never passes it. -/
def startLive (c : Cache) (cap : Nat) : Option Cache :=
  if c.live < cap then some { c with live := c.live + 1 } else none

theorem live_capped (c c' : Cache) (cap : Nat) (h : c.live ≤ cap) (s : startLive c cap = some c') : c'.live ≤ cap := by
  unfold startLive at s
  split at s
  · rename_i hl; cases s; simp; omega
  · cases s

/-- SM11 by design: the count is per worktree, so two worktrees together run twice the cap. -/
theorem ex_cap_per_worktree :
    (startLive { live := 3 } 4).isSome ∧ (startLive { live := 3 } 4).isSome := by decide

/-! SM10, G20: the heartbeat's wake and its lines. -/

/-- `rules.change_line`'s first filter: a worker is woken only by another session's record. -/
def wakes (me : Name) (c : Comment) : Bool := c.author != me

theorem own_record_never_wakes (me : Name) (c : Comment) (h : c.author = me) : wakes me c = false := by
  simp [wakes, h]

/-- The heartbeat prints a line only when it was not shown since the last change. -/
def emit (shown : List String) (line : String) : List String × Bool :=
  if shown.contains line then (shown, false) else (line :: shown, true)

theorem emit_once (shown : List String) (line : String) : (emit (emit shown line).1 line).2 = false := by
  unfold emit
  split <;> simp_all

/-! G21: the hook only denies, and denies a worker's `cd` into the live checkout. -/

inductive HookVerdict | deny | pass
  deriving DecidableEq, Repr

def routeCd (role : Option Role) (intoLive : Bool) : HookVerdict :=
  if role == some .worker && intoLive then .deny else .pass

theorem worker_cd_denied : routeCd (some .worker) true = .deny := by decide

/-! D15: `landing.save` writes a change record under the folder's lock, as its write makes it of the record read again there, so
writes of several sessions apply one after another, each to the record the one before left. -/

/-- A write of a change record: a verdict appended while the change is open, refused once closed; or its close, merged or abandoned. -/
inductive Write | verdict (v : Verdict) | close (s : CState)

def Write.apply (c : Change) : Write → Change
  | .verdict v => if c.state == .open then { c with verdicts := c.verdicts ++ [v] } else c
  | .close s => { c with state := s }

/-- D15: whatever writes follow, in whatever order, every verdict a record kept stays kept. -/
theorem verdict_never_lost (ws : List Write) : ∀ r : Change, r.verdicts <+: (ws.foldl Write.apply r).verdicts := by
  induction ws with
  | nil => intro r; exact List.prefix_refl _
  | cons w ws ih =>
    intro r
    refine List.IsPrefix.trans ?_ (ih (Write.apply r w))
    cases w with
    | verdict v => simp only [Write.apply]; split <;> simp
    | close s => exact List.prefix_refl _

/-- SM5, D13: a decision that supersedes R is kept only when no decision of its tree supersedes R yet, so a target is superseded
once; use-board runs this check inside the board's swap, on the tip it writes onto. -/
theorem supersede_once {b : Board} {n : Nat} {c : Comment} {r : Ref} (h : decisionRefusals b n c = []) (hs : c.supersedes = some r) :
    supersededIn b n r = false := by
  simp only [decisionRefusals, hs, List.append_eq_nil_iff] at h
  have h2 := h.2.2
  cases e : supersededIn b n r
  · rfl
  · simp [e] at h2

/-! SM1: a dependency that ends stopped blocks for ever, since only `completed` releases. -/

theorem ex_stopped_dep_blocks (b : Board) (d : Nat) (x : Task) (h : b[d]? = some x) (hs : x.state = .stopped) :
    isCompleted b d = false := by
  simp [isCompleted, h, hs]

end Proofs
