import Shared

theorem splitPaid (p q r a b c : Nat) (h : q < p) (hab : a ≤ b) (hbc : b ≤ c) : paid p q r b - paid p q r a + (paid p q r c - paid p q r b) = paid p q r c - paid p q r a := by
  -- PROOF
