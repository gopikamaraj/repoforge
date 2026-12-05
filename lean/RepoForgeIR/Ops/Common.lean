/-
Shared machinery of the operations: the evaluation monad, the topological order, and `format_error`.
-/
import RepoForgeIR.Spec

namespace RF

/-- Evaluation either continues or ends with an outcome (an error, or `unsupported`). -/
abbrev M := Except Outcome

/-! ### Topological order (ir.md "Processing order"; ties by position, LN-D5) -/

/-- The first op (by position) not yet ordered whose data edges are all ordered. -/
def pickNext (out : List Nat) : List Node → Nat → Option Nat
  | [], _ => none
  | n :: ns, i =>
    if !memB i out && n.after.all (fun a => memB a out) then some i else pickNext out ns (i + 1)

def topoAux (ops : List Node) : Nat → List Nat → List Nat
  | 0, out => out
  | f + 1, out =>
    match pickNext out ops 0 with
    | some i => topoAux ops f (out ++ [i])
    | none => out

/-- Op indices in topological order; each round orders one op, so `ops.length` rounds suffice. -/
def topoOrder (s : Spec) : List Nat := topoAux s.ops s.ops.length []

/-! ### `format_error` -/

/-- What a failing op offers to its error template: field-library values, structured. -/
abbrev Offered := List (Field × Arg)

/-- Fail at op `opIdx` (about `param`), worded by the `format_error` op `onErr`. A placeholder whose field the
failing op does not offer is outside the model (Python raises `KeyError`). -/
def failWith {α : Type} (s : Spec) (opIdx onErr : Nat) (param : Option Nat) (offered : Offered) : M α :=
  match nth? s.ops onErr with
  | some { op := .formatError cls exit fields, .. } =>
    match fields.mapM (fun (a, f) => (lookup? f offered).map (fun x => (a, x))) with
    | some args => throw (.err { cls, exit, tmpl := onErr, args, op := opIdx, param })
    | none => throw .unsupported
  | _ => throw .unsupported

/-- Insertion sort of indices (declaration order). -/
def insertNat (x : Nat) : List Nat → List Nat
  | [] => [x]
  | y :: ys => if x ≤ y then x :: y :: ys else y :: insertNat x ys

def sortNat : List Nat → List Nat
  | [] => []
  | x :: xs => insertNat x (sortNat xs)

def last? {α : Type} : List α → Option α
  | [] => none
  | [x] => some x
  | _ :: xs => last? xs

end RF
