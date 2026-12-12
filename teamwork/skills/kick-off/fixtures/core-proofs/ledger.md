# Teamwork core: ledger for the Lean 4 verification

Each row names a rule of teamwork's core and ends with its status: `proved:` theorems of `proofs/` that state it over every reachable state; `violated:` a theorem or example showing the code allows the bad move; `case:` a trace in `traces/` or an example showing it; `out of scope:` why the model leaves it out. `../replay-core-proofs.py` checks each status and each theorem named, and replays `traces/` and the live board through the Lean `replay` and the Python core.


## State machines

| id | rule | mark |
| --- | --- | --- |
| SM1 | Task state  | proved: `board_inv`, `resolve_guard`, `resolve_stops`, `reopen_opens_chain`, `edit_inv`, `file_fresh_number`; case: `ex_stopped_dep_blocks`; out of scope: not modelled |
| SM2 | Holders  | proved: `park_owner_alone`, `park_unpark_needs_owner`, `holders_need_comment`, `closed_task_has_no_new_holders`, `closed_session_holds_nothing`; case: traces |
| SM3 | Wait  | proved: `one_wait` |
| SM4 | Question  | proved: `settle_owner_needs_owner`, `only_decisions_answer` |
| SM5 | Decision binding  | proved: `board_inv`, `decisionRefusals_supersedes`, `supersede_once` |
| SM6 | Change life  | proved: `closed_change_final`, `fileChange_fresh`, `changes_inv`, `one_open_change_per_branch`, `removed_branch_has_no_open_change`; case: `ex_hand_record_merges_unapproved`, a hand-written record, which the heartbeat's `unapproved` line names (A2); case: traces |
| SM7 | Verdict and its carry  | proved: `merge_requires_approval`, `verdict_at_tip`, `merge_refuses_moved_back`; case: `ex_fix_later_still_merges_approved`, by design; out of scope: not modelled |
| SM8 | Session life and role  | proved: `start_refusals`, `close_refuses_waiting`, `closed_session_holds_nothing`; case: traces; out of scope: not modelled |
| SM9 | Worktree and branch  | proved: `remove_refuses_unclean`, `remove_deletes_only_landed`, `removed_branch_has_no_open_change`, `branch_named_by_owner` |
| SM10 | Heartbeat wait and wake  | proved: `own_record_never_wakes`, `emit_once`; out of scope: not modelled |
| SM11 | Criterion run cache  | proved: `live_capped`; case: `ex_cap_per_worktree`; out of scope: not modelled |
| SM12 | Board write  | proved: `no_lost_write`, `swap_on_tip`; out of scope: not modelled |
| SM13 | Record form  | proved: `old_form_refused`; out of scope: not modelled |

## Drifts

| id | rule | mark |
| --- | --- | --- |
| D1 | Board holders vs live sessions  | proved: `closed_session_holds_nothing`; case: traces |
| D2 | Holders vs a closed task  | proved: `closed_task_has_no_new_holders`; case: traces |
| D3 | A change's approved sha vs its branch ti | proved: `merge_requires_approval` |
| D4 | The base  | proved: `merge_refuses_moved_back`, `verdict_at_tip`; out of scope: not modelled |
| D5 | Change record vs git  | proved: `removed_branch_has_no_open_change`; case: traces |
| D6 | Two `OPEN` changes on one branch  | proved: `one_open_change_per_branch`; case: traces |
| D7 | Task pane vs board  | out of scope: not modelled |
| D8 | The heartbeat's kept read vs board  | out of scope: not modelled |
| D9 | Run cache vs code and environment  |  before stage 2; out of scope: not modelled; a live stage's transcript stays keyed by its text and watched files (SM11) |
| D10 | A playbook's command or rule vs a script | proved: `merge_requires_owner`; case: traces; out of scope: not modelled |
| D11 | The hook's role lookup vs the writer's n | out of scope: not modelled |
| D12 | Branch-name rule  | proved: `branch_named_by_owner`, `word_before_name_not_owned`; case: traces |
| D13 | Decision and park checks vs concurrent w | proved: `supersede_once` |
| D14 | Link invariants  | proved: `board_inv`, one parent under writes the swap serializes; case: traces |
| D15 | Change record vs a concurrent writer of  | proved: `verdict_never_lost` |
| D16 | Board projection vs ref  | out of scope: not modelled |
| D17 | Owner's words vs the session that record | out of scope: not modelled; `ex_worker_owner_decision` shows it |
| D18 | Live-name cache vs host  | out of scope: not modelled |
| D19 | Heartbeat feed file vs reports fed  | out of scope: not modelled |
| D20 | Stop hook goal vs board  | out of scope: not modelled |

## Assumptions

| id | rule | mark |
| --- | --- | --- |
| A1 | board  | out of scope: not modelled |
| A2 | board, landing  |  (change 385); case: traces; case: traces |
| A3 | board  | proved: `file_fresh_number` |
| A4 | board  | proved: `post_appends` |
| A5 | board, heartbeat  | out of scope: not modelled |
| A6 | sessions  | proved: `start_refusals`, `closed_session_holds_nothing`; case: traces |
| A7 | gate  | out of scope: not modelled |
| A8 | sessions  | out of scope: not modelled |
| A9 | verdict  | out of scope: not modelled |
| A10 | merge  | out of scope: not modelled |
| A11 | landing  | out of scope: not modelled |
| A12 | landing  | out of scope: not modelled |
| A13 | names  | proved: `branch_named_by_owner`, `word_before_name_not_owned`; case: traces |
| A14 | worktrees  | out of scope: not modelled |
| A15 | wake  | proved: `holders_need_comment` |
| A16 | signal  | out of scope: not modelled |
| A17 | records  | proved: `old_form_refused` |
| A18 | run cache  |  before stage 2; out of scope: not modelled |
| A19 | identity  | out of scope: not modelled |
| A20 | scope  | out of scope: not modelled |
| A21 | owner words  | out of scope: not modelled |
| A22 | release  | out of scope: not modelled |
| A23 | close  | out of scope: not modelled |

## Guarantees

| id | rule | mark |
| --- | --- | --- |
| G1 | board  |  (traces: no gap); proved: `no_lost_write` |
| G2 | board  | proved: `board_inv`, `post_appends` |
| G3 | board  | proved: `refused_keeps`, `board_inv`; out of scope: not modelled |
| G4 | board  | proved: `edit_checks_base` |
| G5 | board  | proved: `resolve_guard`, `resolve_stops`, `board_inv` |
| G6 | board  | proved: `reopen_opens_chain`, `reopen_only_opens` |
| G7 | board  | proved: `park_owner_alone`, `park_unpark_needs_owner` |
| G8 | gate  | proved: `gate_decision_is_own`, `gate_owner_decision_quotes` |
| G9 | board  | proved: `board_inv`; case: traces |
| G10 | landing  | proved: `merge_requires_approval`, `verdict_at_tip`, `changes_inv` |
| G11 | landing  | proved: `verdict_at_tip` |
| G12 | landing  | proved: `merge_refuses_moved_back` |
| G13 | landing  | proved: `merge_push_refused`; out of scope: not modelled |
| G14 | landing  | proved: `changes_inv`, `closed_change_final` |
| G15 | landing  | proved: `fileChange_fresh` |
| G16 | landing  | proved: `abandon_gate` |
| G17 | sessions  | proved: `close_refuses_waiting`, `removed_branch_has_no_open_change`; case: traces |
| G18 | worktrees  | proved: `remove_refuses_unclean`, `remove_deletes_only_landed`; out of scope: not modelled |
| G19 | sessions  | proved: `start_refusals` |
| G20 | heartbeat  | proved: `own_record_never_wakes`, `emit_once`; out of scope: not modelled |
| G21 | hook  | proved: `worker_cd_denied` |
| G22 | run cache  |  before stage 2; out of scope: not modelled |
| G23 | live checks  | proved: `live_capped`; out of scope: not modelled |
