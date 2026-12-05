/-
Law 5: `merge` with an unset destination is the identity: the first candidate is kept as it is, whatever the policy.
And, by source: a more explicit value is never replaced by a less explicit one.
-/
import RepoForgeIR.Ops.Merge

namespace RF.Laws

open RF

/-- Law 5. Merging a candidate into an unset destination gives the candidate. -/
theorem merge_unset_identity (policy : MergePolicy) (bySource : Bool) (cand : Slot) :
    arbitrate policy bySource none cand = some cand := rfl

/-- By source, the kept value is never less explicit than the one already there. -/
theorem merge_bySource_monotone (policy : MergePolicy) (old cand : Slot) (h : old.src.rank ≠ cand.src.rank) :
    ∃ r, arbitrate policy true (some old) cand = some r ∧ r.src.rank ≤ old.src.rank := by
  have hne : (old.src.rank != cand.src.rank) = true := by simp [h]
  simp only [arbitrate, Bool.true_and, hne, ite_true]
  by_cases hl : cand.src.rank < old.src.rank
  · exact ⟨cand, by simp [hl], Nat.le_of_lt hl⟩
  · exact ⟨old, by simp [hl], Nat.le_refl _⟩

end RF.Laws
