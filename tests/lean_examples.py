"""Handwritten fixtures, independent of pilot submissions."""
JOIN = """have aux (xs ys : List Nat) : flipList (xs ++ ys) = flipList ys ++ flipList xs := by
  induction xs <;> simp_all [flipList, List.append_assoc]
"""
MONO = """have aux (i j : Nat) (hij : i ≤ j) : paid p q r i ≤ paid p q r j := by
  have hmul := Nat.mul_le_mul_right (p - q - 1) hij
  have eq (x : Nat) : x * (p - q) = x * (p - q - 1) + x := by
    calc
      _ = x * (p - q - 1 + 1) := congrArg (x * ·) (by omega)
      _ = _ := by rw [Nat.mul_succ]
  unfold paid
  rw [eq i, eq j]
  omega
"""
PROOFS = [
    ("induction xs <;> simp_all [flipList, List.append_assoc]",
     JOIN + "induction xs <;> simp_all [flipList, aux]"),
    ("omega", """induction n using pairs.induct with
| case1 => simp [pairs]
| case2 => simp [pairs]
| case3 n ih =>
  simp only [pairs]
  omega"""),
    ("unfold half; omega", "exact ⟨hb, fun i hi hpi => ha (mono i a (by omega) hpi)⟩"),
    ("""induction cs generalizing d with
| nil => simp at h; simp [fill, h]
| cons c cs ih =>
  simp only [List.sum_cons] at h
  simp only [fill, List.sum_cons, ih (d-c) (by omega)]
  omega""",
     """induction cs generalizing d with
| nil => simp [fill, within]
| cons c cs ih => exact ⟨Nat.min_le_left _ _, ih _⟩"""),
    (MONO + "exact aux a b hab", MONO + """have h1 := aux a b hab
have h2 := aux b c hbc
omega"""),
    ("induction xs generalizing acc <;> simp_all [drain, List.append_assoc]",
     "induction xs generalizing acc <;> simp_all [drain]"),
    ("simp [commit, h, undo]", """induction xs generalizing s with
| nil => simp [batch]
| cons x xs ih =>
  rw [batch]
  have e := ih (commit s x)
  unfold commit at *
  split <;> rename_i h <;> simp [h] at * <;> omega"""),
    ("exact ⟨0, 1, 1, 2, by decide⟩", """have aux (ls : List (Nat × Nat)) (t : Nat) :
    finish t ls = max (t + travel ls) (finish 0 ls) := by
  induction ls generalizing t with
  | nil => simp [finish, travel]
  | cons l ls ih =>
    rw [finish, finish, ih (arrive t l), ih (arrive 0 l)]
    simp only [travel, List.map_cons, List.sum_cons, arrive]
    omega
rw [aux ls a, aux ls b]
omega""")
]
