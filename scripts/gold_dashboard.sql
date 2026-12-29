-- Local preview. One price series per source key, seller and purchase condition.
CREATE TABLE gold_price_stats AS
WITH expanded AS (
  SELECT offer_id, business_date, currency, valid_price, state_conflict, quality_issue,
         ruleset_version, window_days,
         min(valid_price) OVER prior prior_all_time_min,
         min(business_date) FILTER (valid_price IS NOT NULL) OVER prior first_valid_date,
         count(valid_price) OVER w n,
         avg(valid_price) OVER w mean_price, stddev_samp(valid_price) OVER w stddev_price,
         min(valid_price) OVER w min_price, max(valid_price) OVER w max_price,
         quantile_cont(valid_price,0.25) OVER w q1, median(valid_price) OVER w median_price,
         quantile_cont(valid_price,0.75) OVER w q3
  FROM daily_price CROSS JOIN (VALUES (30),(45)) AS windows(window_days)
  WINDOW base AS (PARTITION BY offer_id,currency,window_days ORDER BY business_date),
         prior AS (base RANGE BETWEEN UNBOUNDED PRECEDING AND INTERVAL 1 DAY PRECEDING),
         w AS (base RANGE BETWEEN window_days * INTERVAL 1 DAY PRECEDING AND INTERVAL 1 DAY PRECEDING)
), flags AS (
  SELECT *, window_days-n missing_days, n/window_days coverage,
         100*(valid_price-median_price)/nullif(median_price,0) vs_median_pct,
         valid_price<=prior_all_time_min at_low,
         valid_price<q1-1.5*(q3-q1) below_iqr
  FROM expanded
)
SELECT *, CASE WHEN state_conflict OR quality_issue LIKE '%mismatch%' THEN 'SUSPECT_DATA'
               WHEN valid_price IS NULL THEN 'NOT_ELIGIBLE'
               WHEN n<10 OR median_price IS NULL THEN 'INSUFFICIENT_HISTORY'
               WHEN below_iqr AND vs_median_pct<=-10 THEN 'ANOMALY_DROP'
               WHEN at_low THEN 'AT_HISTORICAL_LOW'
               ELSE 'NORMAL' END AS label
FROM flags;

CREATE TABLE product_image AS
SELECT local_product_id, source, image_src, image_scope, local_path, sha256,
       arg_max(observation_id, observed_at_utc ORDER BY observation_id) observation_id
FROM observation_bindings LEFT JOIN image_cache ON image_cache.image_url=image_src AND status='OK' WHERE image_src IS NOT NULL AND local_product_id IS NOT NULL
  AND quality_issue IS NULL AND match_status!='CONFLICT'
GROUP BY ALL;

CREATE TABLE review_queue AS
SELECT observation_id,source,source_key,product_url,quality_issue,match_status,binding_reason
FROM observation_bindings WHERE quality_issue IS NOT NULL OR match_status!='CANDIDATE'
 OR (market='VN' AND variant_candidate_id IS NULL);

CREATE TABLE dashboard_prices AS
SELECT d.business_date,d.market,d.currency,d.local_product_id,d.variant_candidate_id,d.offer_id,
       d.source,d.seller_raw,d.brand,d.family,d.product_name_raw,d.network,d.ram,d.storage,d.color,
       d.availability,d.valid_price,d.preview_rank,d.delta_pct,d.image_src,d.image_scope,
       d.observation_id,d.product_url,d.raw_sha256,d.request_id,d.crawl_date,d.source_key,
       d.match_status,d.quality_issue,d.ts_utc,d.evidence_locator,i.local_path,
       concat('data/',d.source,'/',d.crawl_date,'/daily.sqlite3') source_sqlite_relpath,
       s.n,s.median_price,s.prior_all_time_min,s.label
FROM daily_price d JOIN gold_price_stats s USING(offer_id,business_date,currency)
LEFT JOIN image_cache i ON i.image_url=d.image_src AND i.status='OK'
WHERE s.window_days=30 AND d.series_kind='regular';

CREATE MACRO price_history(selected_offer, first_day, last_day) AS TABLE
SELECT t.dt::DATE AS day, d.* EXCLUDE(business_date)
FROM generate_series(first_day::DATE,last_day::DATE,INTERVAL 1 DAY) t(dt)
LEFT JOIN dashboard_prices d ON d.offer_id=selected_offer AND d.business_date=t.dt::DATE
ORDER BY day;

CREATE TABLE dashboard_ranges AS
SELECT business_date,source,market,currency,offer_id,product_name_raw,aggregate_low,aggregate_high,
       availability,product_url,observation_id,candidate_ids,i.local_path
FROM daily_price d LEFT JOIN image_cache i ON i.image_url=d.image_src AND i.status='OK'
WHERE series_kind='aggregate_range' AND NOT state_conflict AND quality_issue IS NULL
  AND aggregate_low>0 AND aggregate_high>=aggregate_low;

CREATE MACRO products_on(day_filter, market_filter) AS TABLE
SELECT local_product_id,brand,family,product_name_raw,market,currency,valid_price AS from_price,
       local_path,offer_id,variant_candidate_id,delta_pct,source
FROM dashboard_prices WHERE valid_price IS NOT NULL AND market=market_filter
 AND business_date=day_filter::DATE
QUALIFY row_number() OVER(PARTITION BY local_product_id,market,currency ORDER BY valid_price,offer_id)=1
ORDER BY from_price,local_product_id;
