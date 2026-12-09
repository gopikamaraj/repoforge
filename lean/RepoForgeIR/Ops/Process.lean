/-
A parameter's own operations after its source is resolved, in topological order: `accumulate`, `parse`
(list_with_separator, key_value), `validate` (one_of, length, required), then the builtin type conversion.
ir.md "Interpreter semantics" 4; catalogue table rows `parse`, `validate`, `accumulate`.
-/
import RepoForgeIR.Ops.Precedence
import RepoForgeIR.Ops.Suffix
import RepoForgeIR.Ops.Default

namespace RF

def optsOffered (i : Nat) : Offered := [(.paramOpts, .opts i)]

/-! ### accumulate -/

/-- The number of uses a value counts (a count parameter's value, else its number of items). -/
def usesOf (p : Param) (v : Val) : M Int :=
  if p.count then
    match v with
    | .one (.int n) => pure n
    | _ => throw .unsupported
  else
    match v with
    | .many xs => pure xs.length
    | .one .none => pure 0
    | .one (.str t) => pure t.length
    | .one (.kv _ _) => pure 2
    | _ => throw .unsupported

def accumulate (s : Spec) (j i : Nat) (p : Param) (src : Source) (v : Val)
    (maxCount : Option Nat) (inclusive : Bool) (countSources : List Source) (onErr : Nat) : M Unit :=
  match maxCount with
  | none => pure ()
  | some m =>
    if memB src countSources then do
      let n ← usesOf p v
      if (if inclusive then n > (m : Int) else n ≥ (m : Int)) then
        failWith s j onErr (some i)
          (optsOffered i ++ [(.count, .nat n.toNat), (.limit, .nat m)])
      else pure ()
    else pure ()

/-! ### parse -/

def inRanges (c : Nat) : List (Nat × Nat) → Bool
  | [] => false
  | (lo, hi) :: rest => (lo ≤ c && c ≤ hi) || inRanges c rest

def KeyPat.matches (k : KeyPat) : Txt → Bool
  | [] => false
  | c :: cs => inRanges c k.first && cs.all (fun d => inRanges d k.rest)

def parseKV (s : Spec) (j i : Nat) (sep : Txt) (pat : KeyPat) (strip : Bool) (onErr : Nat) : Scalar → M Scalar
  | .kv k v => pure (.kv k v)
  | .str t =>
    let text := if strip then Txt.strip t else t
    match Txt.partition sep text with
    | (k, true, v) =>
      if pat.matches k then pure (.kv k v)
      else failWith s j onErr (some i) (optsOffered i ++ [(.rawRepr, .repr (.one (.str t))), (.rawStr, .str (.one (.str t)))])
    | (_, false, _) =>
      failWith s j onErr (some i) (optsOffered i ++ [(.rawRepr, .repr (.one (.str t))), (.rawStr, .str (.one (.str t)))])
  | _ => throw .unsupported

/-- v1.9 E5: the number a name stands for (ASCII case folded unless `cs`); a number of the table passes through. -/
def lookupName (cs : Bool) (t : Txt) : List (Txt × Int) → Option Int
  | [] => none
  | (k, v) :: rest => if (if cs then t else Txt.lower t) = k then some v else lookupName cs t rest

def parseVM (s : Spec) (j i : Nat) (entries : List (Txt × Int)) (cs missFirst : Bool) (onErr : Nat) :
    Scalar → M Scalar
  | .int n =>
    if memB n (entries.map Prod.snd) then pure (.int n)
    else failWith s j onErr (some i) (optsOffered i ++ [(.rawRepr, .repr (.one (.int n))), (.rawStr, .str (.one (.int n)))])
  | .str t =>
    match lookupName cs t entries with
    | some v => pure (.int v)
    | none =>
      match missFirst, entries with
      | true, (_, v) :: _ => pure (.int v)
      | _, _ => failWith s j onErr (some i) (optsOffered i ++ [(.rawRepr, .repr (.one (.str t))), (.rawStr, .str (.one (.str t)))])
  | x => failWith s j onErr (some i) (optsOffered i ++ [(.rawRepr, .repr (.one x)), (.rawStr, .str (.one x))])

def splitList (sep : Txt) (stripItems dropEmpty : Bool) (t : Txt) : List Scalar :=
  let items := Txt.splitOn sep t
  let items := if stripItems then items.map Txt.strip else items
  let items := if dropEmpty then items.filter (fun x => !x.isEmpty) else items
  items.map .str

/-! ### validate -/

def hasValueParse (i : Nat) : List Node → Bool
  | [] => false
  | { op := .parse q (.keyValue _ _ _) _, .. } :: rest => q = i || hasValueParse i rest
  | { op := .parse q (.valueMap _ _ _) _, .. } :: rest => q = i || hasValueParse i rest
  | _ :: rest => hasValueParse i rest


def scalarText? (x : Scalar) : Option Txt := x.str?

def validateOne (s : Spec) (p : Param) (j i : Nat) (onErr : Nat) (pr : Pred) (v raw : Val) : M Unit :=
  let base : Offered := optsOffered i ++ [(.rawRepr, .repr raw), (.rawStr, .str raw), (.valueStr, .str v)]
  match pr with
  | .required => pure ()
  | .oneOf vals cs =>
    let ok : M Bool := match v with
      | .one (.str t) => pure (if cs then memB t vals else memB (Txt.lower t) (vals.map Txt.lower))
      | .one x =>
        if cs then pure false
        else match scalarText? x with
          | some t => pure (memB (Txt.lower t) (vals.map Txt.lower))
          | none => throw .unsupported
      | .many _ => pure false
    let offered : Offered := base ++ [(.choices, .strs vals), (.choicesRepr, .reprs vals)]
    do
      if ← ok then pure () else failWith s j onErr (some i) offered
  | .range mn mx minIncl maxIncl =>
    -- the number checked: an int (a bool counts as 0/1, as in Python); text of an int-typed parameter without a
    -- value-producing parse is converted first; anything else is not checked
    let num : M (Option Int) := match v with
      | .one (.int n) => pure (some n)
      | .one (.bool b) => pure (some (if b then 1 else 0))
      | .one (.str t) =>
        if p.ty = t!"int" && !hasValueParse i s.ops then
          match Txt.parseInt t with
          | some n => pure (some n)
          | none => throw .unsupported
        else pure none
      | _ => pure none
    do
      match ← num with
      | none => pure ()
      | some n =>
        let off (b : Nat) : Offered := base ++ [(.bound, .nat b), (.limit, .nat b)]
        match mn with
        | some m =>
          if (if minIncl then n < m else n ≤ m) then failWith s j onErr (some i) (off m)
          else match mx with
            | some m' => if (if maxIncl then n > m' else n ≥ m') then failWith s j onErr (some i) (off m') else pure ()
            | none => pure ()
        | none =>
          match mx with
          | some m' => if (if maxIncl then n > m' else n ≥ m') then failWith s j onErr (some i) (off m') else pure ()
          | none => pure ()
  | .regex pat =>
    match v with
    | .one x =>
      match scalarText? x with
      | some t => if pat.matches t then pure () else failWith s j onErr (some i) base
      | none => throw .unsupported
    | .many _ => throw .unsupported
  | .suffix vals cs anywhere dotlessOk =>
    match v with
    | .one (.str t) =>
      if suffixOk vals cs anywhere dotlessOk t then pure ()
      else failWith s j onErr (some i) (base ++ [(.choices, .strs vals), (.choicesRepr, .reprs vals)])
    | _ => throw .unsupported
  | .length mn mx minIncl maxIncl _ _ => do
    let n ← match v with
      | .many xs => pure xs.length
      | .one (.str t) => pure t.length
      | .one (.kv _ _) => pure 2
      | _ => throw (.unsupported : Outcome)
    let off (b : Nat) : Offered := base ++ [(.count, .nat n), (.limit, .nat b), (.bound, .nat b)]
    match mn with
    | some m =>
      if (if minIncl then n < m else n ≤ m) then failWith s j onErr (some i) (off m)
      else match mx with
        | some m' => if (if maxIncl then n > m' else n ≥ m') then failWith s j onErr (some i) (off m') else pure ()
        | none => pure ()
    | none =>
      match mx with
      | some m' => if (if maxIncl then n > m' else n ≥ m') then failWith s j onErr (some i) (off m') else pure ()
      | none => pure ()

def validatePairs (s : Spec) (p : Param) (j i onErr : Nat) (pr : Pred) : List Scalar → List Scalar → M Unit
  | x :: xs, r :: rs => do
    validateOne s p j i onErr pr (.one x) (.one r)
    validatePairs s p j i onErr pr xs rs
  | _, _ => pure ()

/-! ### the builtin type conversion (when no value-producing parse applies) -/

/-- A non-boolean flag converts its values by its flag_value's type (the pin, LN-D3). -/
def builtin (p : Param) (x : Scalar) : M Scalar :=
  match (p.kind = .flag && !isBoolFlag p), p.flagValue with
  | true, some (.str _) =>
    match x with
    | .none | .str _ => pure x
    | _ => match x.str? with
      | some t => pure (.str t)
      | none => throw .unsupported
  | true, some (.int _) =>
    match x with
    | .none | .int _ => pure x
    | .bool b => pure (.int (if b then 1 else 0))
    | .str t => match Txt.parseInt t with
      | some n => pure (.int n)
      | none => throw .unsupported
    | .kv _ _ => throw .unsupported
  | _, _ =>
    match x with
    | .str t =>
      if p.ty = t!"int" then
        match Txt.parseInt t with
        | some n => pure (.int n)
        | none => throw .unsupported
      else if p.ty = t!"float" then throw .unsupported
      else if p.ty = t!"bool" then
        match toBool? t with
        | some b => pure (.bool b)
        | none => throw .unsupported
      else pure x
    | _ => pure x

def convert (p : Param) (i : Nat) (s : Spec) (v : Val) : M Val :=
  if hasValueParse i s.ops then pure v
  else if p.multiple || p.variadic then
    match v with
    | .many xs => (xs.mapM (builtin p)).map .many
    | _ => pure v
  else
    match v with
    | .one x => (builtin p x).map .one
    | _ => pure v

/-! ### transform (specgen, SG-D11): only text is lowered or stripped, only an int (not a bool) clamped -/

def transformOne (fn : TFn) : Scalar → Scalar
  | .str t => match fn with
    | .lower => .str (Txt.lower t)
    | .strip => .str (Txt.strip t)
    | .clamp _ _ => .str t
  | .int n => match fn with
    | .clamp mn mx =>
      let n1 := match mx with | some m => (if n > m then m else n) | none => n
      .int (match mn with | some m => (if n1 < m then m else n1) | none => n1)
    | _ => .int n
  | x => x

def transformVal (p : Param) (fn : TFn) : Val → Val
  | .many xs => if p.multiple then .many (xs.map (transformOne fn)) else .many xs
  | .one x => .one (transformOne fn x)

/-! ### the ops of one parameter -/

/-- `required` runs first and even on a missing value. -/
def checkRequired (s : Spec) (i : Nat) (p : Param) (src : Source) (v : Val) : List Nat → M Unit
  | [] => pure ()
  | j :: js =>
    match nth? s.ops j with
    | some { op := .validate q .required onErr, .. } =>
      if q = i && src = .dflt && (v = .one .none || v = .many []) then
        failWith s j onErr (some i) (optsOffered i ++ [(.envvar, .envvar p.envvar)])
      else checkRequired s i p src v js
    | _ => checkRequired s i p src v js

def procOps (s : Spec) (i : Nat) (p : Param) (src : Source) : List Nat → Val → Val → M Val
  | [], v, _ => pure v
  | j :: js, v, raws =>
    match nth? s.ops j with
    | some { op := .accumulate q mc incl cs onErr, .. } =>
      if q = i then do
        accumulate s j i p src v mc incl cs onErr
        procOps s i p src js v raws
      else procOps s i p src js v raws
    | some { op := .parse q g onErr, .. } =>
      if q = i && v != .one .none then
        match g with
        | .listSep sep si de srcs =>
          match v with
          | .one (.str t) =>
            if memB src srcs then
              let items := Val.many (splitList sep si de t)
              procOps s i p src js items items
            else procOps s i p src js v raws
          | _ => procOps s i p src js v raws
        | .keyValue sep pat strip =>
          match p.multiple, v with
          | true, .many xs => do
            let ys ← xs.mapM (parseKV s j i sep pat strip onErr)
            procOps s i p src js (.many ys) v
          | _, .one x => do
            let y ← parseKV s j i sep pat strip onErr x
            procOps s i p src js (.one y) v
          | _, _ => throw .unsupported
        | .valueMap entries cs missFirst =>
          match p.multiple, v with
          | true, .many xs => do
            let ys ← xs.mapM (parseVM s j i entries cs missFirst onErr)
            procOps s i p src js (.many ys) v
          | _, .one x => do
            let y ← parseVM s j i entries cs missFirst onErr x
            procOps s i p src js (.one y) v
          | _, _ => throw .unsupported
      else procOps s i p src js v raws
    | some { op := .transform q fn, .. } =>
      if q = i && v != .one .none then procOps s i p src js (transformVal p fn v) raws
      else procOps s i p src js v raws
    | some { op := .validate q pr onErr, .. } =>
      if q = i && v != .one .none then
        match pr with
        | .required => procOps s i p src js v raws
        | .length _ _ _ _ true skipDefault =>
          if skipDefault && src = .dflt then procOps s i p src js v raws
          else do
            validateOne s p j i onErr pr v raws
            procOps s i p src js v raws
        | _ =>
          match p.multiple, v with
          | true, .many xs => do
            let rs := match raws with
              | .many ys => if ys.length = xs.length then ys else xs
              | _ => xs
            validatePairs s p j i onErr pr xs rs
            procOps s i p src js v raws
          | _, _ => do
            validateOne s p j i onErr pr v raws
            procOps s i p src js v raws
      else procOps s i p src js v raws
    | _ => procOps s i p src js v raws

/-- The processed value of parameter `i` from its resolved source and raw value. -/
def process (s : Spec) (i : Nat) (p : Param) (src : Source) (raw : Val) (topo : List Nat) : M Val := do
  checkRequired s i p src raw topo
  let v ← procOps s i p src topo raw raw
  convert p i s v

end RF
