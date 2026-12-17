# Model report

_All data is synthetic. 'Planted problem' = an anomaly deliberately injected by `generate_data.py`._

Companies: 1,000  |  with planted problems: 50  |  5-fold stratified cross-validation, out-of-fold scores  |  model used for dashboard: **random_forest**

## Validation

| model                           |   roc_auc |   pr_auc |   precision_at_50 |   recall_at_50 |
|:--------------------------------|----------:|---------:|------------------:|---------------:|
| logistic_regression             |     0.995 |    0.945 |              0.88 |           0.88 |
| random_forest                   |     0.996 |    0.971 |              0.92 |           0.92 |
| rule_based_score                |     0.988 |    0.797 |              0.72 |           0.72 |
| combined (0.5 rule + 0.5 model) |     0.998 |    0.973 |              0.94 |           0.94 |

Precision@50: of the 50 companies ranked riskiest, the share that really had a planted problem. Recall@50: the share of all planted problems that made the top 50.

## Combined risk band vs planted problems

| combined_risk_band   |   no planted problem |   planted problem |
|:---------------------|---------------------:|------------------:|
| High                 |                    4 |                49 |
| Low                  |                  928 |                 1 |
| Medium               |                   18 |                 0 |

## What drives the model

| feature                        |   random_forest_importance |   logistic_coefficient_std |
|:-------------------------------|---------------------------:|---------------------------:|
| worst_turnover_vs_sector       |                      0.211 |                     -2.395 |
| benford_chi_square             |                      0.124 |                      1.783 |
| benford_mad                    |                      0.118 |                      0.492 |
| vat_ratio_shift_vs_own_history |                      0.109 |                     -2.598 |
| max_days_late                  |                      0.098 |                      1.954 |
| vat_dev_last2                  |                      0.087 |                     -0.075 |
| vat_dev_latest                 |                      0.075 |                     -0.045 |
| seriously_late_count           |                      0.075 |                      1.624 |
| late_or_unfiled_count          |                      0.041 |                     -1     |
| log_turnover                   |                      0.024 |                      0.642 |
| worst_ct_vs_sector             |                      0.02  |                      0.212 |
| company_age_years              |                      0.017 |                      0.285 |
| not_filed_count                |                      0.001 |                      0.08  |

## Top 15 of the case queue

|   priority_rank |   company_num | company_name                      | sector_name           |   combined_risk_score |   rule_risk_score |   model_risk_probability | planted_anomalies                  | risk_reasons                                                                                                                |
|----------------:|--------------:|:----------------------------------|:----------------------|----------------------:|------------------:|-------------------------:|:-----------------------------------|:----------------------------------------------------------------------------------------------------------------------------|
|               1 |        583702 | Carraig Hospitality Limited       | Accommodation & food  |                  70.5 |              45   |                     0.96 | late_filing, fabricated_invoices   | 4 late returns; invoice digits fail Benford test (p=1.3e-29)                                                                |
|               2 |        543824 | Brackenridge Engineering Limited  | Manufacturing         |                  69.9 |              45   |                     0.95 | under_declared_vat, late_filing    | VAT/turnover 46% below sector median (last 2 yrs); 4 late returns                                                           |
|               3 |        530849 | Dunmore Pharmacy Limited          | Retail trade          |                  69.4 |              45   |                     0.94 | late_filing, fabricated_invoices   | 5 late returns; invoice digits fail Benford test (p=1.2e-55)                                                                |
|               4 |        660707 | Stonebridge Wholesale Limited     | Wholesale trade       |                  68.9 |              45   |                     0.93 | under_declared_vat, late_filing    | VAT/turnover 51% below sector median (last 2 yrs); 5 late returns, 1 not filed                                              |
|               5 |        147072 | Copperbeech Plastics Limited      | Manufacturing         |                  67.6 |              43.9 |                     0.91 | turnover_drop, late_filing         | turnover fell 58% more than sector in 2022; CT paid fell 80% more than sector; 5 late returns, 1 not filed                  |
|               6 |        696349 | Knockmore Design DAC              | Professional services |                  67.3 |              45.7 |                     0.89 | turnover_drop, fabricated_invoices | turnover fell 63% more than sector in 2024; CT paid fell 63% more than sector; invoice digits fail Benford test (p=9.3e-32) |
|               7 |        521203 | Riverside Couriers Limited        | Transport & storage   |                  65.5 |              35   |                     0.96 | under_declared_vat                 | VAT/turnover 52% below sector median (last 2 yrs); CT paid fell 105% more than sector                                       |
|               8 |        300113 | Bramblehill Stores Limited        | Retail trade          |                  64.2 |              43.2 |                     0.85 | under_declared_vat, turnover_drop  | VAT/turnover 53% below sector median (last 2 yrs); turnover fell 43% more than sector in 2024; 2 late returns               |
|               9 |        551746 | Ballyhale Inns Limited            | Accommodation & food  |                  63.4 |              41.7 |                     0.85 | under_declared_vat                 | VAT/turnover 56% below sector median (last 2 yrs); CT paid fell 145% more than sector; 2 late returns                       |
|              10 |        534630 | Copperbeech Manufacturing Limited | Manufacturing         |                  61   |              36.8 |                     0.85 | under_declared_vat, turnover_drop  | VAT/turnover 38% below sector median (last 2 yrs); turnover fell 56% more than sector in 2022                               |
|              11 |        694569 | Westlink Healthcare DAC           | Health & social work  |                  60.6 |              30.6 |                     0.91 | under_declared_vat, late_filing    | VAT/turnover 28% below sector median (last 2 yrs); 4 late returns                                                           |
|              12 |        365796 | Clonmore Supplies Limited         | Wholesale trade       |                  60.1 |              36.2 |                     0.84 | turnover_drop, late_filing         | turnover fell 52% more than sector in 2022; 5 late returns, 1 not filed                                                     |
|              13 |        315006 | Glenbrook Catering Limited        | Accommodation & food  |                  58.2 |              35   |                     0.81 | fabricated_invoices                | CT paid fell 134% more than sector; invoice digits fail Benford test (p=1.8e-41)                                            |
|              14 |        281909 | Inishfree Construction Limited    | Construction          |                  58   |              26.8 |                     0.89 | under_declared_vat                 | VAT/turnover 35% below sector median (last 2 yrs); CT paid fell 117% more than sector                                       |
|              15 |        549410 | Beacon Consulting Limited         | Professional services |                  57.6 |              31.9 |                     0.83 | turnover_drop, late_filing         | turnover fell 57% more than sector in 2023; 3 late returns                                                                  |
