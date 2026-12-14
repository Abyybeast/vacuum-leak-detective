# Diagnosis report

Data: 10000 scenarios, seed 42, generated on macmini (commit d30410c). Split 6000/2000/2000 (train/validation/test, stratified). All numbers below are on the test set.

| Method | Accuracy | Macro-F1 |
|---|---|---|
| Rule baseline | 64.1 % | 0.619 |
| Gradient boosting | 87.7 % | 0.877 |

ML beats the baseline by +23.6 accuracy points (+0.257 macro-F1).

## Recall per class

| Class | Rules | ML |
|---|---|---|
| normal | 85.6 % | 93.1 % |
| real_leak | 30.0 % | 79.0 % |
| high_outgassing | 80.8 % | 85.0 % |
| virtual_leak | 62.0 % | 99.7 % |
| degraded_pump | 88.9 % | 82.6 % |
| restriction | 37.5 % | 86.8 % |

## Most frequent confusions (true -> predicted, count)

Rules: restriction -> degraded_pump (162); real_leak -> normal (121); real_leak -> high_outgassing (89); virtual_leak -> normal (64)

ML: degraded_pump -> restriction (56); high_outgassing -> real_leak (44); real_leak -> high_outgassing (35); real_leak -> normal (33)

## Feature importance (permutation, validation set, drop in macro-F1)

- pd_late_slope: 0.387 ± 0.003
- log_speed_ratio: 0.171 ± 0.005
- log_gas_load_per_area: 0.148 ± 0.008
- t_1kPa_norm: 0.118 ± 0.004
- t_13Pa_norm: 0.087 ± 0.007
- log_ror_slope0: 0.015 ± 0.004
- t_13Pa: 0.008 ± 0.001
- log_p_end: 0.006 ± 0.002
- ror_curvature: 0.003 ± 0.002
- t_1e-2Pa: 0.003 ± 0.001
- t_1e-3Pa: 0.003 ± 0.003
- t_1kPa: 0.003 ± 0.002
- ror_slope_ratio: 0.002 ± 0.003
- t_1Pa: 0.001 ± 0.001
- ror_levelling: 0.001 ± 0.003

## Ten most confusing test cases

| Scenario | True | ML | Rules | ML p(true) |
|---|---|---|---|---|
| 3313 | real_leak | normal | normal | 0.001 |
| 1861 | real_leak | normal | normal | 0.002 |
| 9431 | restriction | normal | normal | 0.003 |
| 7358 | high_outgassing | real_leak | normal | 0.004 |
| 8060 | high_outgassing | real_leak | normal | 0.011 |
| 4832 | high_outgassing | normal | normal | 0.011 |
| 1634 | high_outgassing | normal | high_outgassing | 0.014 |
| 5141 | restriction | normal | normal | 0.014 |
| 4951 | real_leak | high_outgassing | high_outgassing | 0.018 |
| 2852 | high_outgassing | normal | normal | 0.021 |

Figures: [confusion.png](media/confusion.png), importance.png, confusing_cases.png.
