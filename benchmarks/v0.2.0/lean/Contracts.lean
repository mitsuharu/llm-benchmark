import Std

/- maint-01. One key. An epoch represents the identity of the active flight. -/
structure Slot where
  epoch : Nat
  value : Option Nat
  deriving DecidableEq

def invalidate (s : Slot) : Slot := ⟨s.epoch+1, none⟩
def publish (s : Slot) (ticket v : Nat) : Slot :=
  if ticket = s.epoch then ⟨s.epoch, some v⟩ else s

theorem stale_never_writes (s : Slot) (ticket v : Nat) (old : ticket < s.epoch) :
    publish s ticket v = s := by
  simp [publish, Nat.ne_of_lt old]

theorem new_survives (s : Slot) (fresh stale : Nat) :
    publish (publish (invalidate s) (s.epoch+1) fresh) s.epoch stale =
    ⟨s.epoch+1, some fresh⟩ := by
  simp [publish, invalidate]

/- maint-02. A settlement step spends x within its cap while leaving a
   feasible remainder. This covers any tie ordering, not its selection. -/
def validSteps : List (Nat × Nat) → Nat → Prop
  | [], _ => True
  | (cap,x) :: rest, d => x ≤ cap ∧ x ≤ d ∧ d-x ≤ (rest.map Prod.fst).sum ∧ validSteps rest (d-x)

theorem settlement (rows : List (Nat × Nat)) (d : Nat) (feasible : d ≤ (rows.map Prod.fst).sum)
    (h : validSteps rows d) :
    (rows.map Prod.snd).sum = d ∧ ∀ r ∈ rows, r.2 ≤ r.1 := by
  induction rows generalizing d with
  | nil => simp at feasible; simp [feasible]
  | cons r rs ih =>
    obtain ⟨cap,x⟩ := r
    obtain ⟨hc,hd,hf,hr⟩ := h
    obtain ⟨hs,ha⟩ := ih _ hf hr
    simp [hs, hc, ha, Nat.add_sub_of_le hd]
    exact fun a b hh => ha (a,b) hh

def cumulative (p q r n : Nat) := n * (p - q) - min n r
def refund (p q r a b : Nat) := cumulative p q r b - cumulative p q r a

theorem monotonePaid (p q r a b : Nat) (h : q < p ∨ r = 0) (hab : a ≤ b) :
    cumulative p q r a ≤ cumulative p q r b := by
  unfold cumulative
  rcases h with h | h
  · have hm := Nat.mul_le_mul_right (p-q-1) hab
    have eq (i : Nat) : i * (p-q) = i * (p-q-1) + i := by
      rw [← Nat.mul_succ]
      congr 1
      omega
    rw [eq a, eq b]
    omega
  · simp [h, Nat.mul_le_mul_right _ hab]

theorem partition (p q r a b c : Nat) (h : q < p ∨ r = 0) (ab : a ≤ b) (bc : b ≤ c) :
    refund p q r a b + refund p q r b c = refund p q r a c := by
  have h1 := monotonePaid p q r a b h ab
  have h2 := monotonePaid p q r b c h bc
  unfold refund
  omega

theorem fullRefund (p qty d : Nat) (cap : d ≤ p * qty) :
    cumulative p (d / qty) (d % qty) qty + d = qty * p := by
  rw [Nat.mul_comm p qty] at cap
  unfold cumulative
  by_cases h : qty = 0
  · simp [h] at cap
    simp [h, cap]
  have hm := Nat.mod_lt d (Nat.pos_of_ne_zero h)
  have hd := Nat.mod_add_div d qty
  rw [Nat.mul_sub, Nat.min_eq_right (by omega)]
  omega

/- maint-03. Commit receives the validated final text, represented by its ID. -/
structure Doc where
  body : Nat
  rev : Nat
  past : List Nat
  future : List Nat

def commit (s : Doc) (x : Nat) : Doc :=
  if x = s.body then s else ⟨x,s.rev+1,s.body::s.past,[]⟩

def undo (s : Doc) : Doc :=
  match s.past with
  | [] => s
  | y::ys => ⟨y,s.rev+1,ys,s.body::s.future⟩

theorem restore (s : Doc) (x : Nat) (h : x ≠ s.body) :
    undo (commit s x) = ⟨s.body,s.rev+2,s.past,[x]⟩ := by
  simp [commit, h, undo]

theorem same (s : Doc) : commit s s.body = s := by simp [commit]

/- maint-04. Fold over the finish times of all feasible plans. -/
def best : List Nat → Option Nat
  | [] => none
  | t :: ts => some (min t ((best ts).getD t))

theorem optimal (ts : List Nat) (b : Nat) (h : best ts = some b) :
    b ∈ ts ∧ ∀ t ∈ ts, b ≤ t := by
  induction ts generalizing b with
  | nil => simp [best] at h
  | cons x xs ih =>
    cases e : best xs with
    | none =>
      cases xs with
      | nil => simp [best] at h; simp [← h]
      | cons => simp [best] at e
    | some y =>
      obtain ⟨mem,low⟩ := ih y e
      simp [best, e] at h
      subst b
      constructor
      · by_cases hy : x ≤ y
        · simp [Nat.min_eq_left hy]
        · simp [Nat.min_eq_right (by omega : y ≤ x), mem]
      · intro t ht
        rcases List.mem_cons.mp ht with rfl | ht
        · omega
        · have := low t ht
          omega

def service (t d start : Nat) := max (t+d) start + 1

theorem waitingTie (a b d start : Nat) (h : a < b) :
    service a d start = service b d start ↔ b+d ≤ start := by
  unfold service
  omega
