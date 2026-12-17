import Shared

theorem history (s : Doc) (xs : List Nat) : (batch s xs).rev + s.past.length = s.rev + (batch s xs).past.length := by
  -- PROOF
