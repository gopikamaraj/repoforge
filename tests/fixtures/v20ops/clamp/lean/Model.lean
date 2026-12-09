structure Args where
  low : Int
  high : Int

def run (a : Args) (v : Int) : Int :=
  max a.low (min a.high v)

theorem run_le_high (a : Args) (v : Int) (h : a.low ≤ a.high) : run a v ≤ a.high := by
  unfold run
  omega
