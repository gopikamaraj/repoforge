/-
v1.9 E6: laws of the `suffix` predicate, proved once for all inputs on the definition the certificates evaluate
(docs/v19/DESIGN.md §8).

S1 Every listed suffix is accepted at the end of any text.
S2 Adding a suffix never rejects more.
S3 Case-insensitive checking does not see ASCII case.
-/
import RepoForgeIR.Ops.Process
import RepoForgeIR.Laws.ValueMap

namespace RF.Laws

open RF

theorem startsWith_append (s t : Txt) : Txt.startsWith (s ++ t) s = true := by
  induction s with
  | nil => cases t <;> rfl
  | cons c cs ih => simp [Txt.startsWith, ih]

theorem endsWith_append (p v : Txt) : Txt.endsWith (p ++ v) v = true := by
  simp [Txt.endsWith, List.reverse_append, startsWith_append]

/-- S1: a text that is any prefix followed by a listed suffix passes (case-sensitive reading). -/
theorem suffix_listed_accepted (vals : List Txt) (dotlessOk : Bool) (p v : Txt) (h : v ∈ vals) :
    suffixOk vals true false dotlessOk (p ++ v) = true := by
  simp only [suffixOk, Bool.or_eq_true, List.any_eq_true]
  exact Or.inr ⟨v, h, by simp [endsWith_append]⟩

/-- S1, case-insensitive: a prefix followed by a listed suffix in any ASCII case passes. -/
theorem suffix_listed_accepted_folded (vals : List Txt) (dotlessOk : Bool) (p v : Txt) (h : v ∈ vals) :
    suffixOk vals false false dotlessOk (p ++ v) = true := by
  simp only [suffixOk, Bool.or_eq_true, List.any_eq_true]
  refine Or.inr ⟨v, h, ?_⟩
  simp [Txt.lower, List.map_append, endsWith_append]

/-- S2: more suffixes never reject more. -/
theorem suffix_monotone (vals : List Txt) (x : Txt) (cs anywhere dotlessOk : Bool) (t : Txt)
    (h : suffixOk vals cs anywhere dotlessOk t = true) :
    suffixOk (x :: vals) cs anywhere dotlessOk t = true := by
  simp only [suffixOk, Bool.or_eq_true, List.any_eq_true, List.mem_cons] at h ⊢
  rcases h with h | ⟨v, hv, hv'⟩
  · exact Or.inl h
  · exact Or.inr ⟨v, Or.inr hv, hv'⟩

/-- S3: lower-casing the text first does not change a case-insensitive check (no dot test involved). -/
theorem suffix_case_blind (vals : List Txt) (anywhere : Bool) (t : Txt) :
    suffixOk vals false anywhere false (Txt.lower t) = suffixOk vals false anywhere false t := by
  simp [suffixOk, lower_idem]

end RF.Laws
