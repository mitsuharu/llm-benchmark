import Std
def drain : List Nat → List Nat → List Nat
  | [], acc => acc
  | x :: xs, acc => drain xs (x :: acc)
