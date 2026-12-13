# Summary

Costs: list price on input tokens; claude-haiku uses the CLI's total_cost_usd. claude-haiku latency includes CLI start-up (see cli_api_ms_median in summary.json).

## Decide

| setup | n | route acc [95% CI] | relief AUC [95% CI] | relief acc, prior cut [95% CI] | lat med s | lat p90 s | in tok | USD/1000 |
|---|---|---|---|---|---|---|---|---|
| claude-haiku | 176 | 0.852 [0.795, 0.903] | 0.749 [0.677, 0.819] | 0.676 [0.608, 0.756] | 2.42 | 3.29 | 1577 | 0.4047 |
| clef-2 | 176 | 0.852 [0.795, 0.903] | 0.718 [0.645, 0.797] | 0.670 [0.597, 0.744] | 0.22 | 0.40 | 902 | 0.2166 |
| clef-flash | 176 | 0.864 [0.812, 0.915] | 0.683 [0.603, 0.761] | 0.659 [0.597, 0.739] | 0.23 | 0.43 | 902 | 0.0343 |
| clef-omni | 176 | 0.812 [0.750, 0.869] | 0.703 [0.625, 0.779] | 0.636 [0.568, 0.727] | 0.21 | 0.29 | 890 | 0.1335 |
| clef | 176 | 0.858 [0.807, 0.909] | 0.688 [0.607, 0.768] | 0.659 [0.580, 0.727] | 0.25 | 0.46 | 902 | 0.2166 |
| jev | 176 | 0.858 [0.801, 0.909] | 0.752 [0.681, 0.819] | 0.665 [0.608, 0.756] | 0.22 | 0.29 | 1035 | 0.0435 |

## Extract

| setup | n | company | amount | incident_date | account_last4 | state | all correct [95% CI] | lat med s | lat p90 s | in tok | USD/1000 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| clairic-flash | 176 | 0.966 | 0.756 | 0.994 | 1.000 | 0.989 | 0.705 [0.636, 0.773] | 0.95 | 1.96 | 2755 | 0.2755 |
| clairic | 176 | 0.955 | 0.881 | 1.000 | 1.000 | 0.989 | 0.824 [0.767, 0.881] | 1.08 | 2.40 | 2592 | 0.6221 |
| claude-haiku | 176 | 0.955 | 0.932 | 0.994 | 1.000 | 0.994 | 0.881 [0.830, 0.926] | 2.32 | 2.96 | 1289 | 0.3447 |

## Repeats (run 1, 2, 3 on the same emails)

| setup | measure | runs | min | max |
|---|---|---|---|---|
| claude-haiku_decide | route_acc | 0.852, 0.858, 0.852 | 0.852 | 0.858 |
| claude-haiku_decide | relief_auc | 0.749, 0.733, 0.709 | 0.709 | 0.749 |
| claude-haiku_decide | relief_acc_median_cut | 0.676, 0.636, 0.653 | 0.636 | 0.676 |
| jev_decide | route_acc | 0.858, 0.858, 0.858 | 0.858 | 0.858 |
| jev_decide | relief_auc | 0.752, 0.756, 0.753 | 0.752 | 0.756 |
| jev_decide | relief_acc_median_cut | 0.665, 0.688, 0.688 | 0.665 | 0.688 |
| claude-haiku_extract | amount | 0.932, 0.920, 0.915 | 0.915 | 0.932 |
| claude-haiku_extract | all_correct | 0.881, 0.864, 0.858 | 0.858 | 0.881 |
