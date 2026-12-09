/-
v1.9 E5: laws of the `value_map` grammar, proved once for all inputs on the definitions the certificates evaluate
(docs/v19/DESIGN.md §7).

M1 A name stands for its number: the first entry whose name equals the (folded) text gives the result.
M2 Case-insensitive lookup does not see case: looking up the lower-cased text is looking up the text.
M3 A number of the table passes through unchanged.
M4 A text that is no name is an error, unless the miss policy (a wrong solution's reading) says otherwise.
-/
import RepoForgeIR.Ops.Process

namespace RF.Laws

open RF

theorem vm_name_hit (cs : Bool) (t k : Txt) (v : Int) (rest : List (Txt × Int))
    (h : (if cs then t else Txt.lower t) = k) :
    lookupName cs t ((k, v) :: rest) = some v := by
  simp [lookupName, h]

theorem lowerC_idem (c : Nat) : Txt.lowerC (Txt.lowerC c) = Txt.lowerC c := by
  unfold Txt.lowerC
  by_cases h1 : 65 ≤ c <;> by_cases h2 : c ≤ 90 <;> simp [h1, h2] <;> omega

theorem lower_idem (t : Txt) : Txt.lower (Txt.lower t) = Txt.lower t := by
  unfold Txt.lower
  rw [List.map_map]
  apply List.map_congr_left
  intro c _
  exact lowerC_idem c

theorem vm_case_blind (t : Txt) (es : List (Txt × Int)) :
    lookupName false (Txt.lower t) es = lookupName false t es := by
  induction es with
  | nil => rfl
  | cons e rest ih =>
    obtain ⟨k, v⟩ := e
    simp only [lookupName, Bool.false_eq_true, ite_false, lower_idem, ih]

theorem vm_number_passes (s : Spec) (j i : Nat) (es : List (Txt × Int)) (cs mf : Bool) (onErr : Nat) (n : Int)
    (h : memB n (es.map Prod.snd) = true) :
    parseVM s j i es cs mf onErr (.int n) = pure (.int n) := by
  simp [parseVM, h]

theorem vm_miss_fails (s : Spec) (j i : Nat) (es : List (Txt × Int)) (cs : Bool) (onErr : Nat) (t : Txt)
    (h : lookupName cs t es = none) :
    parseVM s j i es cs false onErr (.str t) =
      failWith s j onErr (some i) (optsOffered i ++ [(.rawRepr, .repr (.one (.str t))), (.rawStr, .str (.one (.str t)))]) := by
  simp [parseVM, h]

end RF.Laws
