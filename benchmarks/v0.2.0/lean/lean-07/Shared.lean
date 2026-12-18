import Std
structure Doc where
  body : Nat
  rev : Nat
  past : List Nat

def commit (s : Doc) (x : Nat) : Doc :=
  if x = s.body then s else ⟨x,s.rev+1,s.body :: s.past⟩

def undo (s : Doc) : Doc :=
  match s.past with
  | [] => s
  | y :: ys => ⟨y,s.rev+1,ys⟩

def batch : Doc → List Nat → Doc
  | s, [] => s
  | s, x :: xs => batch (commit s x) xs
