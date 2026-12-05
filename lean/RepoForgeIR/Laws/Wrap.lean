/-
Laws of `wrap_bulleted_list` (tier promotion, Stage 4), for every input, with standard axioms only.

* L1 determinism: `render` is a function of its inputs.
* L2 blocks: rendering `xs ++ ys` (both non-empty) is rendering `xs`, a newline, then rendering `ys`.
* L3 width: every line fits the width, or holds at most one word.
* L4 words: the lines' words, in order, are exactly the item's words.
* L5 boundary: words that fill the width exactly stay on one line; with the width one less, two or more words
  take at least two lines.
* L6 empty: an empty list renders as the empty text.
-/
import RepoForgeIR.Ops.Wrap

namespace RF.Wrap.Laws

open RF RF.Wrap

/-- L6. -/
theorem render_nil (width : Nat) (first rest : Txt) : render [] width first rest = [] := by
  simp [render, joinWith]

/-- L1 (stated as in `Laws/Policy.lean`): one output, and any output equals it. -/
theorem render_deterministic (items : List Txt) (width : Nat) (first rest : Txt) :
    ∃ o, render items width first rest = o ∧ ∀ o', render items width first rest = o' → o' = o :=
  ⟨_, rfl, fun _ h => h.symm⟩

theorem go_ne_nil (width : Nat) (rest : Txt) (ws : List Txt) :
    ∀ (p : Txt) (cur : List Txt), go width rest ws p cur ≠ [] := by
  induction ws with
  | nil => intro p cur; simp [go]
  | cons w ws ih =>
    intro p cur
    simp only [go]
    split
    · simp
    · exact ih _ _

theorem wrapItem_ne_nil (width : Nat) (first rest t : Txt) : wrapItem width first rest t ≠ [] := by
  simp only [wrapItem, lines, ne_eq, List.map_eq_nil_iff]
  exact go_ne_nil width rest _ first []

theorem flatMap_ne_nil (width : Nat) (first rest : Txt) (xs : List Txt) (h : xs ≠ []) :
    xs.flatMap (wrapItem width first rest) ≠ [] := by
  cases xs with
  | nil => exact absurd rfl h
  | cons x xs =>
    simp only [List.flatMap_cons, ne_eq, List.append_eq_nil_iff, not_and]
    intro hx
    exact absurd hx (wrapItem_ne_nil width first rest x)

theorem joinWith_append (sep : Txt) (a b : List Txt) (ha : a ≠ []) (hb : b ≠ []) :
    joinWith sep (a ++ b) = joinWith sep a ++ sep ++ joinWith sep b := by
  cases a with
  | nil => exact absurd rfl ha
  | cons x xs =>
    cases b with
    | nil => exact absurd rfl hb
    | cons y ys =>
      simp [joinWith, List.flatMap_append, List.append_assoc]

/-- L2. -/
theorem render_append (xs ys : List Txt) (width : Nat) (first rest : Txt) (hx : xs ≠ []) (hy : ys ≠ []) :
    render (xs ++ ys) width first rest = render xs width first rest ++ [10] ++ render ys width first rest := by
  simp only [render, List.flatMap_append]
  exact joinWith_append _ _ _ (flatMap_ne_nil width first rest xs hx) (flatMap_ne_nil width first rest ys hy)

/-- L4 (general form). -/
theorem go_words (width : Nat) (rest : Txt) (ws : List Txt) :
    ∀ (p : Txt) (cur : List Txt), (go width rest ws p cur).flatMap Prod.snd = cur ++ ws := by
  induction ws with
  | nil => intro p cur; simp [go]
  | cons w ws ih =>
    intro p cur
    simp only [go]
    split
    · simp [List.flatMap_cons, ih]
    · rw [ih]; simp

/-- L4: the words of one item's lines are the item's words (`str.split()`), in order. -/
theorem lines_words (width : Nat) (first rest t : Txt) :
    (lines width first rest t).flatMap Prod.snd = Txt.splitWs t := by
  simp [lines, go_words]

/-- A line fits the width or holds at most one word. -/
def Fits (width : Nat) (l : Txt × List Txt) : Prop := lineLen l.1 l.2 ≤ width ∨ l.2.length ≤ 1

theorem go_fits (width : Nat) (rest : Txt) (ws : List Txt) :
    ∀ (p : Txt) (cur : List Txt), Fits width (p, cur) → ∀ l ∈ go width rest ws p cur, Fits width l := by
  induction ws with
  | nil =>
    intro p cur h l hl
    simp [go] at hl
    subst hl; exact h
  | cons w ws ih =>
    intro p cur h l hl
    simp only [go] at hl
    split at hl
    · rcases List.mem_cons.mp hl with e | hl
      · subst e; exact h
      · exact ih rest [w] (Or.inr (by simp)) l hl
    · rename_i hc
      apply ih p (cur ++ [w]) _ l hl
      by_cases he : cur = []
      · subst he; exact Or.inr (by simp)
      · exact Or.inl (by
          have : ¬ width < lineLen p (cur ++ [w]) := fun hw => hc ⟨he, hw⟩
          exact Nat.le_of_not_lt this)

/-- L3: every line of an item fits the width or holds at most one word; a line's text length is `lineLen`. -/
theorem lines_fit (width : Nat) (first rest t : Txt) :
    ∀ l ∈ lines width first rest t, Fits width l :=
  go_fits width rest _ first [] (Or.inr (by simp))

theorem lineText_length (l : Txt × List Txt) : (lineText l).length = lineLen l.1 l.2 := by
  simp [lineText, lineLen]

theorem joinWith_length_append_le (sep : Txt) (a b : List Txt) :
    (joinWith sep a).length ≤ (joinWith sep (a ++ b)).length := by
  cases a with
  | nil => simp [joinWith]
  | cons x xs => simp [joinWith, List.flatMap_append]

theorem lineLen_append_le (p : Txt) (a b : List Txt) : lineLen p a ≤ lineLen p (a ++ b) := by
  simp only [lineLen]
  have := joinWith_length_append_le [32] a b
  omega

theorem go_one_line (width : Nat) (rest : Txt) (ws : List Txt) :
    ∀ (p : Txt) (cur : List Txt), lineLen p (cur ++ ws) ≤ width → go width rest ws p cur = [(p, cur ++ ws)] := by
  induction ws with
  | nil => intro p cur _; simp [go]
  | cons w ws ih =>
    intro p cur h
    simp only [go]
    have hle : lineLen p (cur ++ [w]) ≤ width := by
      have := lineLen_append_le p (cur ++ [w]) ws
      simp only [List.append_assoc, List.cons_append, List.nil_append] at this
      omega
    have hc : ¬ (cur ≠ [] ∧ width < lineLen p (cur ++ [w])) := fun ⟨_, hw⟩ => by omega
    rw [ite_cond_eq_false _ _ (eq_false hc), ih p (cur ++ [w]) (by simpa using h)]
    simp

/-- L5, first half: words whose line is exactly the width (or less) stay on one line. -/
theorem fits_one_line (width : Nat) (first rest : Txt) (ws : List Txt) (h : lineLen first ws ≤ width) :
    go width rest ws first [] = [(first, ws)] := by
  simpa using go_one_line width rest ws first [] (by simpa using h)

theorem go_head (width : Nat) (rest : Txt) (ws : List Txt) :
    ∀ (p : Txt) (cur : List Txt), (go width rest ws p cur).head?.map Prod.fst = some p := by
  induction ws with
  | nil => intro p cur; simp [go]
  | cons w ws ih =>
    intro p cur
    simp only [go]
    split
    · simp
    · exact ih _ _

/-- L5, second half: two or more words whose line would be one character over the width take at least two
lines. -/
theorem over_two_lines (width : Nat) (first rest : Txt) (ws : List Txt) (h2 : 2 ≤ ws.length)
    (hw : lineLen first ws = width + 1) : 2 ≤ (go width rest ws first []).length := by
  have hne := go_ne_nil width rest ws first []
  have hfit := go_fits width rest ws first [] (Or.inr (by simp))
  have hwords := go_words width rest ws first []
  have hhead := go_head width rest ws first []
  generalize hg : go width rest ws first [] = ls at hne hfit hwords hhead
  match ls, hne with
  | [l], _ =>
    simp at hwords hhead
    have hl := hfit l (by simp)
    unfold Fits at hl
    rw [hwords, hhead] at hl
    omega
  | _ :: _ :: _, _ => simp

end RF.Wrap.Laws
