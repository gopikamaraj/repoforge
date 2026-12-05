/-
`read_source` (cli, env, config, default) and the command-line tokens it reads, plus `activate`
(what one flag occurrence or a flag's envvar stands for).

ir.md "Interpreter semantics" 1-2; catalogue-changes.md rows 1, 5, 8.
-/
import RepoForgeIR.Ops.Common

namespace RF

/-- One command-line occurrence of a parameter. -/
inductive Occ where
  /-- a flag: primary or secondary option string -/
  | flag (primary : Bool)
  /-- a count option -/
  | cnt
  /-- an option or argument value -/
  | val (t : Txt)
  /-- an optional-value option given without its value (it stands for flag_value) -/
  | needsValue
  deriving DecidableEq, Repr, Inhabited

structure TokSt where
  /-- per parameter, in declaration order: its occurrences in argv order -/
  occ : List (List Occ)
  /-- parameters in order of first appearance -/
  order : List Nat
  /-- positional parameters not yet filled -/
  pos : List Nat
  deriving Repr, Inhabited

def TokSt.add (st : TokSt) (i : Nat) (o : Occ) : TokSt :=
  { st with occ := setAt st.occ i ((nth? st.occ i).getD [] ++ [o]),
            order := if memB i st.order then st.order else st.order ++ [i] }

/-- An option-looking token: starts with `-` and is not `-` itself. -/
def isOptTok (t : Txt) : Bool := Txt.startsWith t t!"-" && !(decide (t = t!"-"))

/-- The parameter an option string names, and whether it is a primary string (LN-D9: first match; option strings
are unique in a valid spec). -/
def findOpt (name : Txt) : List Param → Nat → Option (Nat × Bool)
  | [], _ => none
  | p :: ps, i =>
    if memB name p.decls then some (i, true)
    else if memB name p.secondary then some (i, false)
    else findOpt name ps (i + 1)

def positionals : List Param → Nat → List Nat
  | [], _ => []
  | p :: ps, i => if p.kind = .argument then i :: positionals ps (i + 1) else positionals ps (i + 1)

/-- Tokens to occurrences. Fuel: one round per token (a value-taking option consumes two). -/
def tokGo (ps : List Param) : Nat → List Txt → TokSt → M TokSt
  | 0, _, st => pure st
  | _, [], st => pure st
  | f + 1, tok :: rest, st =>
    if isOptTok tok then
      let (name, found, inline) :=
        if Txt.startsWith tok t!"--" then Txt.partition t!"=" tok else (tok, false, ([] : Txt))
      match findOpt name ps 0 with
      | none => throw .unsupported  -- an unknown option (LN-D10: `--help` is outside the model)
      | some (i, primary) =>
        match nth? ps i with
        | none => throw .unsupported
        | some p =>
          if p.kind = .flag || p.count then
            if !inline.isEmpty then throw .unsupported
            else tokGo ps f rest (st.add i (if p.kind = .flag then .flag primary else .cnt))
          else if found then tokGo ps f rest (st.add i (.val inline))
          else if p.flagValue.isSome && (match rest with | [] => true | n :: _ => isOptTok n) then
            tokGo ps f rest (st.add i .needsValue)
          else
            match rest with
            | [] => throw .unsupported  -- an option without its value
            | v :: rest' => tokGo ps f rest' (st.add i (.val v))
    else
      match st.pos with
      | [] => throw .unsupported  -- an unexpected positional token
      | i :: more =>
        match nth? ps i with
        | some p =>
          if p.variadic then
            if more.isEmpty then tokGo ps f rest (st.add i (.val tok))  -- a variadic argument keeps every token
            else throw .unsupported  -- a variadic argument before another argument
          else tokGo ps f rest { st.add i (.val tok) with pos := more }
        | none => throw .unsupported

def tokenize (s : Spec) (argv : List Txt) : M TokSt :=
  tokGo s.params (argv.length + 1) argv
    { occ := s.params.map (fun _ => []), order := [], pos := positionals s.params 0 }

/-! ### Flags -/

def isBoolFlag (p : Param) : Bool :=
  p.kind = .flag && (match p.flagValue with
    | none => true
    | some (.bool _) => true
    | some _ => false)

/-- The `activate` op of parameter `i`, if any: its env rule. -/
def activateEnv? (i : Nat) : List Node → Option (Option EnvRule)
  | [] => none
  | { op := .activate q env, .. } :: rest => if q = i then some env else activateEnv? i rest
  | _ :: rest => activateEnv? i rest

/-- How a flag reads its envvar: the activate op's rule, else the pin's (`bool`, LN-D3). -/
def envRule (s : Spec) (i : Nat) : EnvRule :=
  match activateEnv? i s.ops with
  | some (some r) => r
  | _ => .bool

/-- What one flag occurrence stands for (the pin: unset_flag_value "true"). -/
def activation (p : Param) (primary : Bool) : Scalar :=
  if !primary then .bool false
  else if !p.secondary.isEmpty then .bool true
  else match p.flagValue with
    | some v => v
    | none => .bool true

def trueWords : List Txt := [t!"1", t!"true", t!"t", t!"yes", t!"y", t!"on"]
def falseWords : List Txt := [t!"0", t!"false", t!"f", t!"no", t!"n", t!"off"]

/-- A boolean word, case-insensitive and stripped. -/
def toBool? (t : Txt) : Option Bool :=
  let w := Txt.lower (Txt.strip t)
  if memB w trueWords then some true else if memB w falseWords then some false else none

/-! ### The four sources: `some v` when the source has data -/

def rawCli (p : Param) (occ : List Occ) : M (Option Val) :=
  if p.variadic then
    -- the pin's rule (variadic_env "when-empty"): with an envvar, no tokens means no data from the command line
    if !occ.isEmpty then pure (some (.many (occ.map fun o => match o with | .val t => .str t | _ => .none)))
    else if p.envvar.isSome then pure none
    else pure (some (.many []))
  else if occ.isEmpty then pure none
  else if p.count then pure (some (.one (.int occ.length)))
  else
    let vals : List Scalar := occ.map fun o => match o with
      | .flag pr => activation p pr
      | .cnt => .bool true
      | .val t => .str t
      | .needsValue => p.flagValue.getD .none
    if p.multiple then pure (some (.many vals))
    else match last? vals with
      | some v => pure (some (.one v))
      | none => pure none

/-- Does a `list_with_separator` parse of parameter `i` split this source's text? -/
def listParseOn (i : Nat) (src : Source) : List Node → Bool
  | [] => false
  | { op := .parse q (.listSep _ _ _ srcs) _, .. } :: rest => (q = i && memB src srcs) || listParseOn i src rest
  | _ :: rest => listParseOn i src rest

/-- A flag's envvar read as a boolean word. -/
def flagEnvBool (p : Param) (text : Txt) : M (Option Val) :=
  let b := toBool? text
  if !isBoolFlag p then
    match p.flagValue with
    | some fv =>
      if fv = .str text then pure (some (.one fv))
      else match b with
        | none => pure none
        | some true => pure (some (.one fv))
        | some false => pure (some (.one (.bool false)))
    | none => pure none
  else match b with
    | none => throw .unsupported
    | some b => pure (some (.one (.bool b)))

def rawEnv (s : Spec) (i : Nat) (p : Param) (env : List (Txt × Txt)) : M (Option Val) :=
  match p.envvar with
  | none => pure none
  | some name =>
    match lookup? name env with
    | none => pure none
    | some text =>
      if text.isEmpty then pure none  -- an empty value counts as absent
      else if p.kind = .flag then
        match envRule s i, p.flagValue with
        | .flagValueIfSet, some fv => if fv.truthy then pure (some (.one fv)) else flagEnvBool p text
        | .flagValueIfSet, none =>
          if p.secondary.isEmpty then pure (some (.one (.bool true))) else flagEnvBool p text
        | .bool, _ => flagEnvBool p text
      else if p.variadic then pure (some (.many ((Txt.splitWs text).map .str)))
      else if p.count then
        match Txt.parseInt text with
        | some n => pure (some (.one (.int n)))
        | none => throw .unsupported
      else if p.multiple && !listParseOn i .env s.ops then
        pure (some (.many ((Txt.splitWs text).map .str)))
      else pure (some (.one (.str text)))

def rawConfig (p : Param) (i : Nat) (cfg : List (Nat × Val)) : M (Option Val) :=
  match lookup? i cfg with
  | none => pure none
  | some (.many xs) => if p.multiple || p.variadic then pure (some (.many xs)) else throw .unsupported
  | some (.one x) => if p.multiple || p.variadic then throw .unsupported else pure (some (.one x))

/-- read_source(default).none_is_unset for parameter `i`; the pin's baseline is false (LN-D3). -/
def noneIsUnset (i : Nat) : List Node → Bool
  | [] => false
  | { op := .readSource q .dflt (some b), .. } :: rest => if q = i then b else noneIsUnset i rest
  | _ :: rest => noneIsUnset i rest

/-- The kind's own value when no default is declared (three-state default model). -/
def ownDefault (p : Param) : Val :=
  if p.multiple || p.variadic then .many []
  else if p.kind = .flag then (if isBoolFlag p then .one (.bool false) else .one .none)
  else if p.count then .one (.int 0)
  else .one .none

/-- default=True on a non-boolean flag means "active by default" (the pin's sentinel rule). -/
def sentinel (p : Param) (d : Val) : Val :=
  match p.kind, d, p.flagValue with
  | .flag, .one (.bool true), some fv => if isBoolFlag p then d else .one fv
  | _, _, _ => d

def rawDefault (s : Spec) (i : Nat) (p : Param) (defaults : List (Nat × Val)) : M Val :=
  let d : Option Val := match lookup? i defaults with
    | some v => some v
    | none => p.default
  match d with
  | none => pure (ownDefault p)
  | some d =>
    if d = .one .none && noneIsUnset i s.ops then pure (ownDefault p)
    else match sentinel p d with
      | .one .none =>
        if p.multiple then pure (.many [])
        else if p.count then throw .unsupported
        else pure (.one .none)
      | .many xs => if p.multiple || p.variadic then pure (.many xs) else throw .unsupported
      | .one x => if p.multiple || p.variadic then throw .unsupported else pure (.one x)

end RF
