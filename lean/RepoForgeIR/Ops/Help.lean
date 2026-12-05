/-
`help_fragment` (catalogue-changes.md row 11), modelled at the level of the structured help record only: the
`(left, right)` pair of one parameter's help line, not the formatted help page (line wrapping and columns stay with
the library's formatter).
-/
import RepoForgeIR.Ops.ReadSource

namespace RF

/-- The context settings a help record reads. -/
structure HelpCtx where
  showDefault : Option Bool := none
  defaultMap : List (Nat × Val) := []
  deriving DecidableEq, Repr, Inhabited

def appliesTo (i : Nat) (ps : List Nat) : Bool := ps.isEmpty || memB i ps

/-- The help ops that apply to parameter `i`, in op order. -/
def fragsOf (i : Nat) : List Node → List Op
  | [] => []
  | n :: ns =>
    let here := match n.op with
      | .helpNames ps _ | .helpText ps _ | .helpExtra ps _ _ _ => if appliesTo i ps then [n.op] else []
      | _ => []
    here ++ fragsOf i ns

def namesOrder? : List Op → Option Bool
  | [] => none
  | .helpNames _ po :: _ => some po
  | _ :: rest => namesOrder? rest

def textFrag? : List Op → Option Bool
  | [] => none
  | .helpText _ dd :: _ => some dd
  | _ :: rest => textFrag? rest

/-- An option string's prefix: `""`, one character, or a doubled one (`--`). -/
def prefixOf : Txt → Txt
  | [] => []
  | [c] => if Txt.isAlnum c then [] else [c]
  | c :: d :: _ => if Txt.isAlnum c then [] else if c = d then [c, d] else [c]

/-- Stable sort by prefix length (insertion keeps equal keys in order). -/
def sortByPrefix : List Txt → List Txt
  | [] => []
  | x :: xs => insertByPrefix' x (sortByPrefix xs)
where
  insertByPrefix' (o : Txt) : List Txt → List Txt
    | [] => [o]
    | y :: ys => if (prefixOf y).length < (prefixOf o).length then y :: insertByPrefix' o ys else o :: y :: ys

def metavarTable (ty : Txt) : Txt :=
  if ty = t!"str" then t!"TEXT" else if ty = t!"int" then t!"INTEGER" else if ty = t!"float" then t!"FLOAT"
  else if ty = t!"bool" then t!"BOOLEAN" else if ty = t!"Path" then t!"PATH" else Txt.upper ty

def metavar (p : Param) : Txt :=
  match lookup? t!"metavar" p.attrs with
  | some (.str m) => m
  | _ =>
    if p.kind = .argument then Txt.upper p.name
    else if p.ty = t!"Choice" then t!"[" ++ Txt.join t!"|" p.choices ++ t!"]"
    else metavarTable p.ty

def joinGroup (p : Param) (prefixOrder : Bool) (group : List Txt) : Txt × Bool :=
  let ordered := if prefixOrder then sortByPrefix group else group
  let text := Txt.join t!", " ordered
  let slash := group.any (fun o => prefixOf o = t!"/")
  let text := if p.kind = .flag || p.count then text else text ++ t!" " ++ metavar p
  (text, slash)

def left (p : Param) (frags : List Op) : Txt :=
  if p.kind = .argument then metavar p
  else
    let po := (namesOrder? frags).getD true
    let groups := [p.decls, p.secondary].filter (fun g => !g.isEmpty)
    let parts := groups.map (joinGroup p po)
    let anySlash := parts.any (·.2)
    Txt.join (if anySlash then t!"; " else t!" / ") (parts.map (·.1))

/-- The declared help text (single-line texts: `inspect.cleandoc` strips the leading whitespace, LN-D13). -/
def helpText (p : Param) (frags : List Op) : Txt :=
  match lookup? t!"help" p.attrs with
  | some (.str t) =>
    match textFrag? frags with
    | some false => t
    | _ => Txt.dropSpace t
  | _ => []

/-- An attribute as `help_fragment` reads it: declared attributes, then new-API arguments, then the envvar. -/
def attrOf (p : Param) (name : Txt) : Scalar :=
  match lookup? name p.attrs with
  | some v => v
  | none => match lookup? name p.apiArgs with
    | some v => v
    | none => if name = t!"envvar" then (match p.envvar with | some e => .str e | none => .none) else .none

def Tmpl.fill (t : Tmpl) (v : Txt) : Txt := if t.hasValue then t.pre ++ v ++ t.post else t.pre

/-- How a help default shows a value (the pin's rendering table; LN-D3). -/
def defaultText (p : Param) (v : Val) : Option Txt :=
  match v with
  | .many xs => (xs.mapM Scalar.str?).map (Txt.join t!", ")
  | .one x =>
    if isBoolFlag p && !p.secondary.isEmpty then
      let opt := if x.truthy then p.decls.head? else p.secondary.head?
      opt.map (fun o => o.drop (prefixOf o).length)
    else if isBoolFlag p && p.secondary.isEmpty && !x.truthy then some []
    else match x with
      | .str [] => some t!"\"\""
      | _ => x.str?

/-- show_default: an option's string setting is shown as given; otherwise the option's setting, then the
context's (the pin's settings order), the first that is set. -/
def showDefault (p : Param) (ctx : HelpCtx) : Bool × Option Txt :=
  match lookup? t!"show_default" p.attrs with
  | some (.str s) => (true, some s)
  | some (.bool b) => (b, none)
  | _ => (ctx.showDefault.getD false, none)

def defaultValue (p : Param) (i : Nat) (fromMap : Bool) (ctx : HelpCtx) : Val :=
  match (if fromMap then lookup? i ctx.defaultMap else none) with
  | some v => v
  | none => match p.default with
    | some v => v
    | none => ownDefault p

def extraItem (p : Param) (i : Nat) (ctx : HelpCtx) (key : HelpKey) (tm : Tmpl) : Option (Option Txt) :=
  match key with
  | .envvar =>
    if (attrOf p t!"show_envvar").truthy then some (p.envvar.map tm.fill) else some none
  | .attr name =>
    match attrOf p name with
    | .none | .bool false => some none
    | v => v.str?.map (fun t => some (tm.fill t))
  | .dflt fromMap =>
    match showDefault p ctx with
    | (_, some s) => some (some (tm.fill (t!"(" ++ s ++ t!")")))
    | (false, none) => some none
    | (true, none) =>
      match defaultValue p i fromMap ctx with
      | .one .none => some none
      | v => (defaultText p v).map (fun t => if t.isEmpty then none else some (tm.fill t))

def whenHolds (p : Param) (ws : List (Txt × Bool)) : Bool := ws.all fun (a, tr) => (attrOf p a).truthy == tr

/-- The bracketed items, in fragment order; `none` when an item is outside the model. -/
def extras (p : Param) (i : Nat) (ctx : HelpCtx) : List Op → Option (List Txt)
  | [] => some []
  | .helpExtra _ key tm ws :: rest =>
    if whenHolds p ws then
      match extraItem p i ctx key tm, extras p i ctx rest with
      | some (some t), some ts => some (t :: ts)
      | some none, some ts => some ts
      | _, _ => none
    else extras p i ctx rest
  | _ :: rest => extras p i ctx rest

def hasRecord (frags : List Op) : Bool := !frags.isEmpty

/-- The help record `(left, right)` of parameter `i`; `none` when no fragment names it. `some none` stands for an
item outside the model (never produced for the tasks' cases). -/
def helpRecord (s : Spec) (ctx : HelpCtx) (i : Nat) : Option (Option (Txt × Txt)) :=
  match nth? s.params i with
  | none => none
  | some p =>
    let frags := fragsOf i s.ops
    if !hasRecord frags then some none
    else
      let text := helpText p frags
      match extras p i ctx frags with
      | none => none
      | some [] => some (some (left p frags, text))
      | some items =>
        let joined := Txt.join t!"; " items
        some (some (left p frags, if text.isEmpty then t!"[" ++ joined ++ t!"]" else text ++ t!"  [" ++ joined ++ t!"]"))

end RF
