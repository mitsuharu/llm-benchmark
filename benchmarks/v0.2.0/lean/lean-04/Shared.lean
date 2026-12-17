import Std
def fill : List Nat → Nat → List Nat
  | [], _ => []
  | c :: cs, d => min c d :: fill cs (d - c)

def within : List Nat → List Nat → Prop
  | [], [] => True
  | x :: xs, y :: ys => x ≤ y ∧ within xs ys
  | _, _ => False
