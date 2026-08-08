# Context-as-Code Eval Results

Trials: 144

| group | n | accuracy | ctx_tokens_mean | ctx_tokens_median | out_tokens_mean | cost_mean_usd | turns_mean | tool_calls_mean | tool_error_trials | no_code_trials | timeouts | wall_secs_mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A_large | 24 | 1 | 7667 | 7431 | 520 | 0.000461 | 3.5 | 2.5 | 0 | 0 | 0 | 18.1 |
| A_small | 24 | 1 | 29370 | 20114 | 604 | 0.001696 | 2.88 | 1.88 | 0 | 0 | 0 | 15.1 |
| B_large | 24 | 1 | 8287 | 7824 | 403 | 0.00052 | 4 | 3 | 0 | 0 | 0 | 14.5 |
| B_small | 24 | 1 | 28040 | 26258 | 490 | 0.001453 | 3.17 | 2.17 | 0 | 0 | 0 | 16.0 |
| C_large | 24 | 1 | 974 | 974 | 264 | 0.000156 | 1 | 0 | 0 | 0 | 0 | 5.5 |
| C_small | 24 | 0.833 | 7851 | 7848 | 162 | 0.000436 | 1 | 0 | 0 | 4 | 0 | 3.1 |

## Per-task accuracy

| task | A_large | A_small | B_large | B_small | C_large | C_small |
|---|---|---|---|---|---|---|
| t1_filter_count | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 1/3 |
| t2_filter_list | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| t3_argmax_user | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| t4_sum_team_hours | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| t5_lead_email | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| t6_commenters | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 2/3 |
| t7_blocked_team | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| t8_hours_after | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 2/3 |
