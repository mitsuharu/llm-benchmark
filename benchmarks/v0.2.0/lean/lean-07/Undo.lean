import Shared

theorem restore (s : Doc) (x : Nat) (h : x ≠ s.body) : undo (commit s x) = { s with rev := s.rev + 2 } := by
  -- PROOF
