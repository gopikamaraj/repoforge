/-
Laws of the operations, proved once for all inputs (∀), on the definitions the certificates evaluate.

Law 7: `validate` is idempotent (a validation only checks; running it twice is running it once).
Law 3: `accumulate` with a maximum never lets a count above the maximum through.
-/
import RepoForgeIR.Ops.Checks

namespace RF.Laws

open RF

/-- Law 7. Validating twice is validating once: the check changes nothing and its verdict is the same. -/
theorem validate_idempotent (s : Spec) (p : Param) (j i onErr : Nat) (pr : Pred) (v raw : Val) :
    (validateOne s p j i onErr pr v raw >>= fun _ => validateOne s p j i onErr pr v raw) =
      validateOne s p j i onErr pr v raw := by
  cases h : validateOne s p j i onErr pr v raw with
  | error e => rfl
  | ok u => cases u; simp only [bind, Except.bind]

/-- Law 3 (inclusive maximum): when `accumulate` lets a value through from a counted source, its count is at most
the maximum. -/
theorem accumulate_never_above_max (s : Spec) (j i : Nat) (p : Param) (src : Source) (v : Val) (m : Nat)
    (cs : List Source) (onErr : Nat) (n : Int)
    (hpass : accumulate s j i p src v (some m) true cs onErr = .ok ())
    (hcounted : memB src cs = true) (hn : usesOf p v = .ok n) :
    n ≤ m := by
  unfold accumulate at hpass
  simp only [hcounted, ite_true, hn, bind, Except.bind] at hpass
  by_cases hgt : n > (m : Int)
  · simp only [hgt, ite_true] at hpass
    unfold failWith at hpass
    split at hpass <;> (try split at hpass) <;> simp_all [throw, throwThe, MonadExceptOf.throw] <;>
      cases hpass
  · omega

/-- Law 3 (exclusive maximum): the count stays below the maximum. -/
theorem accumulate_exclusive_below_max (s : Spec) (j i : Nat) (p : Param) (src : Source) (v : Val) (m : Nat)
    (cs : List Source) (onErr : Nat) (n : Int)
    (hpass : accumulate s j i p src v (some m) false cs onErr = .ok ())
    (hcounted : memB src cs = true) (hn : usesOf p v = .ok n) :
    n < m := by
  unfold accumulate at hpass
  simp only [hcounted, ite_true, hn, bind, Except.bind] at hpass
  by_cases hge : n ≥ (m : Int)
  · simp only [hge, ite_true, Bool.false_eq_true, ite_false] at hpass
    unfold failWith at hpass
    split at hpass <;> (try split at hpass) <;> simp_all [throw, throwThe, MonadExceptOf.throw] <;>
      cases hpass
  · omega

end RF.Laws
