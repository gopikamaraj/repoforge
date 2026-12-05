/-
Laws of the cross-parameter relations.

Law 1: a symmetric `conflict` does not depend on the order of its two parameters.
Law 4: `require_together` reports nothing exactly when all or none of its members are given.
-/
import RepoForgeIR.Ops.Checks

namespace RF.Laws

open RF

theorem sortNat_pair (a b : Nat) : sortNat [a, b] = sortNat [b, a] := by
  simp only [sortNat, insertNat]
  by_cases h1 : b ≤ a <;> by_cases h2 : a ≤ b <;> simp [h1, h2] <;> omega

/-- Law 1. Swapping the two parameters of a symmetric conflict gives the same violations, so the same outcome. -/
theorem conflict_symmetric (srcOf : Nat → Source) (posOf : Nat → Nat) (j a b : Nat) (ex : List Source)
    (onErr : Nat) :
    conflict srcOf posOf j [a, b] true ex onErr = conflict srcOf posOf j [b, a] true ex onErr := by
  simp only [conflict, sortNat_pair a b, ite_true]

theorem mem_insertNat (x y : Nat) (l : List Nat) : y ∈ insertNat x l ↔ y = x ∨ y ∈ l := by
  induction l with
  | nil => simp [insertNat]
  | cons z zs ih =>
    simp only [insertNat]
    split
    · simp [List.mem_cons]
    · rw [List.mem_cons, ih, List.mem_cons]
      constructor
      · intro h
        rcases h with h | h | h
        · exact Or.inr (Or.inl h)
        · exact Or.inl h
        · exact Or.inr (Or.inr h)
      · intro h
        rcases h with h | h | h
        · exact Or.inr (Or.inl h)
        · exact Or.inl h
        · exact Or.inr (Or.inr h)

theorem mem_sortNat (y : Nat) (l : List Nat) : y ∈ sortNat l ↔ y ∈ l := by
  induction l with
  | nil => simp [sortNat]
  | cons z zs ih => simp [sortNat, mem_insertNat, ih]

theorem memB_iff {α : Type} [DecidableEq α] (a : α) (l : List α) : memB a l = true ↔ a ∈ l := by
  induction l with
  | nil => simp [memB]
  | cons x xs ih =>
    unfold memB
    by_cases h : x = a
    · subst h; simp
    · rw [ite_cond_eq_false _ _ (eq_false h), ih, List.mem_cons]
      constructor
      · exact Or.inr
      · intro hh
        cases hh with
        | inl e => exact absurd e.symm h
        | inr hh => exact hh

/-- Law 4. A `require_together` group raises nothing exactly when every member is given or none is
(given: its source is one of the explicit sources). -/
theorem requireTogether_all_or_none (srcOf : Nat → Source) (j : Nat) (ps : List Nat) (ex : List Source)
    (onErr : Nat) :
    requireTogether srcOf j ps ex onErr = [] ↔
      ((∀ n ∈ ps, srcOf n ∈ ex) ∨ (∀ n ∈ ps, srcOf n ∉ ex)) := by
  have hmem : ∀ n, n ∈ sortNat ps ↔ n ∈ ps := fun n => mem_sortNat n ps
  have consOf : ∀ (l : List Nat) (x : Nat), x ∈ l → ∃ y t, l = y :: t := by
    intro l x hx
    cases l with
    | nil => simp at hx
    | cons y t => exact ⟨y, t, rfl⟩
  unfold requireTogether
  dsimp only
  split
  · next n0 t0 g0 t1 m0 t2 h0 h1 h2 =>
    simp only [List.cons_ne_nil, false_iff]
    intro h
    have hg0 : g0 ∈ List.filter (fun n => memB (srcOf n) ex) (sortNat ps) := by rw [h1]; simp
    have hm0 : m0 ∈ List.filter (fun n => !memB n (List.filter (fun n => memB (srcOf n) ex) (sortNat ps)))
        (sortNat ps) := by rw [h2]; simp
    rw [List.mem_filter, memB_iff] at hg0
    rw [List.mem_filter] at hm0
    have hmsrc : srcOf m0 ∉ ex := by
      intro hc
      have hin : memB m0 (List.filter (fun n => memB (srcOf n) ex) (sortNat ps)) = true := by
        rw [memB_iff, List.mem_filter, memB_iff]; exact ⟨hm0.1, hc⟩
      simp [hin] at hm0
    cases h with
    | inl hall => exact hmsrc (hall m0 ((hmem m0).1 hm0.1))
    | inr hnone => exact hnone g0 ((hmem g0).1 hg0.1) hg0.2
  · next hno =>
    simp only [true_iff]
    by_cases hall : ∀ n ∈ ps, srcOf n ∈ ex
    · exact Or.inl hall
    · refine Or.inr (fun b hb hbin => ?_)
      apply hall
      intro a ha
      by_cases hain : srcOf a ∈ ex
      · exact hain
      · exfalso
        obtain ⟨n0, t0, e0⟩ := consOf _ b ((hmem b).2 hb)
        have hgb : b ∈ List.filter (fun n => memB (srcOf n) ex) (sortNat ps) := by
          rw [List.mem_filter, memB_iff]; exact ⟨(hmem b).2 hb, hbin⟩
        obtain ⟨g0, t1, e1⟩ := consOf _ b hgb
        have hma : a ∈ List.filter (fun n => !memB n (List.filter (fun n => memB (srcOf n) ex) (sortNat ps)))
            (sortNat ps) := by
          rw [List.mem_filter]
          refine ⟨(hmem a).2 ha, ?_⟩
          cases hc : memB a (List.filter (fun n => memB (srcOf n) ex) (sortNat ps))
          · rfl
          · rw [memB_iff, List.mem_filter, memB_iff] at hc
            exact absurd hc.2 hain
        obtain ⟨m0, t2, e2⟩ := consOf _ a hma
        exact hno n0 t0 g0 t1 m0 t2 e0 e1 e2

end RF.Laws
