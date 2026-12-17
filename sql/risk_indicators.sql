-- Risk indicator views (SQLite 3.25+ for window functions).
--
--   v_filing_metrics          one row per company-year: VAT ratio, YoY changes, days late
--   v_sector_year_stats       sector medians per year (median built with ROW_NUMBER)
--   v_filing_vs_sector        each filing compared with its sector-year median
--   v_late_filing_summary     late / unfiled return counts per company
--   v_benford_digits          first-digit distribution of each company's purchase invoices
--   v_company_risk_indicators one row per company: every indicator + rule-based risk score
--
-- The rule-based score here is reproduced in dax/measures.dax; keep the two in step.

DROP VIEW IF EXISTS v_company_risk_indicators;
DROP VIEW IF EXISTS v_benford_digits;
DROP VIEW IF EXISTS v_late_filing_summary;
DROP VIEW IF EXISTS v_filing_vs_sector;
DROP VIEW IF EXISTS v_sector_year_stats;
DROP VIEW IF EXISTS v_filing_metrics;

-- ---------------------------------------------------------------------------
CREATE VIEW v_filing_metrics AS
WITH base AS (
    SELECT
        f.company_num,
        c.sector_code,
        f.tax_year,
        f.turnover,
        f.vat_declared,
        f.ct_paid,
        f.due_date,
        f.filed_date,
        LAG(f.turnover) OVER w AS prev_turnover,
        LAG(f.ct_paid)  OVER w AS prev_ct_paid
    FROM filing f
    JOIN company c USING (company_num)
    WINDOW w AS (PARTITION BY f.company_num ORDER BY f.tax_year)
)
SELECT
    b.*,
    CASE WHEN turnover > 0 THEN vat_declared / turnover END                  AS vat_ratio,
    CASE WHEN prev_turnover > 0 THEN turnover / prev_turnover - 1 END        AS yoy_turnover_change,
    -- ignore CT swings off a tiny base; they are noise, not risk
    CASE WHEN prev_ct_paid >= 5000 THEN ct_paid / prev_ct_paid - 1 END       AS yoy_ct_change,
    CAST(julianday(COALESCE(filed_date, (SELECT value FROM run_parameter WHERE name = 'as_of_date')))
         - julianday(due_date) AS INTEGER)                                   AS days_late,
    CASE WHEN filed_date IS NULL THEN 1 ELSE 0 END                           AS not_filed
FROM base b;

-- ---------------------------------------------------------------------------
-- SQLite has no MEDIAN(); take the middle row (or the mean of the middle two).
CREATE VIEW v_sector_year_stats AS
WITH vat AS (
    SELECT sector_code, tax_year, vat_ratio AS v,
           ROW_NUMBER() OVER (PARTITION BY sector_code, tax_year ORDER BY vat_ratio) AS rn,
           COUNT(*)     OVER (PARTITION BY sector_code, tax_year)                    AS cnt
    FROM v_filing_metrics WHERE vat_ratio IS NOT NULL
), tov AS (
    SELECT sector_code, tax_year, yoy_turnover_change AS v,
           ROW_NUMBER() OVER (PARTITION BY sector_code, tax_year ORDER BY yoy_turnover_change) AS rn,
           COUNT(*)     OVER (PARTITION BY sector_code, tax_year)                              AS cnt
    FROM v_filing_metrics WHERE yoy_turnover_change IS NOT NULL
), ct AS (
    SELECT sector_code, tax_year, yoy_ct_change AS v,
           ROW_NUMBER() OVER (PARTITION BY sector_code, tax_year ORDER BY yoy_ct_change) AS rn,
           COUNT(*)     OVER (PARTITION BY sector_code, tax_year)                        AS cnt
    FROM v_filing_metrics WHERE yoy_ct_change IS NOT NULL
), med_vat AS (
    SELECT sector_code, tax_year, AVG(v) AS median_vat_ratio, MAX(cnt) AS n_companies
    FROM vat WHERE rn IN ((cnt + 1) / 2, (cnt + 2) / 2) GROUP BY sector_code, tax_year
), med_tov AS (
    SELECT sector_code, tax_year, AVG(v) AS median_yoy_turnover_change
    FROM tov WHERE rn IN ((cnt + 1) / 2, (cnt + 2) / 2) GROUP BY sector_code, tax_year
), med_ct AS (
    SELECT sector_code, tax_year, AVG(v) AS median_yoy_ct_change
    FROM ct WHERE rn IN ((cnt + 1) / 2, (cnt + 2) / 2) GROUP BY sector_code, tax_year
), totals AS (
    SELECT sector_code, tax_year,
           SUM(turnover) AS total_turnover, SUM(vat_declared) AS total_vat, SUM(ct_paid) AS total_ct
    FROM v_filing_metrics GROUP BY sector_code, tax_year
)
SELECT t.sector_code, t.tax_year, v.n_companies,
       v.median_vat_ratio, o.median_yoy_turnover_change, c.median_yoy_ct_change,
       t.total_turnover, t.total_vat, t.total_ct
FROM totals t
JOIN med_vat v USING (sector_code, tax_year)
LEFT JOIN med_tov o USING (sector_code, tax_year)
LEFT JOIN med_ct  c USING (sector_code, tax_year);

-- ---------------------------------------------------------------------------
CREATE VIEW v_filing_vs_sector AS
SELECT
    m.company_num, m.sector_code, m.tax_year,
    m.turnover, m.vat_declared, m.ct_paid, m.due_date, m.filed_date, m.days_late, m.not_filed,
    m.vat_ratio, s.median_vat_ratio,
    m.vat_ratio / s.median_vat_ratio - 1                         AS vat_pct_dev_from_sector,
    m.yoy_turnover_change, s.median_yoy_turnover_change,
    m.yoy_turnover_change - s.median_yoy_turnover_change         AS turnover_change_vs_sector,
    m.yoy_ct_change, s.median_yoy_ct_change,
    m.yoy_ct_change - s.median_yoy_ct_change                     AS ct_change_vs_sector
FROM v_filing_metrics m
JOIN v_sector_year_stats s USING (sector_code, tax_year);

-- ---------------------------------------------------------------------------
CREATE VIEW v_late_filing_summary AS
SELECT
    company_num,
    COUNT(*)                                          AS returns_due,
    SUM(CASE WHEN days_late > 0  THEN 1 ELSE 0 END)   AS late_or_unfiled_count,
    SUM(CASE WHEN days_late > 60 THEN 1 ELSE 0 END)   AS seriously_late_count,
    SUM(not_filed)                                    AS not_filed_count,
    MAX(CASE WHEN days_late > 0 THEN days_late ELSE 0 END) AS max_days_late
FROM v_filing_metrics
GROUP BY company_num;

-- ---------------------------------------------------------------------------
CREATE VIEW v_benford_digits AS
WITH expected (digit, expected_share) AS (
    VALUES (1, 0.30103), (2, 0.17609), (3, 0.12494), (4, 0.09691), (5, 0.07918),
           (6, 0.06695), (7, 0.05799), (8, 0.05115), (9, 0.04576)
), digits AS (
    SELECT company_num,
           CAST(SUBSTR(CAST(CAST(net_amount AS INTEGER) AS TEXT), 1, 1) AS INTEGER) AS digit
    FROM purchase_invoice
    WHERE net_amount >= 1
), counts AS (
    SELECT company_num, digit, COUNT(*) AS observed_count
    FROM digits GROUP BY company_num, digit
), grid AS (
    SELECT DISTINCT d.company_num, e.digit, e.expected_share
    FROM digits d CROSS JOIN expected e
)
SELECT g.company_num, g.digit,
       COALESCE(c.observed_count, 0)                                       AS observed_count,
       COALESCE(c.observed_count, 0) * 1.0
         / SUM(COALESCE(c.observed_count, 0)) OVER (PARTITION BY g.company_num) AS observed_share,
       g.expected_share
FROM grid g
LEFT JOIN counts c USING (company_num, digit);

-- ---------------------------------------------------------------------------
CREATE VIEW v_company_risk_indicators AS
WITH latest AS (
    SELECT MAX(tax_year) AS y FROM filing
), per_company AS (
    SELECT
        fs.company_num,
        MAX(CASE WHEN fs.tax_year = l.y THEN fs.turnover END)                        AS latest_turnover,
        MAX(CASE WHEN fs.tax_year = l.y THEN fs.vat_ratio END)                       AS latest_vat_ratio,
        MAX(CASE WHEN fs.tax_year = l.y THEN fs.median_vat_ratio END)                AS latest_sector_median_vat_ratio,
        MAX(CASE WHEN fs.tax_year = l.y THEN fs.vat_pct_dev_from_sector END)         AS vat_dev_latest,
        AVG(CASE WHEN fs.tax_year >= l.y - 1 THEN fs.vat_pct_dev_from_sector END)    AS vat_dev_last2,
        AVG(CASE WHEN fs.tax_year <= l.y - 3 THEN fs.vat_ratio END)                  AS early_vat_ratio,
        MIN(fs.turnover_change_vs_sector)                                            AS worst_turnover_vs_sector,
        MIN(fs.ct_change_vs_sector)                                                  AS worst_ct_vs_sector
    FROM v_filing_vs_sector fs CROSS JOIN latest l
    GROUP BY fs.company_num
), worst_year AS (
    -- the year in which the biggest turnover drop (relative to sector) happened
    SELECT company_num, tax_year AS worst_turnover_year
    FROM (SELECT company_num, tax_year,
                 ROW_NUMBER() OVER (PARTITION BY company_num ORDER BY turnover_change_vs_sector) AS rn
          FROM v_filing_vs_sector WHERE turnover_change_vs_sector IS NOT NULL)
    WHERE rn = 1
), ind AS (
    SELECT
        c.company_num, c.company_name, c.sector_code, s.sector_name, c.county, c.company_reg_date,
        p.latest_turnover, p.latest_vat_ratio, p.latest_sector_median_vat_ratio,
        p.vat_dev_latest, p.vat_dev_last2,
        p.latest_vat_ratio / p.early_vat_ratio - 1 AS vat_ratio_shift_vs_own_history,
        p.worst_turnover_vs_sector, w.worst_turnover_year, p.worst_ct_vs_sector,
        lf.late_or_unfiled_count, lf.seriously_late_count, lf.not_filed_count, lf.max_days_late,
        b.n_invoices, b.chi_square AS benford_chi_square, b.p_value AS benford_p_value,
        b.mad AS benford_mad, b.conformity AS benford_conformity
    FROM company c
    JOIN sector s USING (sector_code)
    JOIN per_company p USING (company_num)
    LEFT JOIN worst_year w USING (company_num)
    JOIN v_late_filing_summary lf USING (company_num)
    LEFT JOIN benford_result b USING (company_num)
), pts AS (
    -- Each indicator scores 0..max points on a sliding scale, so a borderline
    -- case gets a few points rather than all-or-nothing.
    SELECT ind.*,
        25.0 * MAX(0, MIN(1, (-COALESCE(vat_dev_last2, 0) - 0.15) / 0.30))             AS pts_vat,
        20.0 * MAX(0, MIN(1, (-COALESCE(worst_turnover_vs_sector, 0) - 0.20) / 0.40))  AS pts_turnover,
        10.0 * MAX(0, MIN(1, (-COALESCE(worst_ct_vs_sector, 0) - 0.60) / 0.40))        AS pts_ct,
        20.0 * MAX(0, MIN(1, (late_or_unfiled_count - 1) / 3.0))                       AS pts_late,
        25.0 * MAX(0, MIN(1, (COALESCE(benford_chi_square, 0) - 20.09) / 40.0))        AS pts_benford
    FROM ind
)
SELECT pts.*,
    ROUND(pts_vat + pts_turnover + pts_ct + pts_late + pts_benford, 1) AS rule_risk_score,
    CASE WHEN pts_vat + pts_turnover + pts_ct + pts_late + pts_benford >= 20 THEN 'High'
         WHEN pts_vat + pts_turnover + pts_ct + pts_late + pts_benford >= 12 THEN 'Medium'
         ELSE 'Low' END                                                AS rule_risk_band
FROM pts;
