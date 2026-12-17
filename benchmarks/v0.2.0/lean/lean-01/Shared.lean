import Std
def flipList : List Nat → List Nat
  | [] => []
  | x :: xs => flipList xs ++ [x]
