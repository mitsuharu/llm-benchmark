import Shared

theorem spent (cs : List Nat) (d : Nat) (h : d ≤ cs.sum) : (fill cs d).sum = d := by
  -- PROOF
