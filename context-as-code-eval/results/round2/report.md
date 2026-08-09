# Context-as-Code Eval Results

Trials: 120

| group | n | accuracy | ctx_tokens_mean | ctx_tokens_median | out_tokens_mean | cost_mean_usd | turns_mean | tool_calls_mean | tool_error_trials | no_code_trials | timeouts | wall_secs_mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A_xl | 24 | 1 | 6855 | 7032 | 506 | 0.000484 | 3.62 | 2.62 | 0 | 0 | 0 | 16.2 |
| B0_xl | 24 | 1 | 7263 | 6926 | 438 | 0.00047 | 3.62 | 2.62 | 0 | 0 | 0 | 15.8 |
| B_xl | 24 | 1 | 4803 | 3540 | 298 | 0.000358 | 2.62 | 1.62 | 0 | 0 | 0 | 9.9 |
| C_xl | 24 | 1 | 854 | 850 | 363 | 0.000113 | 1 | 0 | 0 | 0 | 0 | 8.5 |
| D_xl | 24 | 1 | 2062 | 2012 | 203 | 0.000184 | 2.04 | 1.04 | 0 | 0 | 0 | 8.1 |

## Per-task accuracy

| task | A_xl | B0_xl | B_xl | C_xl | D_xl |
|---|---|---|---|---|---|
| t1_filter_count | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| t2_filter_list | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| t3_argmax_user | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| t4_sum_team_hours | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| t5_lead_email | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| t6_commenters | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| t7_blocked_team | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| t8_hours_after | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
