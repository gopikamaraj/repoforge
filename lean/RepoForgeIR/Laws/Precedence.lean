/-
Law 2: `resolve_precedence` returns the highest-priority source that has data, and when no other source has data it
falls back to the default.
-/
import RepoForgeIR.Ops.Precedence

namespace RF.Laws

open RF

/-- Law 2 (first with data). If resolution picks `src` with value `v`, then `src` is in the order, it has data `v`,
and every source ranked above it has none. -/
theorem precedence_first_with_data (s : Spec) (i : Nat) (p : Param) (occ : List Occ) (inp : Input) :
    ∀ (order : List Source) (src : Source) (v : Val),
      firstWith s i p occ inp order = .ok (src, v) →
      ∃ pre post, order = pre ++ src :: post ∧ rawOf s i p occ inp src = .ok (some v) ∧
        ∀ x ∈ pre, rawOf s i p occ inp x = .ok none := by
  intro order
  induction order with
  | nil =>
    intro src v h
    simp [firstWith, throw, throwThe, MonadExceptOf.throw] at h
  | cons x xs ih =>
    intro src v h
    unfold firstWith at h
    cases hx : rawOf s i p occ inp x with
    | error e =>
      rw [hx] at h
      cases h
    | ok r =>
      rw [hx] at h
      cases r with
      | some w =>
        simp only [bind, Except.bind, pure, Except.pure] at h
        cases h
        exact ⟨[], xs, rfl, hx, by simp⟩
      | none =>
        simp only [bind, Except.bind] at h
        obtain ⟨pre, post, ho, hs, hp⟩ := ih src v h
        refine ⟨x :: pre, post, by simp [ho], hs, ?_⟩
        intro y hy
        cases hy with
        | head => exact hx
        | tail _ hy => exact hp y hy

/-- Law 2 (fallback). When every source in the order other than the default has no data, the result is the
default's value (or the default's own failure). -/
theorem precedence_falls_back_to_default (s : Spec) (i : Nat) (p : Param) (occ : List Occ) (inp : Input) :
    ∀ (order : List Source), Source.dflt ∈ order →
      (∀ x ∈ order, x ≠ Source.dflt → rawOf s i p occ inp x = .ok none) →
      firstWith s i p occ inp order = (rawDefault s i p inp.defaults).map (fun d => (Source.dflt, d)) := by
  intro order
  induction order with
  | nil => intro h; cases h
  | cons x xs ih =>
    intro hd hnone
    unfold firstWith
    by_cases hx : x = Source.dflt
    · subst hx
      simp only [rawOf]
      cases hr : rawDefault s i p inp.defaults <;> rfl
    · have hxn := hnone x (List.mem_cons_self ..) hx
      rw [hxn]
      simp only [bind, Except.bind]
      apply ih
      · cases hd with
        | head => exact absurd rfl hx
        | tail _ h => exact h
      · intro y hy hyd
        exact hnone y (List.mem_cons_of_mem _ hy) hyd

end RF.Laws
