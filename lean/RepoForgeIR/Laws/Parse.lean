/-
Law 6: key=value `parse` then `format` round-trips on well-formed pairs (structured: the pair is formatted as
`key ++ separator ++ value` and parsed back into the same pair).
-/
import RepoForgeIR.Ops.Process

namespace RF.Laws

open RF

/-- Formatting a structured pair with a one-character separator. -/
def formatKV (c : Nat) (k v : Txt) : Txt := k ++ c :: v

theorem partition_format (c : Nat) (k v : Txt) (hk : c ∉ k) :
    Txt.partition [c] (formatKV c k v) = (k, true, v) := by
  unfold formatKV
  induction k with
  | nil => simp [Txt.partition, Txt.startsWith]
  | cons x xs ih =>
    have hx : x ≠ c := fun e => hk (e ▸ List.mem_cons_self ..)
    have hxs : c ∉ xs := fun h => hk (List.mem_cons_of_mem _ h)
    simp only [List.cons_append, Txt.partition, Txt.startsWith]
    have hb : (x == c) = false := by simp [hx]
    simp only [hb, Bool.false_and, Bool.false_eq_true, ite_false]
    rw [ih hxs]

/-- Law 6. A well-formed pair (its key matches the key pattern and does not contain the separator), formatted and
parsed with `strip = false`, comes back as the same pair. -/
theorem keyValue_round_trip (s : Spec) (j i onErr : Nat) (pat : KeyPat) (c : Nat) (k v : Txt)
    (hpat : pat.matches k = true) (hk : c ∉ k) :
    parseKV s j i [c] pat false onErr (.str (formatKV c k v)) = .ok (.kv k v) := by
  simp only [parseKV, Bool.false_eq_true, ite_false, partition_format c k v hk, hpat, ite_true]
  rfl

/-- Law 6 with `strip = true`: the same, for a formatted pair with no surrounding whitespace. -/
theorem keyValue_round_trip_strip (s : Spec) (j i onErr : Nat) (pat : KeyPat) (c : Nat) (k v : Txt)
    (hpat : pat.matches k = true) (hk : c ∉ k) (hs : Txt.strip (formatKV c k v) = formatKV c k v) :
    parseKV s j i [c] pat true onErr (.str (formatKV c k v)) = .ok (.kv k v) := by
  simp only [parseKV, ite_true, hs, partition_format c k v hk, hpat]
  rfl

/-- For the IR's default key pattern `[A-Za-z_][A-Za-z0-9_]*` and separator `=`, a matching key never contains the
separator, so the round trip needs only that the key matches. -/
def defaultKeyPat : KeyPat :=
  { first := [(65, 90), (97, 122), (95, 95)], rest := [(65, 90), (97, 122), (48, 57), (95, 95)] }

theorem defaultKey_has_no_eq (k : Txt) (h : defaultKeyPat.matches k = true) : 61 ∉ k := by
  cases k with
  | nil => simp [KeyPat.matches] at h
  | cons x xs =>
    simp only [KeyPat.matches, Bool.and_eq_true, List.all_eq_true] at h
    intro hm
    cases hm with
    | head => simp [defaultKeyPat, inRanges] at h
    | tail _ hm =>
      have := h.2 61 hm
      simp [defaultKeyPat, inRanges] at this

theorem keyValue_round_trip_default (s : Spec) (j i onErr : Nat) (k v : Txt)
    (hpat : defaultKeyPat.matches k = true) :
    parseKV s j i [61] defaultKeyPat false onErr (.str (formatKV 61 k v)) = .ok (.kv k v) :=
  keyValue_round_trip s j i onErr defaultKeyPat 61 k v hpat (defaultKey_has_no_eq k hpat)

end RF.Laws
