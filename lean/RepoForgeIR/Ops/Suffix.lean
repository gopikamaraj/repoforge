/-
v1.9 E6: the text tests of the `suffix` predicate (docs/v19/DESIGN.md §8). Structural, Bool-valued.
-/
import RepoForgeIR.Text

namespace RF.Txt

/-- `s.endswith(suf)`. -/
def endsWith (s suf : Txt) : Bool := startsWith s.reverse suf.reverse

/-- `sub in s`. Structural on `s`. -/
def containsT (sub : Txt) : Txt → Bool
  | [] => sub.isEmpty
  | c :: cs => startsWith (c :: cs) sub || containsT sub cs

end RF.Txt

namespace RF

/-- Whether a text passes `suffix vals caseSensitive anywhere dotlessOk` (ASCII folding unless case-sensitive). -/
def suffixOk (vals : List Txt) (cs anywhere dotlessOk : Bool) (t : Txt) : Bool :=
  let fold : Txt → Txt := fun x => if cs then x else Txt.lower x
  (dotlessOk && !t.contains 46) ||
    vals.any (fun v => if anywhere then Txt.containsT (fold v) (fold t) else Txt.endsWith (fold t) (fold v))

end RF
