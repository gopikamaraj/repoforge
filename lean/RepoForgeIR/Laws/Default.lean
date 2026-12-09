/-
v1.9 E3: laws of `default_rule` extend, proved once for all inputs on the definition the certificates evaluate
(docs/v19/DESIGN.md §5).

D1 A spec without a `defaultRule` op for the parameter leaves the resolved value unchanged.
D2 A value from the default is unchanged (the stated rule; `fromDefault` false).
D3 Extending keeps every item: length = default + given, and the default comes first.
D4 Extending with nothing given is the default.
-/
import RepoForgeIR.Ops.Process
import RepoForgeIR.Laws.Suffix

namespace RF.Laws

open RF

/-- D1 -/
theorem defaultExtend_none (s : Spec) (i : Nat) (p : Param) (src : Source) (raw : Val) (inp : Input)
    (h : defaultRuleOf i s.ops = none) : defaultExtend s i p src raw inp = pure raw := by
  simp [defaultExtend, h]

/-- D2 -/
theorem defaultExtend_from_default (s : Spec) (i : Nat) (p : Param) (raw : Val) (inp : Input) (first : Bool)
    (h : defaultRuleOf i s.ops = some (first, false)) : defaultExtend s i p .dflt raw inp = pure raw := by
  simp [defaultExtend, h]

/-- D3 -/
theorem extendWith_length (first : Bool) (d g : List Scalar) :
    (extendWith first d g).length = d.length + g.length := by
  cases first <;> simp [extendWith, Nat.add_comm]

theorem extendWith_first (d g : List Scalar) : extendWith true d g = d ++ g := rfl

/-- D4 -/
theorem extendWith_nothing_given (first : Bool) (d : List Scalar) : extendWith first d [] = d := by
  cases first <;> simp [extendWith]

end RF.Laws
