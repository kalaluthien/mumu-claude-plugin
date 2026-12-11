import proofs.names

/-! One task's records: its comments, and what `model.questions`, `model.holder_values`, `model.status` and
`rules.waiting` derive from them (SM2, SM3, SM4), and the write gate `rules.write_refusals` with use-board's
`park_refusals` (G7, G8). -/

namespace Proofs

/-- `<n>#comment-<k>` as `model.stored` reads it. -/
abbrev Ref := Nat × Nat

inductive Kind | question | report | decision | event | note
  deriving DecidableEq, Repr, Inhabited

structure Comment where
  kind : Kind
  ref : Ref
  author : Name
  holders : Option (List Name) := none
  decider : Option Name := none
  asksOwner : Bool := false
  answers : Option (List Ref) := none
  again : Option Ref := none
  supersedes : Option Ref := none
  deriving DecidableEq, Repr, Inhabited

structure Question where
  ask : Comment
  links : List Ref
  answered : Bool
  deriving Repr

/-- A question with `again` joins the first question holding that ref. -/
def joinFirst (r : Ref) (ref : Ref) : List Question → Option (List Question)
  | [] => none
  | q :: qs =>
    if q.links.contains r then some ({ q with links := q.links ++ [ref] } :: qs)
    else (joinFirst r ref qs).map (q :: ·)

/-- Whether a decision settles QUESTION: the owner's any, anyone else's one not asked of the owner. -/
def mayAnswer (c : Comment) (q : Question) : Bool :=
  deciderRole (c.decider.getD []) == .owner || !q.ask.asksOwner

def settle (c : Comment) (named : List Ref) (q : Question) : Question :=
  if !q.answered && mayAnswer c q && q.links.any named.contains then { q with answered := true } else q

def addRecord (qs : List Question) (c : Comment) : List Question :=
  match c.kind with
  | .question =>
    match c.again.bind (fun r => joinFirst r c.ref qs) with
    | some joined => joined
    | none => qs ++ [{ ask := c, links := [c.ref], answered := false }]
  | .decision =>
    match c.answers with
    | some named => qs.map (settle c named)
    | none => qs
  | _ => qs

/-- `model.questions`. -/
def questions (cs : List Comment) : List Question := cs.foldl addRecord []

def openQuestions (cs : List Comment) : List Question := (questions cs).filter (!·.answered)

def ownerAsked (cs : List Comment) : Bool := (openQuestions cs).any (·.ask.asksOwner)

/-- The latest holders a record set, `model.status(...).recorded`. -/
def holders (cs : List Comment) : Option (List Name) := (cs.filterMap Comment.holders).getLast?

def parked (cs : List Comment) : Bool :=
  match holders cs with
  | some names => names.contains owner
  | none => false

inductive Wait | owner | parked | blocked | held | ready
  deriving DecidableEq, Repr

/-- `model.waiting`: blocked by its own blockers, or every open part blocked. -/
def waiting (blocked : Bool) (openParts : List Bool) : Bool :=
  blocked || (!openParts.isEmpty && openParts.all id)

/-- `model.status(task, blockers, parts=...).wait` with no live list, so every recorded holder counts. -/
def wait (cs : List Comment) (blocked : Bool) (openParts : List Bool) : Wait :=
  if ownerAsked cs then .owner
  else if parked cs then .parked
  else if waiting blocked openParts then .blocked
  else match holders cs with
    | some (_ :: _) => .held
    | _ => .ready

/-- SM3: the pane's wait and the heartbeat's are one: a task that waits on a task never shows as held or ready. -/
theorem one_wait (cs : List Comment) (blocked : Bool) (openParts : List Bool) (h : waiting blocked openParts = true) :
    wait cs blocked openParts ≠ .held ∧ wait cs blocked openParts ≠ .ready := by
  unfold wait
  split
  · simp
  · split
    · simp
    · simp [h]

/-! The write gate. -/

/-- `rules.write_kind` of a comment's fields; `board.comment` gates every comment as the verb `comment`. -/
inductive WriteKind | comment | decision | hold | ownerDecision | file | edit | title | resolve | reopen | depend
  deriving DecidableEq, Repr

def commentKind (c : Comment) : WriteKind :=
  match c.decider with
  | none => if c.holders.isSome then .hold else .comment
  | some d => if d == owner then .ownerDecision else .decision

/-- `rules.MAY`: the roles that may write each kind (none is a session in no team). -/
def may : WriteKind → Option Role → Bool
  | .comment, _ => true
  | .ownerDecision, some .manager | .ownerDecision, some .worker => true
  | .ownerDecision, _ => false
  | _, some .sentinel => false
  | _, _ => true

structure Writer where
  name : Name
  role : Option Role
  deriving Repr

/-- `rules.write_refusals` for a comment; QUOTED is whether every `>` quote is words the owner typed in the session. -/
def gateRefusals (w : Writer) (c : Comment) (quoted : Bool) : List String :=
  let k := commentKind c
  (if may k w.role then [] else ["the role may not write this kind"]) ++
  (if k == .decision && c.decider != some w.name then ["a decision is its writer's own"] else []) ++
  (if k == .ownerDecision && !quoted then ["the quote is no words the owner typed"] else [])

/-- use-board's `park_refusals`: `owner` holds alone, and only the owner's word unparks. -/
def parkRefusals (cs : List Comment) (c : Comment) : List String :=
  match c.holders with
  | none => []
  | some names =>
    if names.contains owner then (if names == [owner] then [] else ["owner holds alone"])
    else if c.decider != some owner && parked cs then ["only the owner's word unparks"]
    else []

theorem gate_sentinel_only_comments (w : Writer) (c : Comment) (q : Bool) (h : w.role = some .sentinel)
    (ok : gateRefusals w c q = []) : commentKind c = .comment := by
  unfold gateRefusals at ok
  cases hk : commentKind c <;> simp_all [may]

theorem gate_decision_is_own (w : Writer) (c : Comment) (q : Bool)
    (hk : commentKind c = .decision) (ok : gateRefusals w c q = []) : c.decider = some w.name := by
  unfold gateRefusals at ok
  simp only [hk] at ok
  by_cases h : c.decider = some w.name
  · exact h
  · simp_all

theorem gate_owner_decision_quotes (w : Writer) (c : Comment) (q : Bool)
    (hk : commentKind c = .ownerDecision) (ok : gateRefusals w c q = []) : q = true ∧ (w.role = some .manager ∨ w.role = some .worker) := by
  unfold gateRefusals at ok
  simp only [hk] at ok
  cases hr : w.role with
  | none => simp_all [may]
  | some r => cases r <;> cases q <;> simp_all [may]

/-- D17: a worker records an owner decision whenever the owner typed the words into it. -/
theorem ex_worker_owner_decision :
    gateRefusals { name := "a-worker".toList, role := some .worker }
      { kind := .decision, ref := (1, 1), author := "a-worker".toList, decider := some owner } true = [] := by decide

theorem park_owner_alone (cs : List Comment) (c : Comment) (names : List Name)
    (h : c.holders = some names) (hown : owner ∈ names) (ok : parkRefusals cs c = []) : names = [owner] := by
  unfold parkRefusals at ok
  rw [h] at ok
  have : names.contains owner = true := by simpa using hown
  simp only [this, ite_true] at ok
  by_cases e : names = [owner]
  · exact e
  · simp_all

theorem park_unpark_needs_owner (cs : List Comment) (c : Comment) (names : List Name)
    (hp : parked cs = true) (h : c.holders = some names) (hn : owner ∉ names) (ok : parkRefusals cs c = []) :
    c.decider = some owner := by
  unfold parkRefusals at ok
  rw [h] at ok
  have : names.contains owner = false := by simpa using hn
  simp only [this] at ok
  by_cases e : c.decider = some owner
  · exact e
  · simp_all

/-- SM4: a record other than a question or a decision, an event with `answers` included, leaves every question as it was. -/
theorem only_decisions_answer (qs : List Question) (c : Comment) (hq : c.kind ≠ .question) (hd : c.kind ≠ .decision) :
    addRecord qs c = qs := by
  unfold addRecord
  cases hk : c.kind <;> simp_all

/-- A non-owner decision never settles a question asked of the owner. -/
theorem settle_owner_needs_owner (c : Comment) (named : List Ref) (q : Question)
    (hq : q.ask.asksOwner = true) (hk : c.kind = .decision) (hd : deciderRole (c.decider.getD []) ≠ .owner)
    (hopen : q.answered = false) : (settle c named q).answered = false := by
  simp [settle, mayAnswer, hq, hk, hd, hopen]

end Proofs
