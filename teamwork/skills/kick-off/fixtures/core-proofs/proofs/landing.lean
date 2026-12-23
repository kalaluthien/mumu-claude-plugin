import Std.Data.HashMap
import proofs.records

/-! A change and its verdicts (SM6, SM7), as `landing.change`, `landing.verdict`, `landing.merge`, `landing.abandon` and
`rules.approved` / `rules.sent_back_after` hold them. What git answers (the tip, a fork the base still holds, a diff a
rebase kept, an ancestor, a clean tree, the push) comes in with the event. -/

open Std

namespace Proofs

inductive CState | «open» | merged | abandoned
  deriving DecidableEq, Repr, Inhabited

structure Verdict where
  sha : Nat
  approve : Bool
  deriving DecidableEq, Repr

structure Change where
  branch : Name
  base : Name
  state : CState := .open
  verdicts : List Verdict := []
  named : Option Nat := none
  landed : Option Nat := none
  mergeCommits : Nat := 0
  deriving Repr, Inhabited

abbrev Changes := HashMap Nat Change

/-- `rules.approved`: the newest verdict at SHA is `approve`. -/
def approved (c : Change) (sha : Nat) : Bool :=
  match (c.verdicts.filter (·.sha == sha)).getLast? with
  | some v => v.approve
  | none => false

/-- `rules.sent_back_after`: the head of a `fix` kept after the newest verdict at SHA. -/
def sentBackAfter (c : Change) (sha : Nat) : Option Nat :=
  match (c.verdicts.filter fun v => v.sha == sha || !v.approve).getLast? with
  | some v => if v.approve then none else some v.sha
  | none => none

/-- `rules.MAY` for `change` and `merge`: a worker on a branch it owns, or a session in no team; never a manager (D10, D12). -/
def mayLand (w : Writer) (branch : Name) : Bool :=
  match w.role with
  | none => true
  | some .worker => owns w.name branch
  | some _ => false

/-- Whether an open change holds BRANCH. -/
def openOn (cs : Changes) (branch : Name) : Bool := cs.toList.any fun kc => kc.2.branch == branch && kc.2.state == .open

/-- `landing.change`: a new record under a free number, taken under the folder's lock, on a branch that exists and that no open change
holds (D6). A new text for an open change is not modelled: it only withdraws approvals, which `rules.approved` counts on the newest text. -/
def fileChange (cs : Changes) (n : Nat) (branch base : Name) (branchExists : Bool) : Except String Changes :=
  if (cs[n]?).isSome then .error "the number is taken"
  else if !branchExists then .error "no such branch"
  else if openOn cs branch then .error "an open change holds the branch"
  else .ok (cs.insert n { branch := branch, base := base })

/-- `landing.verdict`, with pick-verdict's carry: SINCE names an approved head whose approval a fix of only documents,
fixtures and a version (DOCS) carries to the tip. -/
def verdict (cs : Changes) (n sha : Nat) (approve atTip baseHolds : Bool) (since : Option Nat) (docs : Bool) :
    Except String Changes :=
  match cs[n]? with
  | none => .error "no such change"
  | some c =>
    if c.state != .open then .error "the change is closed"
    else if !atTip then .error "judge the tip"
    else if !baseHolds then .error "the base was moved back since the head was read"
    else match since with
      | some s =>
        if !approved c s then .error "no judge approved the carried head"
        else if (sentBackAfter c s).isSome then .error "a fix came after the approval"
        else if !docs then .error "the fix changes more than documents, fixtures and a version"
        else .ok (cs.insert n { c with verdicts := c.verdicts ++ [{ sha := sha, approve := approve }] })
      | none => .ok (cs.insert n { c with verdicts := c.verdicts ++ [{ sha := sha, approve := approve }] })

/-- `landing.merge` of NAMED with the branch at HEAD. EARLIER is the sha a `Teamwork-Merge:` commit already on the base names. -/
def merge (cs : Changes) (n named head : Nat) (sameDiff ancestor movedBack clean pushOk : Bool) (earlier : Option Nat) :
    Except String Changes :=
  match cs[n]? with
  | none => .error "no such change"
  | some c =>
    if c.state != .open then .error "the change is closed"
    else match earlier with
      | some s =>
        if c.verdicts.any (·.sha == s) then .ok (cs.insert n { c with state := .merged, named := some s, landed := some head })
        else .error "a merge commit names a sha no verdict was kept at"
      | none =>
        if !approved c named then .error "no judge approved the sha"
        else if movedBack then .error "the base was moved back since the verdict"
        else
          let landed : Option Nat :=
            if sameDiff then (if head != named && (sentBackAfter c named).isSome then none else some head)
            else if ancestor then some named else none
          match landed with
          | none => .error "the tip is neither the approved sha rebased nor after it"
          | some l =>
            if !clean then .error "a conflict or a leftover marker"
            else if !pushOk then .error "the push was refused, so nothing moved"
            else .ok (cs.insert n { c with state := .merged, named := some named, landed := some l, mergeCommits := c.mergeCommits + 1 })

/-- `landing.abandon`: a manager, or a worker on its own branch, with a reason (G16). -/
def abandon (cs : Changes) (n : Nat) (w : Writer) (reason : Bool) : Except String Changes :=
  match cs[n]? with
  | none => .error "no such change"
  | some c =>
    if c.state != .open then .error "the change is closed"
    else if !(w.role == some .manager || (w.role == some .worker && owns w.name c.branch)) then .error "only a manager, or the worker owning the branch"
    else if !reason then .error "an abandon names its reason"
    else .ok (cs.insert n { c with state := .abandoned })

/-- A merged change was merged once, of an approved sha, or recorded from a merge commit naming a judged sha (G10, G14). -/
structure ChangeOk (c : Change) : Prop where
  opened : c.state = .open → c.mergeCommits = 0 ∧ c.named = none
  merged : c.state = .merged → (c.mergeCommits = 1 ∧ ∃ s, c.named = some s ∧ approved c s = true) ∨
    (c.mergeCommits = 0 ∧ ∃ s, c.named = some s ∧ c.verdicts.any (·.sha == s) = true)
  abandoned : c.state = .abandoned → c.mergeCommits = 0

def ChangesInv (cs : Changes) : Prop := ∀ (n : Nat) (c : Change), cs[n]? = some c → ChangeOk c

theorem cs_insert (cs : Changes) (k t : Nat) (v : Change) :
    (cs.insert k v)[t]? = if k = t then some v else cs[t]? := by
  simp [Std.HashMap.getElem?_insert]

theorem changesInv_insert {cs : Changes} (h : ChangesInv cs) {n : Nat} {c : Change} (hc : ChangeOk c) :
    ChangesInv (cs.insert n c) := by
  intro t d hd
  rw [cs_insert] at hd
  by_cases e : n = t
  · rw [if_pos e] at hd; cases hd; exact hc
  · rw [if_neg e] at hd; exact h t d hd

theorem fileChange_inv {cs cs' : Changes} {n : Nat} {br base : Name} {ex : Bool} (h : ChangesInv cs)
    (hs : fileChange cs n br base ex = .ok cs') : ChangesInv cs' := by
  unfold fileChange at hs
  split at hs
  · cases hs
  · split at hs
    · cases hs
    · split at hs
      · cases hs
      · cases hs
        exact changesInv_insert h (ChangeOk.mk (fun _ => ⟨rfl, rfl⟩) (fun e => by simp at e) (fun e => by simp at e))

theorem fileChange_fresh {cs cs' : Changes} {n : Nat} {br base : Name} {ex : Bool}
    (hs : fileChange cs n br base ex = .ok cs') : cs[n]? = none := by
  unfold fileChange at hs
  split at hs
  · cases hs
  · rename_i h; simpa using h

theorem verdict_inv {cs cs' : Changes} {n sha : Nat} {ap tip held : Bool} {since : Option Nat} {docs : Bool}
    (h : ChangesInv cs) (hs : verdict cs n sha ap tip held since docs = .ok cs') : ChangesInv cs' := by
  unfold verdict at hs
  split at hs
  · cases hs
  · rename_i c hc
    have ok := h n c hc
    split at hs
    · cases hs
    · rename_i hopen
      have hop : c.state = .open := by simpa using hopen
      have k := ok.1 hop
      split at hs
      · cases hs
      · split at hs
        · cases hs
        · have hc' : ∀ v : List Verdict, ChangeOk { c with verdicts := v } :=
            fun v => ChangeOk.mk (fun _ => k) (fun e => by simp [hop] at e) (fun e => by simp [hop] at e)
          split at hs
          · split at hs
            · cases hs
            · split at hs
              · cases hs
              · split at hs
                · cases hs
                · cases hs; exact changesInv_insert h (hc' _)
          · cases hs; exact changesInv_insert h (hc' _)

theorem merge_inv {cs cs' : Changes} {n named head : Nat} {sd an mb cl po : Bool} {ea : Option Nat}
    (h : ChangesInv cs) (hs : merge cs n named head sd an mb cl po ea = .ok cs') : ChangesInv cs' := by
  unfold merge at hs
  split at hs
  · cases hs
  · rename_i c hc
    have ok := h n c hc
    split at hs
    · cases hs
    · rename_i hopen
      have hop : c.state = .open := by simpa using hopen
      have k := ok.1 hop
      split at hs
      · rename_i s
        split at hs
        · rename_i hv
          cases hs
          exact changesInv_insert h (ChangeOk.mk (fun e => by simp at e) (fun _ => .inr ⟨k.1, s, rfl, hv⟩) (fun e => by simp at e))
        · cases hs
      · split at hs
        · cases hs
        · rename_i happ
          have ha : approved c named = true := by simpa using happ
          split at hs
          · cases hs
          · dsimp only at hs
            split at hs
            · cases hs
            · split at hs
              · cases hs
              · split at hs
                · cases hs
                · cases hs
                  exact changesInv_insert h (ChangeOk.mk (fun e => by simp at e)
                    (fun _ => .inl ⟨by simp [k.1], named, rfl, ha⟩) (fun e => by simp at e))

theorem abandon_inv {cs cs' : Changes} {n : Nat} {w : Writer} {r : Bool} (h : ChangesInv cs)
    (hs : abandon cs n w r = .ok cs') : ChangesInv cs' := by
  unfold abandon at hs
  split at hs
  · cases hs
  · rename_i c hc
    have ok := h n c hc
    split at hs
    · cases hs
    · rename_i hopen
      have hop : c.state = .open := by simpa using hopen
      split at hs
      · cases hs
      · split at hs
        · cases hs
        · cases hs
          exact changesInv_insert h (ChangeOk.mk (fun e => by simp at e) (fun e => by simp at e) (fun _ => (ok.1 hop).1))

/-! Each step's own promise. -/

/-- G10, D3: a merge by `use-landing` takes only an approved sha, and lands the tip only when it is that sha's diff with no
`fix` after it, else the approved sha itself. -/
theorem merge_requires_approval {cs cs' : Changes} {n named head : Nat} {sd an mb cl po : Bool}
    (hs : merge cs n named head sd an mb cl po none = .ok cs') :
    ∃ c, cs[n]? = some c ∧ approved c named = true ∧ mb = false ∧ cl = true ∧ po = true ∧
      ((sd = true ∧ (head = named ∨ sentBackAfter c named = none)) ∨ (sd = false ∧ an = true)) := by
  unfold merge at hs
  split at hs
  · cases hs
  · rename_i c hc
    split at hs
    · cases hs
    · simp only at hs
      split at hs
      · cases hs
      · rename_i happ
        split at hs
        · cases hs
        · rename_i hmb
          split at hs
          · cases hs
          · rename_i l hl
            split at hs
            · cases hs
            · rename_i hcl
              split at hs
              · cases hs
              · rename_i hpo
                refine ⟨c, hc, by simpa using happ, by simpa using hmb, by simpa using hcl, by simpa using hpo, ?_⟩
                cases hsd : sd
                · right; simp [hsd] at hl; exact ⟨rfl, hl.1⟩
                · left; refine ⟨rfl, ?_⟩
                  simp [hsd] at hl
                  by_cases e : head = named
                  · exact .inl e
                  · right
                    cases hb : sentBackAfter c named
                    · rfl
                    · simp [e, hb] at hl

/-- G12: a base moved back since the verdict refuses the merge. -/
theorem merge_refuses_moved_back (cs : Changes) (n named head : Nat) (sd an cl po : Bool) :
    ∀ cs', merge cs n named head sd an true cl po none ≠ .ok cs' := by
  intro cs' hs
  obtain ⟨_, _, _, h, _⟩ := merge_requires_approval hs
  cases h

/-- G13: a refused push merges nothing. -/
theorem merge_push_refused (cs : Changes) (n named head : Nat) (sd an mb cl : Bool) :
    ∀ cs', merge cs n named head sd an mb cl false none ≠ .ok cs' := by
  intro cs' hs
  obtain ⟨_, _, _, _, _, h, _⟩ := merge_requires_approval hs
  cases h

/-- G11: a verdict is kept only at the tip, against a base that still holds the head's fork; a carry only of an approval
no fix followed, over a fix of documents, fixtures and a version (G10's carry). -/
theorem verdict_at_tip {cs cs' : Changes} {n sha : Nat} {ap tip held : Bool} {since : Option Nat} {docs : Bool}
    (hs : verdict cs n sha ap tip held since docs = .ok cs') :
    tip = true ∧ held = true ∧ ∀ s, since = some s → ∃ c, cs[n]? = some c ∧ approved c s = true ∧ sentBackAfter c s = none ∧ docs = true := by
  unfold verdict at hs
  split at hs
  · cases hs
  · rename_i c hc
    split at hs
    · cases hs
    · split at hs
      · cases hs
      · rename_i ht
        split at hs
        · cases hs
        · rename_i hh
          refine ⟨by simpa using ht, by simpa using hh, ?_⟩
          intro s hsome
          subst hsome
          simp only at hs
          split at hs
          · cases hs
          · rename_i ha
            split at hs
            · cases hs
            · rename_i hb
              split at hs
              · cases hs
              · rename_i hd
                refine ⟨c, hc, by simpa using ha, ?_, by simpa using hd⟩
                cases e : sentBackAfter c s
                · rfl
                · simp [e] at hb

/-- G16. -/
theorem abandon_gate {cs cs' : Changes} {n : Nat} {w : Writer} {r : Bool} (hs : abandon cs n w r = .ok cs') :
    r = true ∧ ∃ c, cs[n]? = some c ∧ (w.role = some .manager ∨ (w.role = some .worker ∧ owns w.name c.branch = true)) := by
  unfold abandon at hs
  split at hs
  · cases hs
  · rename_i c hc
    split at hs
    · cases hs
    · split at hs
      · cases hs
      · rename_i hg
        split at hs
        · cases hs
        · rename_i hr
          refine ⟨by simpa using hr, c, hc, ?_⟩
          simp only [Bool.not_eq_true', Bool.not_eq_false, Bool.or_eq_true, Bool.and_eq_true, beq_iff_eq] at hg
          rcases hg with h1 | h1
          · exact .inl h1
          · exact .inr h1

/-- SM6: a closed change takes no verdict, merge or abandon. -/
theorem closed_change_final {cs : Changes} {n : Nat} {c : Change} (hc : cs[n]? = some c) (hcl : c.state ≠ .open) :
    (∀ sha ap tip held since docs cs', verdict cs n sha ap tip held since docs ≠ .ok cs') ∧
    (∀ named head sd an mb cl po ea cs', merge cs n named head sd an mb cl po ea ≠ .ok cs') ∧
    (∀ w r cs', abandon cs n w r ≠ .ok cs') := by
  have hne : (c.state != .open) = true := by simpa using hcl
  refine ⟨fun _ _ _ _ _ _ _ hs => ?_, fun _ _ _ _ _ _ _ _ _ hs => ?_, fun _ _ _ hs => ?_⟩
  · unfold verdict at hs; rw [hc] at hs; simp only [hne, ite_true] at hs; cases hs
  · unfold merge at hs; rw [hc] at hs; simp only [hne, ite_true] at hs; cases hs
  · unfold abandon at hs; rw [hc] at hs; simp only [hne, ite_true] at hs; cases hs

/-- SM7 by design: a `fix` at a later sha leaves the earlier approved sha mergeable when the tip is after it. -/
theorem ex_fix_later_still_merges_approved :
    let c : Change := { branch := "b".toList, base := "main".toList, verdicts := [{ sha := 1, approve := true }, { sha := 2, approve := false }] }
    approved c 1 = true ∧ sentBackAfter c 1 = some 2 := by decide

end Proofs
