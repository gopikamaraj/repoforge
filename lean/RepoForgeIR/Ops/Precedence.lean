/-
`resolve_precedence`: the first source in the parameter's order that has data; `default` always has data.
ir.md "Interpreter semantics" 3: without an order, cli > env > config > default (restricted to the sources the
parameter reads, LN-D11); `default` is appended when an order leaves it out.
-/
import RepoForgeIR.Ops.Config

namespace RF

def standardOrder : List Source := [.cli, .env, .config, .dflt]

/-- The first `resolve_precedence` order of parameter `i`. -/
def precedenceOf? (i : Nat) : List Node → Option (List Source)
  | [] => none
  | { op := .precedence q order, .. } :: rest => if q = i then some order else precedenceOf? i rest
  | _ :: rest => precedenceOf? i rest

/-- The sources parameter `i` reads (its read_source ops). -/
def readsOf (i : Nat) : List Node → List Source
  | [] => []
  | { op := .readSource q src _, .. } :: rest => if q = i then src :: readsOf i rest else readsOf i rest
  | _ :: rest => readsOf i rest

def orderOf (s : Spec) (i : Nat) : List Source :=
  let o := match precedenceOf? i s.ops with
    | some o => o
    | none =>
      let reads := readsOf i s.ops
      if reads.isEmpty then standardOrder else standardOrder.filter (fun x => memB x reads)
  if memB .dflt o then o else o ++ [.dflt]

/-- One source's data for parameter `i`. -/
def rawOf (s : Spec) (i : Nat) (p : Param) (occ : List Occ) (inp : Input) : Source → M (Option Val)
  | .cli => rawCli p occ
  | .env => rawEnv s i p inp.env
  | .config => rawConfigOf s i p inp  -- v1.9 E1: `rawConfig` unless the spec has a `configLookup` op
  | .dflt => (rawDefault s i p inp.defaults).map some

def firstWith (s : Spec) (i : Nat) (p : Param) (occ : List Occ) (inp : Input) : List Source → M (Source × Val)
  | [] => throw .unsupported  -- unreachable: every order ends with `default`, which always has data
  | src :: rest => do
    match ← rawOf s i p occ inp src with
    | some v => pure (src, v)
    | none => firstWith s i p occ inp rest

/-- The resolved source and raw value of parameter `i`. -/
def resolve (s : Spec) (i : Nat) (p : Param) (occ : List Occ) (inp : Input) : M (Source × Val) :=
  firstWith s i p occ inp (orderOf s i)

end RF
