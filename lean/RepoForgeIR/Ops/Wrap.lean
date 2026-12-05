/-
`wrap_bulleted_list` (tier promotion; the function-surface op frozen at commit 55ae2bc).

The Python semantics (`src/repoforge/ir/extensions/wrap_bulleted_list/semantics.py`) after argument binding and
prefix evaluation: each item is split into words with `str.split()` (`Txt.splitWs`); lines are filled greedily with
whole words, the width counting the prefix; a word that does not fit on a fresh line stays alone on its line; every
item gives at least one line; all lines of all items are joined by a newline.

A line is kept as a pair (prefix, words) and rendered as `prefix ++ joinWith " " words`, so laws about words and
widths are stated on the pairs.
-/
import RepoForgeIR.Text

namespace RF.Wrap

open RF

/-- `sep.join(ws)`. -/
def joinWith (sep : Txt) : List Txt → Txt
  | [] => []
  | w :: ws => w ++ ws.flatMap (fun v => sep ++ v)

/-- The length of a line made of `p` and the words `cur`. -/
def lineLen (p : Txt) (cur : List Txt) : Nat := p.length + (joinWith [32] cur).length

/-- The greedy fill. `p`, `cur`: the open line's prefix and words; `rest`: the continuation prefix. -/
def go (width : Nat) (rest : Txt) : List Txt → Txt → List Txt → List (Txt × List Txt)
  | [], p, cur => [(p, cur)]
  | w :: ws, p, cur =>
    if cur ≠ [] ∧ width < lineLen p (cur ++ [w]) then (p, cur) :: go width rest ws rest [w]
    else go width rest ws p (cur ++ [w])

def lineText (l : Txt × List Txt) : Txt := l.1 ++ joinWith [32] l.2

/-- One item's lines, as (prefix, words). -/
def lines (width : Nat) (first rest : Txt) (t : Txt) : List (Txt × List Txt) :=
  go width rest (Txt.splitWs t) first []

def wrapItem (width : Nat) (first rest : Txt) (t : Txt) : List Txt :=
  (lines width first rest t).map lineText

/-- `"\n".join(line for it in items for line in wrap_item(it, ...))`. -/
def render (items : List Txt) (width : Nat) (first rest : Txt) : Txt :=
  joinWith [10] (items.flatMap (wrapItem width first rest))

end RF.Wrap
