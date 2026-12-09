/-
v1.9 E1: laws of `config_lookup`, proved once for all inputs on the definitions the certificates evaluate
(docs/v19/DESIGN.md §3).

C1 Without a `configLookup` op the configuration source is exactly the pre-v1.9 `rawConfig` (nothing existing changes).
C2 The first present key path wins: its scalar is the configuration value, whatever the later paths and own entry hold.
C3 An absent key path is skipped: the lookup continues with the next path as if it were not there.
C4 A text on the way makes a deeper path absent (never an error).
C5 A path that names a mapping is outside the invocation model (never a silently chosen value).
C6 With no path present the parameter's own entry is read as before (unless that entry is itself a mapping).
-/
import RepoForgeIR.Ops.Config

namespace RF.Laws

open RF

theorem config_noop (s : Spec) (i : Nat) (p : Param) (inp : Input) (h : hasConfigLookup s.ops = false) :
    rawConfigOf s i p inp = rawConfig p i inp.config := by
  simp [rawConfigOf, h]

theorem config_first_present_wins (p : Param) (i : Nat) (inp : Input) (path : List Txt) (rest : List (List Txt))
    (x : Scalar) (h : treeAt path inp.cfgTree = .leaf (.one x)) :
    configFrom p i inp (path :: rest) = pure (some (.one x)) := by
  simp [configFrom, h]

theorem config_absent_skipped (p : Param) (i : Nat) (inp : Input) (path : List Txt) (rest : List (List Txt))
    (h : treeAt path inp.cfgTree = .absent) :
    configFrom p i inp (path :: rest) = configFrom p i inp rest := by
  simp [configFrom, h]

theorem config_text_on_the_way (a b : Txt) (r : List Txt) (v : Val) :
    treeAt (a :: b :: r) [([a], v)] = .absent := by
  simp [treeAt, lookup?, below, strictPrefix]

theorem config_mapping_unsupported (p : Param) (i : Nat) (inp : Input) (path : List Txt) (rest : List (List Txt))
    (h : treeAt path inp.cfgTree = .mapping) :
    configFrom p i inp (path :: rest) = throw .unsupported := by
  simp [configFrom, h]

theorem config_own_entry (p : Param) (i : Nat) (inp : Input) (h : treeAt [p.name] inp.cfgTree ≠ .mapping) :
    configFrom p i inp [] = rawConfig p i inp.config := by
  unfold configFrom
  split
  · next hm => exact absurd hm h
  · rfl

end RF.Laws
