import Std
def arrive (t : Nat) (leg : Nat × Nat) := max (t + leg.1) leg.2 + 1
def finish : Nat → List (Nat × Nat) → Nat
  | t, [] => t
  | t, l :: ls => finish (arrive t l) ls
def travel (ls : List (Nat × Nat)) := (ls.map (fun l => l.1 + 1)).sum
