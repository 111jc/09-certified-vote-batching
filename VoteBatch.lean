import Std

namespace VoteBatch

variable {α : Type} [DecidableEq α]

/-- Top two distinct classes, allowing zero counts, an unseen rival and tied leaders. -/
structure PairAt (p : List α) (w r : α) : Prop where
  distinct : w ≠ r
  first : ∀ x, p.count x ≤ p.count w
  second : ∀ x, x ≠ w → p.count x ≤ p.count r

def gap (p : List α) (w r : α) : Nat := p.count w - p.count r

def width (R m : Nat) : Nat := min R (1 + (R - m) / 2)

/-- A bounded natural score has a maximizer even on an infinite nonempty subset. -/
private theorem existsBest {β : Type} (P : β → Prop) (f : β → Nat)
    (witness : ∃ x, P x) (n : Nat) (bound : ∀ x, P x → f x ≤ n) :
    ∃ a, P a ∧ ∀ x, P x → f x ≤ f a := by
  classical
  induction n with
  | zero =>
    obtain ⟨a, ha⟩ := witness
    exact ⟨a, ha, fun x hx => Nat.le_trans (bound x hx) (Nat.zero_le _)⟩
  | succ n ih =>
    by_cases h : ∃ a, P a ∧ f a = n + 1
    · obtain ⟨a, ha, e⟩ := h
      exact ⟨a, ha, fun x hx => e ▸ bound x hx⟩
    · apply ih
      intro x hx
      have hn : f x ≠ n + 1 := fun he => h ⟨x, hx, he⟩
      have hb := bound x hx
      omega

theorem pair_exists (p : List α) (u v : α) (uv : u ≠ v) :
    ∃ w r, PairAt p w r := by
  obtain ⟨w, _, first⟩ := existsBest (fun _ : α => True) p.count ⟨u, trivial⟩ p.length
    (fun _ _ => List.count_le_length)
  have rival : ∃ x, x ≠ w := by
    by_cases h : u = w
    · exact ⟨v, fun he => uv (h.trans he.symm)⟩
    · exact ⟨u, h⟩
  obtain ⟨r, hr, second⟩ := existsBest (fun x => x ≠ w) p.count rival p.length
    (fun _ _ => List.count_le_length)
  exact ⟨w, r, ⟨hr.symm, fun x => first x trivial, second⟩⟩

theorem empty_gap (w r : α) : gap ([] : List α) w r = 0 := rfl

theorem before_half_not_strict (p : List α) (w r : α) {R : Nat} (early : p.length ≤ R) :
    gap p w r ≤ R := by
  have h : p.count w ≤ p.length := List.count_le_length
  unfold gap
  omega

private theorem count_mono (p s : List α) (x : α) :
    p.count x ≤ (p ++ s).count x := by simp

private theorem count_growth (p s : List α) (x : α) :
    (p ++ s).count x ≤ p.count x + s.length := by
  simp only [List.count_append]
  exact Nat.add_le_add_left List.count_le_length _

/-- Competing classes include every element of the answer alphabet. -/
theorem strict_lock {p : List α} {w r : α} {R : Nat}
    (h : PairAt p w r) (lock : R < gap p w r)
    (s : List α) (budget : s.length ≤ R) :
    ∀ x, x ≠ w → (p ++ s).count x < (p ++ s).count w := by
  intro x hx
  have h1 := h.second x hx
  have h2 := count_growth p s x
  have h3 := count_mono p s w
  unfold gap at lock
  omega

theorem locked_winner {p : List α} {w r : α} {R : Nat}
    (h : PairAt p w r) (lock : R < gap p w r)
    (s : List α) (budget : s.length ≤ R) (chosen : α)
    (winner : ∀ x, (p ++ s).count x ≤ (p ++ s).count chosen) : chosen = w := by
  by_cases hn : chosen = w
  · exact hn
  · have hlt := strict_lock h lock s budget chosen hn
    have hle := winner w
    omega

/-- The two maximizers before and after extension may be entirely different. -/
theorem gap_growth {p s : List α} {w r w' r' : α}
    (old : PairAt p w r) (new : PairAt (p ++ s) w' r') :
    gap (p ++ s) w' r' ≤ gap p w r + s.length := by
  have hi := count_growth p s w'
  have hm := old.first w'
  have hr : p.count r ≤ (p ++ s).count r' := by
    by_cases eq : w' = w
    · subst w'
      exact Nat.le_trans (count_mono p s r) (new.second r old.distinct.symm)
    · exact Nat.le_trans (old.first r) (Nat.le_trans (count_mono p s w) (new.second w (fun he => eq he.symm)))
  unfold gap
  omega

theorem no_early_lock {p s : List α} {w r w' r' : α} {R : Nat}
    (old : PairAt p w r) (new : PairAt (p ++ s) w' r')
    (_positive : 0 < R) (unlocked : gap p w r ≤ R)
    (short : s.length < width R (gap p w r)) :
    gap (p ++ s) w' r' ≤ R - s.length := by
  have small := Nat.lt_of_lt_of_le short (Nat.min_le_right R (1 + (R - gap p w r) / 2))
  have growth := gap_growth old new
  omega

/-- A live wave always contains at least one ticket and fits in the remaining budget. -/
theorem width_bounds {R m : Nat} (pos : 0 < R) : 0 < width R m ∧ width R m ≤ R := by
  unfold width
  omega

theorem width_le_until_trigger {p s : List α} {w r w' r' : α} {R : Nat}
    (old : PairAt p w r) (new : PairAt (p ++ s) w' r') (pos : 0 < R)
    (unlocked : gap p w r ≤ R) (trigger : R - s.length < gap (p ++ s) w' r') :
    width R (gap p w r) ≤ s.length := by
  by_cases hn : s.length < width R (gap p w r)
  · have := no_early_lock old new pos unlocked hn
    omega
  · omega

/-- Voting for the current leader attains the margin-growth bound exactly. -/
theorem all_leader_growth {p : List α} {w r : α} (old : PairAt p w r) (j : Nat) :
    PairAt (p ++ List.replicate j w) w r ∧
    gap (p ++ List.replicate j w) w r = gap p w r + j := by
  have unchanged (x : α) (hx : x ≠ w) : (p ++ List.replicate j w).count x = p.count x := by
    simp [List.count_replicate, Ne.symm hx]
  constructor
  · refine ⟨old.distinct, ?_, ?_⟩
    · intro x
      by_cases e : x = w
      · subst x
        exact Nat.le_refl _
      · rw [unchanged x e]
        exact Nat.le_trans (old.first x) (count_mono p _ w)
    · intro x hx
      rw [unchanged x hx, unchanged r old.distinct.symm]
      exact old.second x hx
  · unfold gap
    rw [unchanged r old.distinct.symm]
    simp only [List.count_append, List.count_replicate_self]
    have hr := old.first r
    omega

/-- When the budget permits another ticket, a wave one longer can overissue. -/
theorem width_tight {p : List α} {w r : α} {R : Nat} (old : PairAt p w r)
    (unlocked : gap p w r ≤ R) (room : width R (gap p w r) < R) :
    R - width R (gap p w r) < gap (p ++ List.replicate (width R (gap p w r)) w) w r := by
  rw [(all_leader_growth old _).2]
  unfold width at *
  omega

/-- Losing a tie is allowed here: every rival must still fit below or at the leader. -/
theorem tie_lock_requires_gap {p : List α} {w r : α} {R : Nat}
    (pair : PairAt p w r) (noOvertake : ∀ x, x ≠ w → p.count x + R ≤ p.count w) :
    R ≤ gap p w r := by
  have hr := noOvertake r pair.distinct.symm
  unfold gap
  omega

def tieWidth (R m : Nat) : Nat := min R (max 1 ((R - m + 1) / 2))

theorem no_early_tie_lock {p s : List α} {w r w' r' : α} {R : Nat}
    (old : PairAt p w r) (new : PairAt (p ++ s) w' r') (positive : 0 < s.length)
    (short : s.length < tieWidth R (gap p w r)) :
    gap (p ++ s) w' r' < R - s.length := by
  have small := Nat.lt_of_lt_of_le short (Nat.min_le_right R (max 1 ((R - gap p w r + 1) / 2)))
  have growth := gap_growth old new
  omega

/-- A receipt's index denotes its place in a fixed, immutable tape. -/
inductive Commits (tape : List α) : List α → Prop
  | nil : Commits tape []
  | next {p x} : Commits tape p → tape[p.length]? = some x → Commits tape (p ++ [x])

def ValidBuffer (tape : List α) (buffer : Nat → Option α) : Prop :=
  ∀ i x, buffer i = some x → tape[i]? = some x

omit [DecidableEq α] in
theorem commit_buffered {tape p : List α} {buffer : Nat → Option α} {x : α}
    (good : ValidBuffer tape buffer) (h : Commits tape p) (ready : buffer p.length = some x) :
    Commits tape (p ++ [x]) := .next h (good _ _ ready)

omit [DecidableEq α] in
theorem committed_prefix {tape p : List α} (h : Commits tape p) :
    ∃ s, tape = p ++ s := by
  induction h with
  | nil => exact ⟨tape, rfl⟩
  | @next p x _ lookup ih =>
    obtain ⟨s, hs⟩ := ih
    cases s with
    | nil => simp [hs, List.getElem?_eq_none (Nat.le_refl p.length)] at lookup
    | cons y tail =>
      have eq : y = x := by
        simpa [hs, List.getElem?_append_right] using lookup
      exact ⟨tail, by simp [hs, eq]⟩

theorem ordered_lock {tape p : List α} {w r : α} (h : Commits tape p)
    (pair : PairAt p w r) (lock : tape.length - p.length < gap p w r)
    (chosen : α) (winner : ∀ x, tape.count x ≤ tape.count chosen) : chosen = w := by
  obtain ⟨s, rfl⟩ := committed_prefix h
  apply locked_winner pair lock s _ chosen winner
  simp only [List.length_append]
  omega

omit [DecidableEq α] in
/-- At the cap even a tied endpoint uses exactly the same deterministic selector. -/
theorem ordered_terminal {tape p : List α} (h : Commits tape p)
    (full : p.length = tape.length) (select : List α → α) : select p = select tape := by
  obtain ⟨s, rfl⟩ := committed_prefix h
  cases s with
  | nil => simp
  | cons _ _ => simp at full

#print axioms pair_exists
#print axioms empty_gap
#print axioms before_half_not_strict
#print axioms strict_lock
#print axioms locked_winner
#print axioms gap_growth
#print axioms no_early_lock
#print axioms width_bounds
#print axioms width_le_until_trigger
#print axioms all_leader_growth
#print axioms width_tight
#print axioms tie_lock_requires_gap
#print axioms no_early_tie_lock
#print axioms commit_buffered
#print axioms committed_prefix
#print axioms ordered_lock
#print axioms ordered_terminal
end VoteBatch
