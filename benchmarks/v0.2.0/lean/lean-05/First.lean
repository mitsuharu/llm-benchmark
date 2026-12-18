import Shared

theorem monotonePaid (p q r a b : Nat) (h : q < p) (hab : a ≤ b) : paid p q r a ≤ paid p q r b := by
  -- PROOF
