/-
Cross-parameter checks, after every parameter is processed (ir.md "Interpreter semantics" 5):
`conflict` (pairs of explicit members; one-sided when not symmetric) and `require_together` (some but not all
members explicit). All violations are collected; the reported one is the least by the declaration indices of the
parameters it names, then by op position.
-/
import RepoForgeIR.Ops.Process

namespace RF

/-- A violation: its sort key (two declaration indices, op index) and the failure. -/
structure Violation where
  k1 : Nat
  k2 : Nat
  op : Nat
  onErr : Nat
  offered : Offered
  deriving Repr, Inhabited

def Violation.lt (a b : Violation) : Bool :=
  a.k1 < b.k1 || (a.k1 = b.k1 && (a.k2 < b.k2 || (a.k2 = b.k2 && a.op < b.op)))

def minViolation : List Violation → Option Violation
  | [] => none
  | v :: vs => match minViolation vs with
    | none => some v
    | some w => if w.lt v then some w else some v

/-- Ordered pairs (a, b) with a before b in the list. -/
def pairsOf : List Nat → List (Nat × Nat)
  | [] => []
  | a :: rest => rest.map (fun b => (a, b)) ++ pairsOf rest

def requireTogether (srcOf : Nat → Source) (j : Nat) (ps : List Nat) (explicit : List Source) (onErr : Nat) :
    List Violation :=
  let names := sortNat ps
  let given := names.filter (fun n => memB (srcOf n) explicit)
  let missing := names.filter (fun n => !memB n given)
  match names, given, missing with
  | n0 :: _, g0 :: _, m0 :: _ =>
    [{ k1 := min g0 m0, k2 := max g0 m0, op := j, onErr,
       offered := [(.firstOpts, .opts n0), (.givenOpts, .opts g0), (.missingOpts, .opts m0)] }]
  | _, _, _ => []

def conflict (srcOf : Nat → Source) (posOf : Nat → Nat) (j : Nat) (ps : List Nat) (symmetric : Bool)
    (explicit : List Source) (onErr : Nat) : List Violation :=
  let names := sortNat ps
  let expl := names.filter (fun n => memB (srcOf n) explicit)
  let pairs := pairsOf expl
  let pairs := if symmetric then pairs else
    match ps with
    | a0 :: b0 :: _ =>
      pairs.filter (fun (x, y) => ((x = a0 && y = b0) || (x = b0 && y = a0)) && posOf b0 < posOf a0)
    | _ => []
  pairs.map fun (a, b) =>
    { k1 := a, k2 := b, op := j, onErr, offered := [(.firstOpts, .opts a), (.secondOpts, .opts b)] }

def violations (srcOf : Nat → Source) (posOf : Nat → Nat) : List Node → Nat → List Violation
  | [], _ => []
  | n :: ns, j =>
    let here := match n.op with
      | .requireTogether ps ex onErr => requireTogether srcOf j ps ex onErr
      | .conflict ps sym ex onErr => conflict srcOf posOf j ps sym ex onErr
      | _ => []
    here ++ violations srcOf posOf ns (j + 1)

def checks (s : Spec) (srcOf : Nat → Source) (posOf : Nat → Nat) : M Unit :=
  match minViolation (violations srcOf posOf s.ops 0) with
  | none => pure ()
  | some v => failWith s v.op v.onErr none v.offered

end RF
