import Std
def pairs : Nat → Nat × Nat
  | 0 => (0,0)
  | 1 => (0,1)
  | n+2 => ((pairs n).1 + 1, (pairs n).2)
