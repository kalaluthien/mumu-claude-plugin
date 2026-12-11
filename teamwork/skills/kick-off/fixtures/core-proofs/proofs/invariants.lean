import proofs.board

/-! Each board write keeps `BoardInv`: closed parts under a closed task (G5), one parent (G9), contiguous comment refs (G2),
and an owner decision superseded only by the owner (SM5). -/

open Std

namespace Proofs

theorem get_insert (b : Board) (k t : Nat) (v : Task) :
    (b.insert k v)[t]? = if k = t then some v else b[t]? := by
  simp [Std.HashMap.getElem?_insert]

theorem get_setState (b : Board) (n t : Nat) (s : TState) :
    (setState b n s)[t]? = if n = t then (b[t]?).map (fun x => { x with state := s }) else b[t]? := by
  unfold setState
  cases h : b[n]? with
  | none =>
    by_cases e : n = t
    · subst e; simp [h]
    · simp [e]
  | some x =>
    by_cases e : n = t
    · subst e; simp [h]
    · simp [get_insert, e]

theorem get_setAll (ns : List Nat) (b : Board) (t : Nat) (s : TState) :
    (setAll b ns s)[t]? = if t ∈ ns then (b[t]?).map (fun x => { x with state := s }) else b[t]? := by
  induction ns generalizing b with
  | nil => simp [setAll]
  | cons n ns ih =>
    have step : setAll b (n :: ns) s = setAll (setState b n s) ns s := rfl
    rw [step, ih, get_setState]
    by_cases hn : n = t
    · subst hn
      by_cases hm : n ∈ ns
      · cases b[n]? <;> simp [hm]
      · cases b[n]? <;> simp [hm]
    · by_cases hm : t ∈ ns
      · simp [hn, hm]
      · have : t ≠ n := fun e => hn e.symm
        simp [hn, hm, this]

theorem isCompleted_iff {b : Board} {p : Nat} : isCompleted b p = true ↔ ∃ y, b[p]? = some y ∧ y.state = .completed := by
  unfold isCompleted
  cases h : b[p]? <;> simp

theorem isOpen_iff {b : Board} {p : Nat} : isOpen b p = true ↔ ∃ y, b[p]? = some y ∧ y.state = .open := by
  unfold isOpen
  cases h : b[p]? <;> simp

theorem mem_listers {b : Board} {u p : Nat} {y : Task} (h : b[u]? = some y) (hp : p ∈ y.parts) : u ∈ listers b p := by
  unfold listers
  rw [List.mem_filterMap]
  exact ⟨(u, y), Std.HashMap.mem_toList_iff_getElem?_eq_some.mpr h, by simp [hp]⟩

theorem of_mem_listers {b : Board} {u p : Nat} (h : u ∈ listers b p) : ∃ y, b[u]? = some y ∧ p ∈ y.parts := by
  unfold listers at h
  rw [List.mem_filterMap] at h
  obtain ⟨⟨k, y⟩, hm, hf⟩ := h
  have hk := Std.HashMap.mem_toList_iff_getElem?_eq_some.mp hm
  simp at hf
  obtain ⟨hp, rfl⟩ := hf
  exact ⟨y, hk, hp⟩

theorem parentOf_spec {b : Board} {n p : Nat} (h : parentOf b n = some p) : ∃ y, b[p]? = some y ∧ n ∈ y.parts := by
  unfold parentOf at h
  obtain ⟨ys, hys⟩ := List.head?_eq_some_iff.mp h
  exact of_mem_listers (by rw [hys]; exact List.mem_cons_self)

theorem upClosed_spec {b : Board} {c : List Nat} (h : upClosed b c = true) {k : Nat} {x : Task}
    (hk : b[k]? = some x) {m : Nat} (hm : m ∈ c) (hp : m ∈ x.parts) : k ∈ c := by
  unfold upClosed at h
  rw [List.all_eq_true] at h
  have h1 := h (k, x) (Std.HashMap.mem_toList_iff_getElem?_eq_some.mpr hk)
  simp only [Bool.or_eq_true, Bool.not_eq_true'] at h1
  rcases h1 with h1 | h1
  · have : x.parts.any c.contains = true := List.any_eq_true.mpr ⟨m, hp, by simpa using hm⟩
    simp_all
  · simpa using h1

theorem downClosed_spec {b : Board} {s : List Nat} (h : downClosed b s = true) {t : Nat} (ht : t ∈ s) :
    ∃ x, b[t]? = some x ∧ x.state = .open ∧ ∀ p ∈ x.parts, isOpen b p = true → p ∈ s := by
  unfold downClosed at h
  rw [List.all_eq_true] at h
  have h1 := h t ht
  cases hx : b[t]? with
  | none => simp [hx] at h1
  | some x =>
    simp only [hx, Bool.and_eq_true, beq_iff_eq, List.all_eq_true, Bool.or_eq_true, Bool.not_eq_true'] at h1
    refine ⟨x, rfl, h1.1, fun p hp ho => ?_⟩
    rcases h1.2 p hp with h2 | h2
    · simp_all
    · simpa using h2

theorem mem_chainUp_self (b : Board) (f n : Nat) : n ∈ chainUp b f n := by
  cases f <;> simp [chainUp]

theorem mem_openBelow_self (b : Board) (f n : Nat) : n ∈ openBelow b (f + 1) [n] := by
  simp [openBelow]

/-! Relations that carry the invariants which ignore task states. -/

def PartsSame (b b' : Board) : Prop := ∀ t : Nat, (b'[t]?).map Task.parts = (b[t]?).map Task.parts
def CommentsSame (b b' : Board) : Prop := ∀ t : Nat, (b'[t]?).map Task.comments = (b[t]?).map Task.comments
def StatesSame (b b' : Board) : Prop :=
  ∀ t : Nat, (b'[t]?).map (fun x : Task => (x.state, x.parts)) = (b[t]?).map (fun x : Task => (x.state, x.parts))

theorem partsSame_setState (b : Board) (n : Nat) (s : TState) : PartsSame b (setState b n s) := by
  intro t; rw [get_setState]; split <;> simp [Option.map_map, Function.comp_def]

theorem commentsSame_setState (b : Board) (n : Nat) (s : TState) : CommentsSame b (setState b n s) := by
  intro t; rw [get_setState]; split <;> simp [Option.map_map, Function.comp_def]

theorem partsSame_setAll (b : Board) (ns : List Nat) (s : TState) : PartsSame b (setAll b ns s) := by
  intro t; rw [get_setAll]; split <;> simp [Option.map_map, Function.comp_def]

theorem commentsSame_setAll (b : Board) (ns : List Nat) (s : TState) : CommentsSame b (setAll b ns s) := by
  intro t; rw [get_setAll]; split <;> simp [Option.map_map, Function.comp_def]

theorem partsSame_trans {a b c : Board} (h1 : PartsSame a b) (h2 : PartsSame b c) : PartsSame a c :=
  fun t => (h2 t).trans (h1 t)

theorem commentsSame_trans {a b c : Board} (h1 : CommentsSame a b) (h2 : CommentsSame b c) : CommentsSame a c :=
  fun t => (h2 t).trans (h1 t)

theorem partsSame_completeOne (b : Board) (n : Nat) : PartsSame b (completeOne b n) := by
  unfold completeOne
  split
  · split
    · exact partsSame_setState _ _ _
    · intro t; rfl
  · intro t; rfl

theorem commentsSame_completeOne (b : Board) (n : Nat) : CommentsSame b (completeOne b n) := by
  unfold completeOne
  split
  · split
    · exact commentsSame_setState _ _ _
    · intro t; rfl
  · intro t; rfl

theorem partsSame_autoUp : ∀ (f : Nat) (b : Board) (n : Nat), PartsSame b (autoUp b f n)
  | 0, b, n => fun t => rfl
  | f + 1, b, n => by
    unfold autoUp
    split
    · split
      · split
        · exact partsSame_trans (partsSame_completeOne _ _) (partsSame_autoUp f _ _)
        · intro t; rfl
      · intro t; rfl
    · intro t; rfl

theorem commentsSame_autoUp : ∀ (f : Nat) (b : Board) (n : Nat), CommentsSame b (autoUp b f n)
  | 0, b, n => fun t => rfl
  | f + 1, b, n => by
    unfold autoUp
    split
    · split
      · split
        · exact commentsSame_trans (commentsSame_completeOne _ _) (commentsSame_autoUp f _ _)
        · intro t; rfl
      · intro t; rfl
    · intro t; rfl

theorem map_some_inv {α β : Type} {o : Option α} {f : α → β} {v : β} (h : o.map f = some v) : ∃ a, o = some a ∧ f a = v := by
  cases o <;> simp_all

theorem oneParent_of_same {b b' : Board} (hs : PartsSame b b') (h : OneParent b) : OneParent b' := by
  intro t u x y p hx hy hpx hpy
  obtain ⟨x0, hx0, ex⟩ := map_some_inv ((hs t).symm.trans (by rw [hx]; rfl))
  obtain ⟨y0, hy0, ey⟩ := map_some_inv ((hs u).symm.trans (by rw [hy]; rfl))
  exact h t u x0 y0 p hx0 hy0 (by rw [ex]; exact hpx) (by rw [ey]; exact hpy)

theorem contiguous_of_same {b b' : Board} (hs : CommentsSame b b') (h : Contiguous b) : Contiguous b' := by
  intro t x hx
  obtain ⟨x0, hx0, ex⟩ := map_some_inv ((hs t).symm.trans (by rw [hx]; rfl))
  rw [← ex]
  exact h t x0 hx0

theorem findComment_eq (b : Board) (r : Ref) :
    findComment b r = ((b[r.1]?).map Task.comments).bind fun cs => cs.find? (·.ref == r) := by
  unfold findComment
  cases b[r.1]? <;> rfl

theorem findComment_same {b b' : Board} (hs : CommentsSame b b') (r : Ref) : findComment b' r = findComment b r := by
  rw [findComment_eq, findComment_eq, hs]

theorem ownerKept_of_same {b b' : Board} (hs : CommentsSame b b') (h : OwnerKept b) : OwnerKept b' := by
  intro t x hx d hd hk r hr
  obtain ⟨x0, hx0, ex⟩ := map_some_inv ((hs t).symm.trans (by rw [hx]; rfl))
  rw [findComment_same hs]
  exact h t x0 hx0 d (by rw [ex]; exact hd) hk r hr

theorem partsClosed_of_same {b b' : Board} (hs : StatesSame b b') (h : PartsClosed b) : PartsClosed b' := by
  intro t x hx p hp
  obtain ⟨x0, hx0, ex⟩ := map_some_inv ((hs t).symm.trans (by rw [hx]; rfl))
  simp only [Prod.mk.injEq] at ex
  obtain ⟨y0, hy0, h1, h2⟩ := h t x0 hx0 p (by rw [ex.2]; exact hp)
  have hy := hs p
  rw [hy0] at hy
  obtain ⟨y, hy', ey⟩ := map_some_inv hy
  simp only [Prod.mk.injEq] at ey
  exact ⟨y, hy', by rw [← ex.1, ey.1]; exact h1, by rw [← ex.1, ey.1]; exact h2⟩

/-! The state-sensitive invariant. -/

def PartsClosedAt (b : Board) (t : Nat) : Prop :=
  ∀ x : Task, b[t]? = some x → ∀ p ∈ x.parts, ∃ y : Task, b[p]? = some y ∧
    (x.state ≠ .open → y.state ≠ .open) ∧ (x.state = .completed → y.state = .completed)

def PartsExist (b : Board) : Prop := ∀ (t : Nat) (x : Task), b[t]? = some x → ∀ p ∈ x.parts, ∃ y : Task, b[p]? = some y

theorem exist_of_closed {b : Board} (h : PartsClosed b) : PartsExist b := by
  intro t x hx p hp
  obtain ⟨y, hy, _⟩ := h t x hx p hp
  exact ⟨y, hy⟩

theorem pc_completeOne {b : Board} (h : PartsClosed b) (n : Nat) : PartsClosed (completeOne b n) := by
  unfold completeOne
  cases hn : b[n]? with
  | none => exact h
  | some x =>
    simp only
    split
    · rename_i hg
      simp only [Bool.and_eq_true, beq_iff_eq] at hg
      have hpc : ∀ p ∈ x.parts, isCompleted b p = true := List.all_eq_true.mp hg.2
      intro t z hz p hp
      rw [get_setState] at hz
      rw [get_setState]
      by_cases e : n = t
      · subst e
        rw [hn] at hz
        simp only [Option.map_some, ite_true, Option.some.injEq] at hz
        subst hz
        obtain ⟨y, hy, hyc⟩ := isCompleted_iff.mp (hpc p hp)
        have hpn : n ≠ p := by
          intro e; subst e; rw [hn] at hy; cases hy; rw [hg.1] at hyc; cases hyc
        exact ⟨y, by simp [hpn, hy], fun _ => by rw [hyc]; simp, fun _ => hyc⟩
      · simp only [e, ite_false] at hz
        obtain ⟨y, hy, h1, h2⟩ := h t z hz p hp
        by_cases ep : n = p
        · subst ep
          rw [hn] at hy; cases hy
          exact ⟨{ x with state := .completed }, by simp [hn], fun _ => by simp, fun _ => rfl⟩
        · exact ⟨y, by simp [ep, hy], h1, h2⟩
    · exact h

theorem pc_autoUp : ∀ (f : Nat) (b : Board) (n : Nat), PartsClosed b → PartsClosed (autoUp b f n)
  | 0, b, n, h => h
  | f + 1, b, n, h => by
    unfold autoUp
    split
    · split
      · split
        · exact pc_autoUp f _ _ (pc_completeOne h _)
        · exact h
      · exact h
    · exact h

theorem pc_stop {b : Board} (h : PartsClosed b) {s : List Nat} (hd : downClosed b s = true) :
    PartsClosed (setAll b s .stopped) := by
  intro t z hz p hp
  rw [get_setAll] at hz
  by_cases ht : t ∈ s
  · simp only [ht, ite_true] at hz
    obtain ⟨x, hx, ez⟩ := map_some_inv hz
    subst ez
    obtain ⟨y, hy, _, _⟩ := h t x hx p hp
    by_cases hps : p ∈ s
    · exact ⟨{ y with state := .stopped }, by simp [get_setAll, hps, hy], by simp, by simp⟩
    · refine ⟨y, by simp [get_setAll, hps, hy], fun _ hyo => ?_, by simp⟩
      obtain ⟨x', hx', _, hcl⟩ := downClosed_spec hd ht
      rw [hx] at hx'; cases hx'
      exact hps (hcl p hp (isOpen_iff.mpr ⟨y, hy, hyo⟩))
  · simp only [ht, ite_false] at hz
    obtain ⟨y, hy, h1, h2⟩ := h t z hz p hp
    by_cases hps : p ∈ s
    · obtain ⟨y', hy', hyo, _⟩ := downClosed_spec hd hps
      rw [hy] at hy'; cases hy'
      refine ⟨{ y with state := .stopped }, by simp [get_setAll, hps, hy], fun hz' => absurd hyo (h1 hz'), fun hzc => ?_⟩
      have := h2 hzc; rw [hyo] at this; cases this
    · exact ⟨y, by simp [get_setAll, hps, hy], h1, h2⟩

theorem pc_reopen {b : Board} {c : List Nat} (he : PartsExist b) (hc : ∀ t, t ∉ c → PartsClosedAt b t)
    (hu : upClosed b c = true) : PartsClosed (setAll b c .open) := by
  intro t z hz p hp
  rw [get_setAll] at hz
  by_cases ht : t ∈ c
  · simp only [ht, ite_true] at hz
    obtain ⟨x, hx, ez⟩ := map_some_inv hz
    subst ez
    obtain ⟨y, hy⟩ := he t x hx p hp
    by_cases hpc : p ∈ c
    · exact ⟨{ y with state := .open }, by simp [get_setAll, hpc, hy], by simp, by simp⟩
    · exact ⟨y, by simp [get_setAll, hpc, hy], by simp, by simp⟩
  · simp only [ht, ite_false] at hz
    have hpc : p ∉ c := fun hpc => ht (upClosed_spec hu hz hpc hp)
    obtain ⟨y, hy, h1, h2⟩ := hc t ht z hz p hp
    exact ⟨y, by simp [get_setAll, hpc, hy], h1, h2⟩

/-! Each write keeps the invariants. -/

theorem partRefusals_nil {b : Board} {n : Nat} {ps : List Nat} (h : partRefusals b n ps = []) :
    (∀ p ∈ ps, ∃ y, b[p]? = some y) ∧ n ∉ ps ∧ ∀ p ∈ ps, ∀ k ∈ listers b p, k = n := by
  unfold partRefusals at h
  simp only [List.append_eq_nil_iff] at h
  obtain ⟨⟨h1, h2⟩, h3⟩ := h
  refine ⟨fun p hp => ?_, fun hn => ?_, fun p hp k hk => ?_⟩
  · split at h1
    · rename_i ha
      have := List.all_eq_true.mp ha p hp
      exact Option.isSome_iff_exists.mp this
    · cases h1
  · split at h2
    · cases h2
    · rename_i hc; exact hc (by simpa using hn)
  · split at h3
    · rename_i ha
      have := List.all_eq_true.mp (List.all_eq_true.mp ha p hp) k hk
      simpa using this
    · cases h3

theorem findComment_insert_fresh {b : Board} {n : Nat} {v : Task} (hn : b[n]? = none) {r : Ref} {e : Comment}
    (h : findComment b r = some e) : findComment (b.insert n v) r = some e := by
  unfold findComment at *
  have : n ≠ r.1 := by
    intro e'; subst e'; rw [hn] at h; cases h
  rw [get_insert]; simp only [this, ite_false]; exact h

theorem findComment_insert_extend {b : Board} {n : Nat} {x v : Task} (hn : b[n]? = some x) {more : List Comment}
    (hv : v.comments = x.comments ++ more) {r : Ref} {e : Comment}
    (h : findComment b r = some e) : findComment (b.insert n v) r = some e := by
  unfold findComment at *
  rw [get_insert]
  by_cases e' : n = r.1
  · subst e'
    rw [hn] at h
    simp only [Option.bind_some] at h
    simp [hv, List.find?_append, h]
  · simp only [e', ite_false]; exact h

theorem file_inv {b b' : Board} {n : Nat} {ps : List Nat} {cr : Nat} {deps : List Nat} {body : Nat}
    (hi : BoardInv b) (h : file b n ps cr deps body = .ok b') : BoardInv b' := by
  unfold file at h
  split at h
  · cases h
  · rename_i hfree
    have hn : b[n]? = none := by simpa using hfree
    split at h
    · rename_i hr
      cases h
      obtain ⟨hex, _, hl⟩ := partRefusals_nil (List.append_eq_nil_iff.mp hr).1
      have hne : ∀ p, (∃ y, b[p]? = some y) → n ≠ p := by
        intro p ⟨y, hy⟩ e; subst e; rw [hn] at hy; cases hy
      constructor
      · intro t z hz p hp
        rw [get_insert] at hz
        by_cases et : n = t
        · simp only [et, ite_true, Option.some.injEq] at hz
          subst hz
          obtain ⟨y, hy⟩ := hex p hp
          exact ⟨y, by rw [get_insert]; simp [hne p ⟨y, hy⟩, hy], by simp, by simp⟩
        · simp only [et, ite_false] at hz
          obtain ⟨y, hy, h1, h2⟩ := hi.partsClosed t z hz p hp
          exact ⟨y, by rw [get_insert]; simp [hne p ⟨y, hy⟩, hy], h1, h2⟩
      · intro t u zt zu p ht hu hpt hpu
        rw [get_insert] at ht hu
        by_cases et : n = t <;> by_cases eu : n = u
        · rw [← et, ← eu]
        · rw [if_pos et] at ht; rw [if_neg eu] at hu
          have := Option.some.inj ht; subst this
          exact absurd (hl p hpt u (mem_listers hu hpu)).symm eu
        · rw [if_neg et] at ht; rw [if_pos eu] at hu
          have := Option.some.inj hu; subst this
          exact absurd (hl p hpu t (mem_listers ht hpt)).symm et
        · simp only [et, eu, ite_false] at ht hu
          exact hi.oneParent t u zt zu p ht hu hpt hpu
      · intro t z hz
        rw [get_insert] at hz
        by_cases et : n = t
        · simp only [et, ite_true, Option.some.injEq] at hz
          subst hz; simp
        · simp only [et, ite_false] at hz
          exact hi.contiguous t z hz
      · intro t z hz d hd hk r hr
        rw [get_insert] at hz
        by_cases et : n = t
        · simp only [et, ite_true, Option.some.injEq] at hz
          subst hz; simp at hd
        · simp only [et, ite_false] at hz
          obtain ⟨e, he, hek, ho⟩ := hi.ownerKept t z hz d hd hk r hr
          exact ⟨e, findComment_insert_fresh hn he, hek, ho⟩
    · cases h

theorem exist_insert {b : Board} (he : PartsExist b) {n : Nat} {x x' : Task} (hn : b[n]? = some x)
    (hex : ∀ p ∈ x'.parts, ∃ y, b[p]? = some y) (hnp : n ∉ x'.parts) : PartsExist (b.insert n x') := by
  intro t z hz p hp
  rw [get_insert] at hz
  by_cases et : n = t
  · simp only [et, ite_true, Option.some.injEq] at hz
    subst hz
    obtain ⟨y, hy⟩ := hex p hp
    have : n ≠ p := fun e => hnp (e ▸ hp)
    exact ⟨y, by rw [get_insert]; simp [this, hy]⟩
  · simp only [et, ite_false] at hz
    obtain ⟨y, hy⟩ := he t z hz p hp
    by_cases ep : n = p
    · exact ⟨x', by rw [get_insert]; simp [ep]⟩
    · exact ⟨y, by rw [get_insert]; simp [ep, hy]⟩

theorem closedAt_insert {b : Board} (hi : PartsClosed b) {n : Nat} {x x' : Task} (hn : b[n]? = some x)
    (hst : x'.state = x.state) : ∀ t, t ≠ n → PartsClosedAt (b.insert n x') t := by
  intro t htn z hz p hp
  rw [get_insert] at hz
  have et : n ≠ t := fun e => htn e.symm
  simp only [et, ite_false] at hz
  obtain ⟨y, hy, h1, h2⟩ := hi t z hz p hp
  by_cases ep : n = p
  · subst ep
    rw [hn] at hy; cases hy
    exact ⟨x', by rw [get_insert]; simp, by rw [hst]; exact h1, by rw [hst]; exact h2⟩
  · exact ⟨y, by rw [get_insert]; simp [ep, hy], h1, h2⟩

theorem closed_insert {b : Board} (hi : PartsClosed b) {n : Nat} {x x' : Task} (hn : b[n]? = some x)
    (hst : x'.state = x.state) (hex : ∀ p ∈ x'.parts, ∃ y, b[p]? = some y) (hnp : n ∉ x'.parts)
    (hsub : x.state = .open ∨ ∀ p ∈ x'.parts, p ∈ x.parts) : PartsClosed (b.insert n x') := by
  intro t z hz p hp
  by_cases et : n = t
  · rw [get_insert] at hz
    simp only [et, ite_true, Option.some.injEq] at hz
    subst hz; subst et
    have hpn : n ≠ p := fun e => hnp (e ▸ hp)
    rcases hsub with ho | hs
    · obtain ⟨y, hy⟩ := hex p hp
      exact ⟨y, by rw [get_insert]; simp [hpn, hy], fun h => absurd (hst.trans ho) h, fun h => by rw [hst, ho] at h; cases h⟩
    · obtain ⟨y, hy, h1, h2⟩ := hi n x hn p (hs p hp)
      exact ⟨y, by rw [get_insert]; simp [hpn, hy], by rw [hst]; exact h1, by rw [hst]; exact h2⟩
  · exact closedAt_insert hi hn hst t (fun e => et e.symm) z hz p hp

theorem oneParent_insert {b : Board} (h : OneParent b) {n : Nat} {x' : Task}
    (hl : ∀ p ∈ x'.parts, ∀ k ∈ listers b p, k = n) : OneParent (b.insert n x') := by
  intro t u zt zu p ht hu hpt hpu
  rw [get_insert] at ht hu
  by_cases et : n = t <;> by_cases eu : n = u
  · rw [← et, ← eu]
  · rw [if_pos et] at ht; rw [if_neg eu] at hu
    have := Option.some.inj ht; subst this
    exact absurd (hl p hpt u (mem_listers hu hpu)).symm eu
  · rw [if_neg et] at ht; rw [if_pos eu] at hu
    have := Option.some.inj hu; subst this
    exact absurd (hl p hpu t (mem_listers ht hpt)).symm et
  · simp only [et, eu, ite_false] at ht hu
    exact h t u zt zu p ht hu hpt hpu

theorem commentsSame_insert {b : Board} {n : Nat} {x x' : Task} (hn : b[n]? = some x) (hc : x'.comments = x.comments) :
    CommentsSame b (b.insert n x') := by
  intro t
  rw [get_insert]
  by_cases et : n = t
  · subst et; simp [hn, hc]
  · simp [et]

theorem reopenUp_spec {b b' : Board} {n : Nat} (h : reopenUp b n = some b') :
    upClosed b (chainUp b 64 n) = true ∧ b' = setAll b (chainUp b 64 n) .open := by
  unfold reopenUp at h
  dsimp only at h
  split at h
  · rename_i hu; cases h; exact ⟨hu, rfl⟩
  · cases h

theorem inv_of_same {b b' : Board} (hi : BoardInv b) (hc : PartsClosed b') (hp : PartsSame b b') (hm : CommentsSame b b') :
    BoardInv b' :=
  ⟨hc, oneParent_of_same hp hi.oneParent, contiguous_of_same hm hi.contiguous, ownerKept_of_same hm hi.ownerKept⟩

theorem inv_autoUp {b : Board} (hi : BoardInv b) (n : Nat) : BoardInv (autoUp (completeOne b n) 64 n) :=
  inv_of_same hi (pc_autoUp _ _ _ (pc_completeOne hi.partsClosed n))
    (partsSame_trans (partsSame_completeOne b n) (partsSame_autoUp _ _ _))
    (commentsSame_trans (commentsSame_completeOne b n) (commentsSame_autoUp _ _ _))

theorem resolve_inv {b b' : Board} {n : Nat} {completed : Bool} (hi : BoardInv b)
    (h : resolve b n completed = .ok b') : BoardInv b' := by
  unfold resolve at h
  split at h
  · cases h
  · split at h
    · cases h
    · split at h
      · split at h
        · cases h; exact inv_autoUp hi n
        · cases h
      · dsimp only at h
        split at h
        · rename_i hd
          cases h
          exact inv_of_same hi (pc_stop hi.partsClosed hd) (partsSame_setAll _ _ _) (commentsSame_setAll _ _ _)
        · cases h

theorem reopen_inv {b b' : Board} {n : Nat} (hi : BoardInv b) (h : reopen b n = .ok b') : BoardInv b' := by
  unfold reopen at h
  split at h
  · split at h
    · rename_i b2 hr
      cases h
      obtain ⟨hu, rfl⟩ := reopenUp_spec hr
      exact inv_of_same hi (pc_reopen (exist_of_closed hi.partsClosed) (fun t _ => hi.partsClosed t) hu)
        (partsSame_setAll _ _ _) (commentsSame_setAll _ _ _)
    · cases h
  · cases h

theorem edit_inv {b b' : Board} {n : Nat} {ps : List Nat} {cr body : Nat} {base : Option Nat} {dc : Bool}
    (hi : BoardInv b) (h : edit b n ps cr body base dc = .ok b') : BoardInv b' := by
  unfold edit at h
  split at h
  · cases h
  · rename_i x hn
    split at h
    · cases h
    · split at h
      · cases h
      · rename_i hr
        obtain ⟨hex, hnp, hl⟩ := partRefusals_nil hr
        let x' : Task := { x with parts := ps, criteria := cr, body := body }
        have hp1 : OneParent (b.insert n x') := oneParent_insert hi.oneParent hl
        have hm1 : CommentsSame b (b.insert n x') := commentsSame_insert hn rfl
        have he1 : PartsExist (b.insert n x') := exist_insert (exist_of_closed hi.partsClosed) hn hex hnp
        have hc1 := closedAt_insert (x' := x') hi.partsClosed hn rfl
        have ct1 := contiguous_of_same hm1 hi.contiguous
        have ok1 := ownerKept_of_same hm1 hi.ownerKept
        dsimp only at h
        split at h
        · split at h
          · rename_i b2 hre
            cases h
            obtain ⟨hu, rfl⟩ := reopenUp_spec hre
            have hcl : ∀ t, t ∉ chainUp (b.insert n x') 64 n → PartsClosedAt (b.insert n x') t :=
              fun t ht => hc1 t (fun e => ht (e ▸ mem_chainUp_self _ _ _))
            exact ⟨pc_reopen he1 hcl hu, oneParent_of_same (partsSame_setAll _ _ _) hp1,
              contiguous_of_same (commentsSame_setAll _ _ _) ct1, ownerKept_of_same (commentsSame_setAll _ _ _) ok1⟩
          · cases h
        · rename_i hng
          split at h
          · rename_i hgo
            cases h
            have hopen : x.state = .open := by simp at hgo; exact hgo.1.1.1.1
            exact inv_autoUp ⟨closed_insert (x' := x') hi.partsClosed hn rfl hex hnp (.inl hopen), hp1, ct1, ok1⟩ n
          · cases h
            have hsub : x.state = .open ∨ ∀ p ∈ ps, p ∈ x.parts := by
              by_cases ho : x.state = .open
              · exact .inl ho
              · right
                intro p hp
                have : (ps.any fun p => !x.parts.contains p) = false := by simp_all
                simp [List.any_eq_false] at this
                exact this p hp
            exact ⟨closed_insert (x' := x') hi.partsClosed hn rfl hex hnp hsub, hp1, ct1, ok1⟩

theorem depend_inv {b b' : Board} {n : Nat} {deps : List Nat} (hi : BoardInv b) (h : depend b n deps = .ok b') :
    BoardInv b' := by
  unfold depend at h
  split at h
  · cases h
  · rename_i x hn
    split at h
    · cases h
    · split at h
      · cases h
      · cases h
        have hs : StatesSame b (b.insert n { x with depends := deps }) := by
          intro t; rw [get_insert]; by_cases et : n = t
          · subst et; simp [hn]
          · simp [et]
        have hp : PartsSame b (b.insert n { x with depends := deps }) := by
          intro t; rw [get_insert]; by_cases et : n = t
          · subst et; simp [hn]
          · simp [et]
        exact inv_of_same hi (partsClosed_of_same hs hi.partsClosed) hp (commentsSame_insert hn rfl)

theorem decisionRefusals_supersedes {b : Board} {n : Nat} {c : Comment} (h : decisionRefusals b n c = []) {r : Ref}
    (hr : c.supersedes = some r) :
    ∃ e, findComment b r = some e ∧ e.kind = .decision ∧ (isOwnerDecider e = true → isOwnerDecider c = true) := by
  unfold decisionRefusals at h
  simp only [List.append_eq_nil_iff] at h
  have h2 := h.2
  rw [hr] at h2
  simp only [List.append_eq_nil_iff] at h2
  replace h2 := h2.1
  split at h2
  · rename_i e he
    split at h2
    · rename_i hk
      simp only [Bool.and_eq_true, beq_iff_eq] at hk
      refine ⟨e, he, hk.1, fun ho => ?_⟩
      split at h2
      · cases h2
      · rename_i hno; simp_all
    · cases h2
  · cases h2

theorem post_inv {b b' : Board} {n : Nat} {c : Comment} (hi : BoardInv b)
    (hd : c.kind = .decision → decisionRefusals b n c = []) (h : post b n c = .ok b') : BoardInv b' := by
  unfold post at h
  split at h
  · cases h
  · rename_i x hn
    cases h
    let c' : Comment := { c with ref := (n, x.comments.length + 1) }
    let x' : Task := { x with comments := x.comments ++ [c'] }
    have hs : StatesSame b (b.insert n x') := by
      intro t; rw [get_insert]; by_cases et : n = t
      · subst et; simp [hn, x']
      · simp [et]
    have hp : PartsSame b (b.insert n x') := by
      intro t; rw [get_insert]; by_cases et : n = t
      · subst et; simp [hn, x']
      · simp [et]
    have keep : ∀ r e, findComment b r = some e → findComment (b.insert n x') r = some e :=
      fun r e he => findComment_insert_extend hn rfl he
    refine ⟨partsClosed_of_same hs hi.partsClosed, oneParent_of_same hp hi.oneParent, ?_, ?_⟩
    · intro t z hz
      rw [get_insert] at hz
      by_cases et : n = t
      · simp only [et, ite_true, Option.some.injEq] at hz
        subst hz; subst et
        have := hi.contiguous n x hn
        simp [x', c', List.range_succ, this]
      · simp only [et, ite_false] at hz
        exact hi.contiguous t z hz
    · intro t z hz d hdm hk r hr
      rw [get_insert] at hz
      by_cases et : n = t
      · simp only [et, ite_true, Option.some.injEq] at hz
        subst hz; subst et
        simp only [x', List.mem_append, List.mem_singleton] at hdm
        rcases hdm with hdm | rfl
        · obtain ⟨e, he, hek, ho⟩ := hi.ownerKept n x hn d hdm hk r hr
          exact ⟨e, keep r e he, hek, ho⟩
        · obtain ⟨e, he, hek, ho⟩ := decisionRefusals_supersedes (hd hk) hr
          exact ⟨e, keep r e he, hek, fun h1 => by simpa [isOwnerDecider, c'] using ho h1⟩
      · simp only [et, ite_false] at hz
        obtain ⟨e, he, hek, ho⟩ := hi.ownerKept t z hz d hdm hk r hr
        exact ⟨e, keep r e he, hek, ho⟩

/-! The promises of `resolve` and `reopen` themselves. -/

/-- G5: `resolve` refuses a closed task, and completes one only with every part closed as completed. -/
theorem resolve_guard {b b' : Board} {n : Nat} {completed : Bool} (h : resolve b n completed = .ok b') :
    ∃ x, b[n]? = some x ∧ x.state = .open ∧ (completed = true → partsCompleted b x.parts = true) := by
  unfold resolve at h
  split at h
  · cases h
  · rename_i x hn
    split at h
    · cases h
    · rename_i ho
      refine ⟨x, hn, by simpa using ho, fun hc => ?_⟩
      subst hc
      simp only [ite_true] at h
      split at h
      · assumption
      · cases h

/-- G5: a not-planned resolve stops the task, and so, by `board_inv`, every part under it. -/
theorem resolve_stops {b b' : Board} {n : Nat} (h : resolve b n false = .ok b') : ∃ y, b'[n]? = some y ∧ y.state = .stopped := by
  unfold resolve at h
  split at h
  · cases h
  · rename_i x hn
    split at h
    · cases h
    · simp only [Bool.false_eq_true, ite_false] at h
      split at h
      · cases h
        refine ⟨{ x with state := .stopped }, ?_, rfl⟩
        rw [get_setAll]
        simp [mem_openBelow_self b 63 n, hn]
      · cases h

/-- G6: `reopen` opens the task and each task above it. -/
theorem reopen_opens_chain {b b' : Board} {n : Nat} (h : reopen b n = .ok b') :
    ∀ c ∈ chainUp b 64 n, ∀ x, b[c]? = some x → b'[c]? = some { x with state := .open } := by
  unfold reopen at h
  split at h
  · split at h
    · rename_i b2 hr
      cases h
      obtain ⟨_, rfl⟩ := reopenUp_spec hr
      intro c hc x hx
      rw [get_setAll]
      simp [hc, hx]
    · cases h
  · cases h

/-- G6: `reopen` moves a task only to open, so an open one stays as it is. -/
theorem reopen_only_opens {b b' : Board} {n : Nat} (h : reopen b n = .ok b') :
    ∀ (t : Nat) (y : Task), b'[t]? = some y → ∃ x : Task, b[t]? = some x ∧ (y = x ∨ y = { x with state := .open }) := by
  unfold reopen at h
  split at h
  · split at h
    · rename_i b2 hr
      cases h
      obtain ⟨_, rfl⟩ := reopenUp_spec hr
      intro t y hy
      rw [get_setAll] at hy
      split at hy
      · obtain ⟨x, hx, rfl⟩ := map_some_inv hy
        exact ⟨x, hx, .inr rfl⟩
      · exact ⟨y, hy, .inl rfl⟩
    · cases h
  · cases h

end Proofs
