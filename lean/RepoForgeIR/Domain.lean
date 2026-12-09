/-
The value domain of the IR (docs/research/phase0/ir.md, "Shape of a feature" and "Interpreter semantics";
docs/research/phase1/catalogue-changes.md row 5, the three-state default).

* `Source`: where a parameter's value came from.
* `Scalar` / `Val`: a single value or a list of values (a `multiple` parameter). Python's `None` is `Scalar.none`.
  "Unset" (no default declared) is `Option.none` where a declaration can be absent (`Param.default`).
* `Outcome`: the resolved values with their sources, or an error given as **template id plus structured
  arguments** (LN-D2), or `unsupported` for an invocation outside the invocation model (the Python interpreter
  raises `Unsupported` there; the deriver never keeps such a case).
-/
import RepoForgeIR.Text

namespace RF

inductive Source where
  | cli | env | config | dflt
  deriving DecidableEq, Repr, Inhabited

inductive Scalar where
  | none
  | bool (b : Bool)
  | int (i : Int)
  | str (s : Txt)
  | kv (k v : Txt)
  deriving DecidableEq, Repr, Inhabited

inductive Val where
  | one (s : Scalar)
  | many (xs : List Scalar)
  deriving DecidableEq, Repr, Inhabited

inductive ErrClass where
  | usage | badParameter
  deriving DecidableEq, Repr, Inhabited

/-- One argument of an error template, structured rather than rendered (LN-D2). -/
inductive Arg where
  /-- the option strings of a parameter, as `'-o' / '--output'` -/
  | opts (p : Nat)
  /-- a count, a limit or a bound: `str(n)` -/
  | nat (n : Nat)
  /-- `repr()` of a raw value -/
  | repr (v : Val)
  /-- `str()` of a value -/
  | str (v : Val)
  /-- `", ".join(repr(x) for x in xs)` -/
  | reprs (xs : List Txt)
  /-- `", ".join(xs)` -/
  | strs (xs : List Txt)
  /-- an environment variable name, or `None` -/
  | envvar (e : Option Txt)
  deriving DecidableEq, Repr, Inhabited

structure Err where
  cls : ErrClass
  exit : Nat
  /-- index of the `format_error` op whose template words the error (the template id) -/
  tmpl : Nat
  /-- the template's placeholders, in the op's field order, with their arguments -/
  args : List (Txt × Arg)
  /-- index of the op that failed -/
  op : Nat
  /-- the parameter a per-parameter failure is about -/
  param : Option Nat
  deriving DecidableEq, Repr, Inhabited

inductive Outcome where
  /-- values and sources, one per parameter, in declaration order -/
  | ok (vals : List Val) (srcs : List Source)
  | err (e : Err)
  | unsupported
  deriving DecidableEq, Repr, Inhabited

/-- What a test observes of an outcome: values and the error's class, template, arguments and exit code (not the
failing op, the sources or the parameter). Two outcomes a generated test cannot tell apart observe equal. -/
inductive Observed where
  | ok (vals : List Val)
  | err (cls : ErrClass) (tmpl : Nat) (args : List (Txt × Arg)) (exit : Nat)
  | unsupported
  deriving DecidableEq, Repr, Inhabited

def Outcome.observe : Outcome → Observed
  | .ok vals _ => .ok vals
  | .err e => .err e.cls e.tmpl e.args e.exit
  | .unsupported => .unsupported

/-- An invocation: argv tokens, environment, default map (keyed by parameter index), default overrides. -/
structure Input where
  argv : List Txt := []
  env : List (Txt × Txt) := []
  config : List (Nat × Val) := []
  defaults : List (Nat × Val) := []
  /-- v1.9 E1: the default map as nested key paths, one entry per leaf (every key a text; no empty mapping).
  Only stated for a spec with a `configLookup` op; empty otherwise. -/
  cfgTree : List (List Txt × Val) := []
  deriving DecidableEq, Repr, Inhabited

/-! Small list helpers with plain structural definitions (the kernel unfolds them directly). -/

def nth? {α : Type} : List α → Nat → Option α
  | [], _ => none
  | x :: _, 0 => some x
  | _ :: xs, n + 1 => nth? xs n

def lookup? {α β : Type} [DecidableEq α] (k : α) : List (α × β) → Option β
  | [] => none
  | (a, b) :: rest => if a = k then some b else lookup? k rest

def setAt {α : Type} : List α → Nat → α → List α
  | [], _, _ => []
  | _ :: xs, 0, y => y :: xs
  | x :: xs, n + 1, y => x :: setAt xs n y

def memB {α : Type} [DecidableEq α] (a : α) : List α → Bool
  | [] => false
  | x :: xs => if x = a then true else memB a xs

/-- Python truthiness of a scalar. -/
def Scalar.truthy : Scalar → Bool
  | .none => false
  | .bool b => b
  | .int i => i != 0
  | .str s => !s.isEmpty
  | .kv _ _ => true

/-- Python `str()` of a scalar, where it is exact (LN-D8); `none` for a pair (never rendered by the 11 tasks). -/
def Scalar.str? : Scalar → Option Txt
  | .none => some t!"None"
  | .bool true => some t!"True"
  | .bool false => some t!"False"
  | .int i => some (Txt.ofInt i)
  | .str s => some s
  | .kv _ _ => Option.none

end RF
