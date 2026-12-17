import Shared

theorem drainSpec (xs acc : List Nat) : drain xs acc = xs.reverse ++ acc := by
  -- PROOF
