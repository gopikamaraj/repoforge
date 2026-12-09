/-
The evaluator: `eval : Spec → Input → Outcome`, total by construction (structural recursion, or fuel equal to a
list's length where a step consumes one element; LN-D4).

Written from docs/research/phase0/ir.md ("Interpreter semantics") and docs/research/phase1/catalogue-changes.md.
Where those documents leave a detail open, the Python interpreter was read to decide it; each such place is marked
`-- LN-Dn` and listed in docs/research/lean/DECISIONS.md.
-/


import RepoForgeIR.Ops.Checks

namespace RF

/-- Process every parameter in processing order; collect (param, value, source). -/
def processAll (s : Spec) (inp : Input) (occs : List (List Occ)) (topo : List Nat) :
    List Nat → M (List (Nat × Val × Source))
  | [] => pure []
  | i :: rest => do
    match nth? s.params i with
    | none => throw .unsupported
    | some p =>
      let (src, raw0) ← resolve s i p ((nth? occs i).getD []) inp
      let raw ← defaultExtend s i p src raw0 inp  -- v1.9 E3: unchanged without a `defaultRule` op
      let v ← process s i p src raw topo
      let tl ← processAll s inp occs topo rest
      pure ((i, v, src) :: tl)

/-- Positions in a list (the processing order). -/
def posIn : List Nat → Nat → Nat
  | [], _ => 0
  | x :: xs, i => if x = i then 0 else posIn xs i + 1

/-- A required argument (not variadic, no default) missing from the command line: the library's own usage error,
outside the invocation model (the Python interpreter raises `Unsupported`). -/
def missingArgument (ps : List Param) (occs : List (List Occ)) : Bool :=
  (List.zip ps occs).any fun (p, o) => p.kind = .argument && o.isEmpty && p.default.isNone && !p.variadic

def evalM (s : Spec) (inp : Input) : M Outcome := do
  let st ← tokenize s inp.argv
  if missingArgument s.params st.occ then throw .unsupported
  let n := s.params.length
  let processed := st.order ++ (List.range n).filter (fun i => !memB i st.order)
  let topo := topoOrder s
  let res ← processAll s inp st.occ topo processed
  let srcOf : Nat → Source := fun i => match lookup? i res with
    | some (_, src) => src
    | none => .dflt
  checks s srcOf (posIn processed)
  let vals := (List.range n).map fun i => match lookup? i res with
    | some (v, _) => v
    | none => .one .none
  let srcs := (List.range n).map srcOf
  pure (.ok vals srcs)

/-- The outcome of an invocation. -/
def eval (s : Spec) (inp : Input) : Outcome :=
  match evalM s inp with
  | .ok o => o
  | .error o => o

end RF
