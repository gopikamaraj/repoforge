/-
v1.9 E1 `config_lookup` (docs/v19/DESIGN.md §3): before its own default-map entry, a parameter's configuration
value is looked up at each of its key paths in order. A path is present when every prefix is a mapping holding the
next key; a text on the way makes it absent (never an error). A present path whose value is a mapping or a list is
outside the invocation model (`unsupported`), and so is a mapping as the parameter's own entry.

The default map is given as its leaves (`Input.cfgTree`): a path is a mapping exactly when some leaf extends it.
Without a `configLookup` op the semantics are the pre-v1.9 ones (`rawConfig`), unchanged.
-/
import RepoForgeIR.Ops.ReadSource

namespace RF

/-- The key paths of parameter `i`'s `configLookup` op (empty when it has none). -/
def configPathsOf (i : Nat) : List Node → List (List Txt)
  | [] => []
  | { op := .configLookup q paths _, .. } :: rest => if q = i then paths else configPathsOf i rest
  | _ :: rest => configPathsOf i rest

/-- Parameter `i`'s `configLookup` op reads the own entry first (a wrong solution's reading). -/
def ownFirstOf (i : Nat) : List Node → Bool
  | [] => false
  | { op := .configLookup q _ b, .. } :: rest => if q = i then b else ownFirstOf i rest
  | _ :: rest => ownFirstOf i rest

/-- `a` is a strict prefix of `b`. -/
def strictPrefix : List Txt → List Txt → Bool
  | [], [] => false
  | [], _ :: _ => true
  | _ :: _, [] => false
  | a :: as, b :: bs => if a = b then strictPrefix as bs else false

/-- Some leaf of the tree lies strictly below `path` (the path names a mapping). -/
def below (path : List Txt) : List (List Txt × Val) → Bool
  | [] => false
  | (k, _) :: rest => if strictPrefix path k then true else below path rest

inductive TreeHit where
  | absent
  | leaf (v : Val)
  | mapping
  deriving DecidableEq, Repr, Inhabited

/-- What the default map holds at a key path. -/
def treeAt (path : List Txt) (tree : List (List Txt × Val)) : TreeHit :=
  match lookup? path tree with
  | some v => .leaf v
  | none => if below path tree then .mapping else .absent

/-- The first present key path's value; then the parameter's own entry. -/
def configFrom (p : Param) (i : Nat) (inp : Input) : List (List Txt) → M (Option Val)
  | [] =>
    match treeAt [p.name] inp.cfgTree with
    | .mapping => throw .unsupported
    | _ => rawConfig p i inp.config
  | path :: rest =>
    match treeAt path inp.cfgTree with
    | .leaf (.one x) => pure (some (.one x))
    | .leaf (.many _) => throw .unsupported
    | .mapping => throw .unsupported
    | .absent => configFrom p i inp rest

/-- The spec has a `configLookup` op (on any parameter). -/
def hasConfigLookup : List Node → Bool
  | [] => false
  | { op := .configLookup _ _ _, .. } :: _ => true
  | _ :: rest => hasConfigLookup rest

/-- read_source(config) for parameter `i`, with its `configLookup` key paths first (v1.9 E1). In a spec with such an
op, a mapping as any parameter's own entry is outside the invocation model (as in the Python interpreter). -/
def rawConfigOf (s : Spec) (i : Nat) (p : Param) (inp : Input) : M (Option Val) :=
  if hasConfigLookup s.ops then
    if ownFirstOf i s.ops && treeAt [p.name] inp.cfgTree != .absent then configFrom p i inp []
    else configFrom p i inp (configPathsOf i s.ops)
  else rawConfig p i inp.config

end RF
