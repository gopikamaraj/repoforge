/-
World engine (research/world), Stage 6(b): policy invariants proved once for all specs and inputs (∀), on the
definitions the certificates evaluate.

I1. Every error an operation raises is worded by a `format_error` node: the node its error edge points to is a
    `formatError`, and the error carries that node's class, exit code and template id. There is no other way to fail
    with an error outcome (no silent default is an error; a failure without a `format_error` node is `unsupported`).
I3. An error's arguments are exactly the values its `format_error` node declares, field by field: a template can only
    render the fields it lists. With I3 the code check (`guard.inv_no_sensitive_in_messages`) is enough to show that
    no template renders a sensitive parameter's value: it checks that such a node lists no value field.
I4. The evaluator is a total function (Lean accepted `eval` without `partial`, so every spec and input has exactly
    one outcome): it never crashes and is deterministic.

I2 (every value that reaches the output passed through every validate node of its parameter) is checked in code over
the IR graph only (`guard.inv_validates_on_path`); it is not proved here.
-/
import RepoForgeIR.Eval

namespace RF.Laws.Policy

open RF

/-- I1. An error from `failWith` comes from a `format_error` node: its class, exit code and template id. -/
theorem error_from_format_error {α : Type} (s : Spec) (opIdx onErr : Nat) (param : Option Nat)
    (offered : Offered) (e : Err) (h : (failWith s opIdx onErr param offered : M α) = .error (.err e)) :
    ∃ cls exit fields after, nth? s.ops onErr = some { op := .formatError cls exit fields, after := after } ∧
      e.tmpl = onErr ∧ e.cls = cls ∧ e.exit = exit ∧ e.op = opIdx := by
  unfold failWith at h
  split at h
  next cls exit fields after heq =>
    split at h
    next args _ =>
      simp only [throw, throwThe, MonadExceptOf.throw, Except.error.injEq, Outcome.err.injEq] at h
      subst h
      exact ⟨cls, exit, fields, after, heq, rfl, rfl, rfl, rfl⟩
    next => simp [throw, throwThe, MonadExceptOf.throw] at h
  next => simp [throw, throwThe, MonadExceptOf.throw] at h

/-- I1, the other half: a failure whose error edge does not point at a `format_error` node is never an error
outcome (it is `unsupported`, which the generator's filters reject). -/
theorem no_format_error_no_error {α : Type} (s : Spec) (opIdx onErr : Nat) (param : Option Nat)
    (offered : Offered) (hnot : ∀ cls exit fields after,
      nth? s.ops onErr ≠ some { op := .formatError cls exit fields, after := after }) :
    (failWith s opIdx onErr param offered : M α) = .error .unsupported := by
  unfold failWith
  split
  next cls exit fields after heq => exact absurd heq (hnot cls exit fields after)
  next => rfl

/-- I3. An error's arguments are exactly its `format_error` node's declared fields, each with the value the failing
op offered for that field. -/
theorem args_are_declared_fields {α : Type} (s : Spec) (opIdx onErr : Nat) (param : Option Nat)
    (offered : Offered) (e : Err) (h : (failWith s opIdx onErr param offered : M α) = .error (.err e)) :
    ∃ cls exit fields after, nth? s.ops onErr = some { op := .formatError cls exit fields, after := after } ∧
      fields.mapM (fun (a, f) => (lookup? f offered).map (fun x => (a, x))) = some e.args := by
  unfold failWith at h
  split at h
  next cls exit fields after heq =>
    split at h
    next args hargs =>
      simp only [throw, throwThe, MonadExceptOf.throw, Except.error.injEq, Outcome.err.injEq] at h
      subst h
      exact ⟨cls, exit, fields, after, heq, hargs⟩
    next => simp [throw, throwThe, MonadExceptOf.throw] at h
  next => simp [throw, throwThe, MonadExceptOf.throw] at h

/-- I4. Totality and determinism: every spec and input has exactly one outcome. -/
theorem eval_total_deterministic (s : Spec) (i : Input) :
    ∃ o, eval s i = o ∧ ∀ o', eval s i = o' → o' = o :=
  ⟨eval s i, rfl, fun _ h => h.symm⟩

end RF.Laws.Policy
