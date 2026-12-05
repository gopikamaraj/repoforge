/-
`merge` (catalogue-changes.md row 4): several parameters write one destination; which value the destination keeps.
Members are visited in processing order. `by_source`: a value from a more explicit source (cli > env > config >
default) replaces a less explicit one and is never replaced by it. Otherwise the policy decides: last-wins,
first-wins, explicit-over-default (last-wins, except that when both come from the default, a declared default beats
an auto-derived one), or error (two members supplied from cli or env).

No accepted task uses `merge`, so `eval` does not call it (LN-D15); it is defined here so its law can be stated and
proved on a definition.
-/
import RepoForgeIR.Ops.Common

namespace RF

inductive MergePolicy where
  | lastWins | firstWins | explicitOverDefault | error
  deriving DecidableEq, Repr, Inhabited

/-- A destination candidate: value, source, whether its default was declared, member index. -/
structure Slot where
  val : Val
  src : Source
  declared : Bool
  member : Nat
  deriving DecidableEq, Repr, Inhabited

def Source.rank : Source → Nat
  | .cli => 0 | .env => 1 | .config => 2 | .dflt => 3

/-- The slot after a candidate arrives; `none` for the error policy's conflict (two members from cli or env). -/
def arbitrate (policy : MergePolicy) (bySource : Bool) : Option Slot → Slot → Option Slot
  | none, cand => some cand
  | some old, cand =>
    if bySource && old.src.rank != cand.src.rank then
      some (if cand.src.rank < old.src.rank then cand else old)
    else match policy with
      | .firstWins => some old
      | .explicitOverDefault =>
        if old.src = .dflt && cand.src = .dflt && old.declared && !cand.declared then some old else some cand
      | .error =>
        if (old.src = .cli || old.src = .env) && (cand.src = .cli || cand.src = .env) then none else some cand
      | .lastWins => some cand

end RF
