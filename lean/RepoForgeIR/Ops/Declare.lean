/-
`declare_check` (catalogue-changes.md row 10): checks that run when an option is declared, before any invocation.
The first check in op order whose tests all hold rejects the declaration; missing attributes take the check's
defaults.
-/
import RepoForgeIR.Ops.Common

namespace RF

inductive DeclOutcome where
  | ok
  /-- rejected by the check at this op index, raising this error class -/
  | err (cls : DeclClass) (op : Nat)
  deriving DecidableEq, Repr, Inhabited

/-- One attribute test. Python compares with `==`: an int test also holds for the bool of the same value (LN-D12),
a bool test requires a bool. -/
def DeclTest.holds (full : List (Txt × Scalar)) : DeclTest → Bool
  | .isBool a b => lookup? a full = some (.bool b)
  | .isNone a => match lookup? a full with
    | none => true
    | some .none => true
    | some _ => false
  | .isStr a t => lookup? a full = some (.str t)
  | .isInt a i => match lookup? a full with
    | some (.int j) => i = j
    | some (.bool b) => i = (if b then 1 else 0)
    | _ => false

def declareAux (attrs : List (Txt × Scalar)) : List Node → Nat → DeclOutcome
  | [], _ => .ok
  | { op := .declareCheck tests defaults cls, .. } :: rest, j =>
    if tests.all (DeclTest.holds (attrs ++ defaults)) then .err cls j else declareAux attrs rest (j + 1)
  | _ :: rest, j => declareAux attrs rest (j + 1)

/-- The verdict on declaring an option with these attributes. -/
def declare (s : Spec) (attrs : List (Txt × Scalar)) : DeclOutcome := declareAux attrs s.ops 0

end RF
