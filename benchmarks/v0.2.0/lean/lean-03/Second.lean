import Shared

theorem firstTrue (p : Nat → Prop) (mono : ∀ i j, i ≤ j → p i → p j) (a b : Nat) (ha : ¬ p a) (hb : p b) (done : b ≤ a + 1) : p b ∧ ∀ i, i < b → ¬ p i := by
  -- PROOF
