/-
v1.9 E3 `default_rule` (mode extend; docs/v19/DESIGN.md §5): a repeatable option's declared default is the starting
value, so values given from another source are added to it instead of replacing it. Without a `defaultRule` op the
resolved value is unchanged (nothing existing changes).
-/
import RepoForgeIR.Ops.Config

namespace RF

/-- Parameter `i`'s `defaultRule` op, as (default first, extend even a value from the default). -/
def defaultRuleOf (i : Nat) : List Node → Option (Bool × Bool)
  | [] => none
  | { op := .defaultRule q first fromDefault, .. } :: rest =>
    if q = i then some (first, fromDefault) else defaultRuleOf i rest
  | _ :: rest => defaultRuleOf i rest

/-- The default's items and the given items, in the rule's order. -/
def extendWith (first : Bool) (d g : List Scalar) : List Scalar := if first then d ++ g else g ++ d

/-- The resolved value of parameter `i` after its `defaultRule` (the source is unchanged). -/
def defaultExtend (s : Spec) (i : Nat) (p : Param) (src : Source) (raw : Val) (inp : Input) : M Val :=
  match defaultRuleOf i s.ops with
  | none => pure raw
  | some (first, fromDefault) =>
    if src = .dflt && !fromDefault then pure raw
    else do
      let d ← rawDefault s i p inp.defaults
      match raw, d with
      | .many g, .many ds => pure (.many (extendWith first ds g))
      | _, _ => throw .unsupported

end RF
