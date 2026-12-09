/-
A Lean representation of an IR graph (`repoforge-ir/1`): the fixture's parameters and the operation DAG.

Parameters and ops are referred to by their position (declaration index, op index). The ops kept here are the
catalogue operations the accepted tasks use (docs/research/phase0/ir.md, "The catalogue";
docs/research/phase1/catalogue-changes.md rows 1, 8, 10, 11). Every spec describes the pin era (8.5.1), so the
era rules a spec does not state take the pin's baseline (LN-D3).
-/
import RepoForgeIR.Domain

namespace RF

inductive PKind where
  | option | flag | argument
  deriving DecidableEq, Repr, Inhabited

structure Param where
  name : Txt
  decls : List Txt := []
  secondary : List Txt := []
  kind : PKind := .option
  /-- the type's name as the IR writes it: `str`, `int`, `bool`, `Choice`, or a new type's name -/
  ty : Txt := t!"str"
  choices : List Txt := []
  envvar : Option Txt := none
  /-- `none`: no default declared (UNSET) -/
  default : Option Val := none
  /-- `none`: no flag_value declared (UNSET) -/
  flagValue : Option Scalar := none
  multiple : Bool := false
  count : Bool := false
  /-- a variadic argument (`nargs: -1`): every remaining positional token -/
  variadic : Bool := false
  /-- existing keyword arguments (help, show_default, show_envvar, metavar) -/
  attrs : List (Txt × Scalar) := []
  /-- new-API keyword arguments -/
  apiArgs : List (Txt × Scalar) := []
  deriving DecidableEq, Repr, Inhabited

/-- A key pattern `[first][rest]*`, each class a list of inclusive code-point ranges (the two regex shapes the
key_value grammar and its mutant use; LN-D6). -/
structure KeyPat where
  first : List (Nat × Nat)
  rest : List (Nat × Nat)
  deriving DecidableEq, Repr, Inhabited

inductive Pred where
  | oneOf (vals : List Txt) (caseSensitive : Bool)
  /-- a full match of a pattern of the shape `[first][rest]*` (LN-D16) -/
  | regex (pat : KeyPat)
  /-- a numeric range with non-negative bounds -/
  | range (min max : Option Nat) (minIncl maxIncl : Bool)
  | length (min max : Option Nat) (minIncl maxIncl : Bool) (items : Bool) (skipWhenDefault : Bool)
  | required
  /-- v1.9 E6: the text ends with one of the suffixes (`anywhere`, `dotlessOk`: wrong-solution readings) -/
  | suffix (vals : List Txt) (caseSensitive anywhere dotlessOk : Bool)
  deriving DecidableEq, Repr, Inhabited

inductive Grammar where
  | listSep (sep : Txt) (stripItems dropEmpty : Bool) (sources : List Source)
  | keyValue (sep : Txt) (pat : KeyPat) (strip : Bool)
  /-- v1.9 E5 `value_map`: names to numbers; `missFirst`: a miss is the first number (a wrong solution's reading) -/
  | valueMap (entries : List (Txt × Int)) (caseSensitive : Bool) (missFirst : Bool)
  deriving DecidableEq, Repr, Inhabited

/-- Field-library keys (`models.FIELD_LIBRARY`) the tasks' templates use. -/
inductive Field where
  | paramOpts | firstOpts | secondOpts | givenOpts | missingOpts
  | rawRepr | rawStr | valueStr | count | limit | bound | choices | choicesRepr | envvar
  deriving DecidableEq, Repr, Inhabited

/-- A value transform (catalogue `transform`): lower, strip, clamp. -/
inductive TFn where
  | lower | strip
  | clamp (min max : Option Int)
  deriving DecidableEq, Repr, Inhabited

inductive EnvRule where
  | bool | flagValueIfSet
  deriving DecidableEq, Repr, Inhabited

/-- One attribute test of a declaration check. -/
inductive DeclTest where
  | isBool (attr : Txt) (b : Bool)
  | isNone (attr : Txt)
  | isStr (attr : Txt) (s : Txt)
  | isInt (attr : Txt) (i : Int)
  deriving DecidableEq, Repr, Inhabited

inductive DeclClass where
  | typeError | valueError
  deriving DecidableEq, Repr, Inhabited

/-- A help-item template with at most one `{value}`: `pre ++ value ++ post`, or `pre` alone. -/
structure Tmpl where
  pre : Txt
  post : Txt := []
  hasValue : Bool := true
  deriving DecidableEq, Repr, Inhabited

inductive HelpKey where
  | envvar
  | attr (name : Txt)
  | dflt (fromDefaultMap : Bool)
  deriving DecidableEq, Repr, Inhabited

inductive Op where
  | readSource (p : Nat) (s : Source) (noneIsUnset : Option Bool)
  | precedence (p : Nat) (order : List Source)
  | parse (p : Nat) (g : Grammar) (onErr : Nat)
  | validate (p : Nat) (pr : Pred) (onErr : Nat)
  | requireTogether (ps : List Nat) (explicit : List Source) (onErr : Nat)
  | conflict (ps : List Nat) (symmetric : Bool) (explicit : List Source) (onErr : Nat)
  | accumulate (p : Nat) (maxCount : Option Nat) (inclusive : Bool) (countSources : List Source) (onErr : Nat)
  | formatError (cls : ErrClass) (exit : Nat) (fields : List (Txt × Field))
  | recordState (p : Nat)
  | transform (p : Nat) (fn : TFn)
  | activate (p : Nat) (env : Option EnvRule)
  | declareCheck (tests : List DeclTest) (defaults : List (Txt × Scalar)) (cls : DeclClass)
  /-- help slot `names`; `prefixOrder` false: declaration order -/
  | helpNames (ps : List Nat) (prefixOrder : Bool)
  | helpText (ps : List Nat) (dedent : Bool)
  /-- help slot `extra`; `when`: attribute tests (attr, truthy) -/
  | helpExtra (ps : List Nat) (key : HelpKey) (tmpl : Tmpl) (when : List (Txt × Bool))
  /-- v1.9 E1 `config_lookup`: key paths of the default map read, in order, before the parameter's own entry
  (`ownFirst`: after it, a wrong solution's reading) -/
  | configLookup (p : Nat) (paths : List (List Txt)) (ownFirst : Bool)
  /-- v1.9 E3 `default_rule` extend: the declared default is the starting value of given values (`first`: the
  default's items first; `fromDefault`: extend a value from the default too, a wrong solution's reading) -/
  | defaultRule (p : Nat) (first fromDefault : Bool)
  deriving DecidableEq, Repr, Inhabited

structure Node where
  op : Op
  /-- data edges: indices of the ops this op consumes -/
  after : List Nat := []
  deriving DecidableEq, Repr, Inhabited

structure Spec where
  params : List Param
  ops : List Node
  deriving DecidableEq, Repr, Inhabited

/-- The parameter an op is about, if it is a per-parameter op. -/
def Op.param? : Op → Option Nat
  | .readSource p _ _ | .precedence p _ | .parse p _ _ | .validate p _ _ | .accumulate p _ _ _ _
  | .recordState p | .activate p _ | .transform p _ | .configLookup p _ _
  | .defaultRule p _ _ => some p
  | _ => none

end RF
