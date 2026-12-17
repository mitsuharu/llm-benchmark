import Shared

theorem corrected (a b : Nat) (ls : List (Nat × Nat)) (h : a < b) : finish a ls = finish b ls ↔ b + travel ls ≤ finish 0 ls := by
  -- PROOF
