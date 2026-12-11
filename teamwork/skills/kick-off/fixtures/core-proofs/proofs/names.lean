/-! Names and roles, as `model.role_of`, `model.strict_role`, `model.decider_role` and `model.owns` read them.
A name is a list of characters, so the kernel decides an example over a literal by `decide`. -/

namespace Proofs

abbrev Name := List Char

inductive Role | manager | worker | sentinel
  deriving DecidableEq, Repr, Inhabited

def Role.word : Role → Name
  | .manager => "manager".toList
  | .worker => "worker".toList
  | .sentinel => "sentinel".toList

def roles : List Role := [.manager, .worker, .sentinel]

def owner : Name := "owner".toList

/-- `model.role_of`: the first role whose `-<role>` ends the name. -/
def roleOf (n : Name) : Option Role :=
  roles.find? fun r => ('-' :: r.word).isSuffixOf n

def wordChar (c : Char) : Bool := ('a' ≤ c && c ≤ 'z') || ('0' ≤ c && c ≤ '9')

/-- `[a-z0-9]+(?:-[a-z0-9]+)*`, the project or task words before a team name's role. -/
def baseForm (b : Name) : Bool :=
  (b.splitOn '-').all fun w => !w.isEmpty && w.all wordChar

/-- `model.strict_role`: the role of a whole name of NAME_FORM, `<words>-<role>` with an optional `-next`. -/
def strictRole (n : Name) : Option Role :=
  let next := "-next".toList
  let core := if next.isSuffixOf n then n.take (n.length - next.length) else n
  roles.find? fun r =>
    let suffix := '-' :: r.word
    suffix.isSuffixOf core && baseForm (core.take (core.length - suffix.length))

inductive Decider | owner | manager | worker
  deriving DecidableEq, Repr

/-- `model.decider_role`. -/
def deciderRole (d : Name) : Decider :=
  let next := "-next".toList
  let core := if next.isSuffixOf d then d.take (d.length - next.length) else d
  if d == owner then .owner
  else if d == "manager".toList || roleOf core == some .manager then .manager
  else .worker

/-- The last `/` segment of a branch, which a repository's prefix such as `feature/` leaves. -/
def lastSegment (branch : Name) : Name := (branch.splitOn '/').getLastD []

/-- `model.owns`: a branch is the session's when its last segment is the name or opens with `<name>-`. -/
def owns (name branch : Name) : Bool :=
  lastSegment branch == name || (name ++ ['-']).isPrefixOf (lastSegment branch)

-- the forms `owns` takes and the one workers also used, `<word>-<name>` (D12)
example : owns "audit-worker".toList "audit-worker".toList = true := by decide
example : owns "audit-worker".toList "feature/audit-worker-fixtures".toList = true := by decide
theorem word_before_name_not_owned : owns "audit-worker".toList "fixtures-audit-worker".toList = false := by decide

example : strictRole "teamwork-manager-next".toList = some .manager := by decide
example : strictRole "Audit-worker".toList = none := by decide
example : roleOf "Audit-worker".toList = some .worker := by decide
example : deciderRole "teamwork-manager-next".toList = .manager := by decide

end Proofs
