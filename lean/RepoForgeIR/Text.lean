/-
Text for the IR semantics (LN-D1).

Text is a list of Unicode code points (`List Nat`), not `String`: every comparison the kernel makes is then a
comparison of natural-number literals, which the kernel decides by its built-in arithmetic, and no proof depends on
how `String` is represented internally. `t!"abc"` writes such a list from a string literal.
-/


namespace RF

/-- Text: Unicode code points. -/
abbrev Txt := List Nat


/-- `t!"abc"` is the code-point list `[97, 98, 99]`. -/
macro:max "t!" s:str : term => do
  let cs := s.getString.toList
  let elems : Array (Lean.TSyntax `term) := cs.toArray.map fun c => Lean.Syntax.mkNumLit (toString c.toNat)
  `(([$elems,*] : Txt))

namespace Txt

/-- Whitespace as Python's `str.isspace` sees it (the code points `str.split()` and `str.strip()` use). -/
def isSpace (c : Nat) : Bool :=
  (9 ≤ c && c ≤ 13) || (28 ≤ c && c ≤ 32) || c == 0x85 || c == 0xa0 || c == 0x1680 ||
  (0x2000 ≤ c && c ≤ 0x200a) || c == 0x2028 || c == 0x2029 || c == 0x202f || c == 0x205f || c == 0x3000

/-- ASCII lower case (LN-D7: the IR's texts are ASCII; non-ASCII letters are left as they are). -/
def lowerC (c : Nat) : Nat := if 65 ≤ c && c ≤ 90 then c + 32 else c
def upperC (c : Nat) : Nat := if 97 ≤ c && c ≤ 122 then c - 32 else c

/-- ASCII letters and digits (LN-D7). -/
def isAlnum (c : Nat) : Bool := (48 ≤ c && c ≤ 57) || (65 ≤ c && c ≤ 90) || (97 ≤ c && c ≤ 122)

def lower (s : Txt) : Txt := s.map lowerC
def upper (s : Txt) : Txt := s.map upperC

def dropSpace : Txt → Txt
  | [] => []
  | c :: cs => if isSpace c then dropSpace cs else c :: cs

/-- `str.strip()`. -/
def strip (s : Txt) : Txt := (dropSpace (dropSpace s).reverse).reverse

/-- `str.split()`: runs of whitespace separate items; no empty items. -/
def splitWsAux : Txt → Txt → List Txt → List Txt
  | [], cur, acc => (if cur.isEmpty then acc else cur.reverse :: acc).reverse
  | c :: cs, cur, acc =>
    if isSpace c then splitWsAux cs [] (if cur.isEmpty then acc else cur.reverse :: acc)
    else splitWsAux cs (c :: cur) acc

def splitWs (s : Txt) : List Txt := splitWsAux s [] []

def startsWith : Txt → Txt → Bool
  | _, [] => true
  | [], _ :: _ => false
  | c :: cs, d :: ds => c == d && startsWith cs ds

/-- `s.partition(sep)` for a non-empty `sep`: (before, found, after). Structural on `s`. -/
def partition (sep : Txt) : Txt → Txt × Bool × Txt
  | [] => ([], false, [])
  | c :: cs =>
    if startsWith (c :: cs) sep then ([], true, (c :: cs).drop sep.length)
    else
      let (b, f, a) := partition sep cs
      (c :: b, f, a)

/-- `s.split(sep)` for a non-empty `sep`, with fuel `s.length + 1` (each round consumes at least one code point). -/
def splitOnAux (sep : Txt) : Nat → Txt → List Txt
  | 0, s => [s]
  | n + 1, s =>
    match partition sep s with
    | (b, true, a) => b :: splitOnAux sep n a
    | (b, false, _) => [b]

def splitOn (sep : Txt) (s : Txt) : List Txt := splitOnAux sep (s.length + 1) s

/-- Decimal digits of a natural number. -/
def natDigitsAux : Nat → Nat → Txt → Txt
  | 0, _, acc => acc
  | fuel + 1, n, acc =>
    let acc' := (48 + n % 10) :: acc
    if n < 10 then acc' else natDigitsAux fuel (n / 10) acc'

def ofNat (n : Nat) : Txt := natDigitsAux (n + 1) n []

def ofInt : Int → Txt
  | .ofNat n => ofNat n
  | .negSucc n => 45 :: ofNat (n + 1)

/-- `", ".join(xs)` and friends. -/
def join (sep : Txt) : List Txt → Txt
  | [] => []
  | [x] => x
  | x :: xs => x ++ sep ++ join sep xs

/-- Python `int(text)` for a stripped decimal text: optional sign, digits with single underscores between them.
`none` when Python would raise. -/
def digitsVal : Txt → Option Nat
  | [] => none
  | cs =>
    let rec go : Txt → Nat → Bool → Option Nat
      | [], acc, lastUnderscore => if lastUnderscore then none else some acc
      | c :: rest, acc, lastUnderscore =>
        if 48 ≤ c && c ≤ 57 then go rest (acc * 10 + (c - 48)) false
        else if c == 95 && !lastUnderscore then go rest acc true
        else none
    match cs with
    | c :: _ => if c == 95 then none else go cs 0 false
    | [] => none

def parseInt (s : Txt) : Option Int :=
  match strip s with
  | 45 :: rest => (digitsVal rest).map fun n => -(n : Int)
  | 43 :: rest => (digitsVal rest).map fun n => (n : Int)
  | cs => (digitsVal cs).map fun n => (n : Int)

/-- Python `repr()` of a text, as CPython prints it for the printable ASCII texts the IR uses (LN-D8): single
quotes unless the text contains a single quote and no double quote; backslashes and the chosen quote escaped. -/
def reprBody (q : Nat) : Txt → Txt
  | [] => []
  | c :: cs =>
    if c == 92 then 92 :: 92 :: reprBody q cs
    else if c == q then 92 :: c :: reprBody q cs
    else if c == 10 then 92 :: 110 :: reprBody q cs
    else if c == 9 then 92 :: 116 :: reprBody q cs
    else if c == 13 then 92 :: 114 :: reprBody q cs
    else c :: reprBody q cs

def repr (s : Txt) : Txt :=
  let q := if s.contains 39 && !s.contains 34 then 34 else 39
  q :: reprBody q s ++ [q]

/-- Is every code point printable ASCII (the domain `repr` above is exact on)? -/
def printableAscii (s : Txt) : Bool := s.all fun c => 32 ≤ c && c ≤ 126

end Txt
end RF
