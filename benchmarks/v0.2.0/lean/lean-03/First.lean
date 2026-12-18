import Shared

theorem shrink (a b : Nat) (h : a + 1 < b) : half a b - a < b - a ∧ b - half a b < b - a := by
  -- PROOF
