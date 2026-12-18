import Shared

theorem flipJoin (xs ys : List Nat) : flipList (xs ++ ys) = flipList ys ++ flipList xs := by
  -- PROOF
