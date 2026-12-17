import Shared

theorem drainChunk (xs ys acc : List Nat) : drain (xs ++ ys) acc = drain ys (drain xs acc) := by
  -- PROOF
