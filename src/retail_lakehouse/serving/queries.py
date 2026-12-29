"""Read models for the LOCAL_PREVIEW snapshot. Only internal SQL fragments are interpolated."""

from datetime import timedelta

from fastapi import HTTPException


def rows(conn, sql, args=()):
    result = conn.execute(sql, args)
    columns = [d[0] for d in result.description]
    return [dict(zip(columns, r)) for r in result.fetchall()]


def first(records):
    if not records:
        raise HTTPException(404, "Không có dữ liệu khớp trong thị trường này.")
    return records[0]


def calendar(conn, market):
    return first(
        rows(
            conn,
            """select min(business_date) as first_day,max(business_date) last_day,
        list(distinct business_date order by business_date) dates from daily_price where market=?""",
            [market],
        )
    )


def day(conn, market, requested):
    times = calendar(conn, market)
    when = requested or times["last_day"]
    if not times["first_day"] <= when <= times["last_day"]:
        raise HTTPException(422, "Ngày nằm ngoài khoảng dữ liệu của thị trường.")
    return when


def interval(conn, market, start, end, full=False):
    times = calendar(conn, market)
    end = end or times["last_day"]
    start = start or (
        times["first_day"]
        if full
        else max(times["first_day"], end - timedelta(days=29))
    )
    if (
        not times["first_day"] <= start <= end <= times["last_day"]
        or (end - start).days >= 366
    ):
        raise HTTPException(422, "Khoảng ngày không hợp lệ hoặc dài hơn 366 ngày.")
    return start, end


OBSERVED = """
WITH observed AS (
 SELECT d.local_product_id, d.variant_candidate_id, d.offer_id, d.business_date,
        d.market,d.currency,d.brand,d.family,d.product_name_raw,d.network,d.ram,d.storage,
        d.color,d.color_raw,d.source,d.seller_raw,d.source_key,d.series_kind,d.offer_kind,
        d.availability,p.valid_price,d.price_amount,r.aggregate_low,r.aggregate_high,
        d.preview_rank,p.delta_pct,p.label,p.n,p.median_price,p.prior_all_time_min,
        d.observation_id,d.product_url,d.observed_at_utc,d.quality_issue,d.match_status,
        i.sha256 image_id, coalesce(d.variant_candidate_id,d.offer_id) selection_id
 FROM daily_price d LEFT JOIN dashboard_prices p USING(observation_id)
 LEFT JOIN dashboard_ranges r USING(observation_id)
 LEFT JOIN image_cache i ON d.image_src=i.image_url AND i.status='OK'
 WHERE d.market=? AND (d.series_kind IN ('regular','carrier_installment') OR r.offer_id IS NOT NULL)
)
"""
BASE = OBSERVED + ", catalog AS (SELECT *, NULL AS estimate FROM observed)\n"

# Gold provides the estimates. Find the real observations behind them across
# the full time series, including multi-day gaps and one-sided estimates.
INTERPOLATED = (
    OBSERVED
    + """
, prices AS (
 SELECT offer_id,business_date,observation_id,is_imputed,valid_price AS amount,
        NULL AS upper_price FROM dashboard_prices WHERE valid_price IS NOT NULL
 UNION ALL
 SELECT offer_id,business_date,observation_id,is_imputed,aggregate_low,aggregate_high
 FROM dashboard_ranges
), neighbors AS (
 SELECT *, last_value(observation_id IGNORE NULLS) OVER (
             PARTITION BY offer_id ORDER BY business_date
             ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prev_id,
           first_value(observation_id IGNORE NULLS) OVER (
             PARTITION BY offer_id ORDER BY business_date
             ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS next_id
 FROM prices
 QUALIFY is_imputed
), catalog AS (
 SELECT *, NULL AS estimate FROM observed
 UNION ALL
 SELECT a.* REPLACE (
    g.business_date AS business_date, 'NO_OBSERVATION' AS availability,
    NULL AS valid_price, NULL AS price_amount, NULL AS observation_id,
    NULL AS aggregate_low, NULL AS aggregate_high,
    NULL AS observed_at_utc, NULL AS quality_issue, NULL AS preview_rank,
    NULL AS delta_pct, NULL AS label, NULL AS n, NULL AS median_price,
    NULL AS prior_all_time_min
 ), struct_pack(
    price := g.amount, upper_price := g.upper_price,
    previous_price := coalesce(a.valid_price,a.aggregate_low),
    next_price := coalesce(b.valid_price,b.aggregate_low),
    previous_high := a.aggregate_high, next_high := b.aggregate_high,
    previous_day := a.business_date, next_day := b.business_date,
    previous_id := g.prev_id, next_id := g.next_id
 ) AS estimate
 FROM neighbors g JOIN observed a ON a.observation_id=g.prev_id
 LEFT JOIN observed b ON b.observation_id=g.next_id
)
"""
)
SORT = {
    "price_asc": "display_price ASC NULLS LAST",
    "price_desc": "display_price DESC NULLS LAST",
    "change_asc": "delta_pct ASC NULLS LAST",
    "change_desc": "delta_pct DESC NULLS LAST",
    "name_asc": "product_name_raw",
    # Round-robin so a brand with many unlinked storage options doesn't fill the first page.
    "featured": """row_number() over(partition by brand order by
       (variant_candidate_id is not null) desc, valid_price desc nulls last,local_product_id),
       (variant_candidate_id is not null) desc,valid_price desc nulls last""",
}


def cards(conn, params, related=None):
    market = params.market
    when = day(conn, market, params.business_date)
    args = [market, when]
    # Category pages and mismatched links can point to accessories rather than phones.
    conditions = [
        "business_date=?",
        "family is not null",
        "not contains(coalesce(quality_issue,''),'offer_url_mismatch')",
    ]
    for field in ("brand", "source", "storage", "ram", "network", "color"):
        value = getattr(params, field)
        if value is not None:
            conditions.append(f"{field}=?")
            args.append(value)
    for term in params.q.lower().split():
        conditions.append("""contains(strip_accents(lower(concat_ws(' ',brand,family,
          product_name_raw,color_raw,storage,network))),strip_accents(?))""")
        args.append(term)
    conditions.append(
        {
            "available": "(valid_price IS NOT NULL OR estimate IS NOT NULL OR (aggregate_low IS NOT NULL AND availability!='OUT_OF_STOCK'))",
            "in_stock": "valid_price IS NOT NULL",
            "discontinued": "availability='DISCONTINUED'",
            "out_of_stock": "availability='OUT_OF_STOCK'",
            "preorder": "availability='PREORDER'",
            "conditional": "series_kind='carrier_installment'",
            "range": "series_kind='aggregate_range'",
            "all": "true",
        }[params.availability]
    )
    display = (
        "coalesce(valid_price,estimate.price)"
        if params.include_estimates
        else "valid_price"
    )
    sql = (
        (INTERPOLATED if params.include_estimates else BASE)
        + f""", cards AS (
      SELECT * FROM catalog WHERE {" AND ".join(conditions)}
      QUALIFY row_number() OVER(PARTITION BY local_product_id,market,currency
         ORDER BY {display} NULLS LAST, estimate IS NOT NULL, offer_id)=1)
    """
    )
    if related:
        return rows(
            conn,
            sql
            + """SELECT b.* FROM cards a JOIN cards b ON a.currency=b.currency
           AND a.local_product_id<>b.local_product_id
           AND b.valid_price BETWEEN a.valid_price*0.8 AND a.valid_price*1.2
           WHERE a.local_product_id=? ORDER BY (a.brand=b.brand) DESC,abs(a.valid_price-b.valid_price),
           b.product_name_raw,b.local_product_id LIMIT 4""",
            args + [related],
        )
    sql += f", priced AS (SELECT *, {display} AS display_price FROM cards) SELECT * EXCLUDE(display_price) FROM priced WHERE true"
    for v, op in [(params.min_price, ">="), (params.max_price, "<=")]:
        if v is not None:
            sql += f" AND display_price {op} ?"
            args.append(v)
    sql += f" ORDER BY {SORT[params.sort]}, product_name_raw, local_product_id"
    results = rows(conn, sql, args)
    offset = (params.page - 1) * params.page_size
    return {
        "total": len(results),
        "page": params.page,
        "business_date": when,
        "items": results[offset : offset + params.page_size],
    }


def mask_other_days(records, when):
    """Keep the configuration, never borrow the price or observation from another day."""
    for item in records:
        if item["business_date"] != when:
            for k in (
                "valid_price",
                "estimate",
                "price_amount",
                "preview_rank",
                "delta_pct",
                "label",
                "observation_id",
                "observed_at_utc",
                "aggregate_low",
                "aggregate_high",
                "quality_issue",
                "n",
                "median_price",
                "prior_all_time_min",
            ):
                item[k] = None
            item.update(availability="NO_OBSERVATION", business_date=when)


def product(conn, market, pid, when):
    # Keep only observed combinations. An offer may have a candidate on some dates only.
    options = rows(
        conn,
        INTERPOLATED
        + """, per_offer as (
        SELECT * FROM catalog WHERE local_product_id=?
        QUALIFY row_number() OVER (PARTITION BY offer_id
           ORDER BY (business_date<=?) DESC,business_date DESC)=1)
        SELECT * FROM per_offer
        QUALIFY row_number() OVER (PARTITION BY selection_id
           ORDER BY (business_date=?) DESC, business_date DESC,coalesce(valid_price,estimate.price) NULLS LAST,estimate IS NOT NULL,offer_id)=1
        ORDER BY (business_date=?) DESC,coalesce(valid_price,estimate.price) NULLS LAST,storage,color,offer_id""",
        [market, pid, when, when, when],
    )
    first(options)
    mask_other_days(options, when)
    images = rows(
        conn,
        """select distinct sha256 from product_image
        where local_product_id=? and sha256 is not null order by sha256""",
        [pid],
    )
    return {"options": options, "images": [r["sha256"] for r in images]}


def offers(conn, market, key, when):
    result = rows(
        conn,
        INTERPOLATED
        + """SELECT * FROM catalog WHERE
       (selection_id=? OR offer_id=?)
       QUALIFY row_number() OVER(PARTITION BY offer_id ORDER BY (business_date=?) DESC,business_date DESC)=1
       ORDER BY (business_date=?) DESC,coalesce(valid_price,estimate.price) NULLS LAST,estimate IS NOT NULL,source,offer_id""",
        [market, key, key, when, when],
    )
    selected = first(result)
    mask_other_days(result, when)
    # Other incomplete records can be inspected separately. Never assign them to this candidate.
    separate = []
    if selected["variant_candidate_id"] and selected["family"] and selected["color"]:
        separate = rows(
            conn,
            INTERPOLATED
            + """select * from catalog where business_date=? and brand=? and family=?
             and storage=? and color=? and variant_candidate_id is null
             and (valid_price is not null or estimate is not null)
             and network is null and (ram is null or ram=?) order by source,offer_id""",
            [
                market,
                when,
                selected["brand"],
                selected["family"],
                selected["storage"],
                selected["color"],
                selected["ram"],
            ],
        )
    return {"items": result, "unranked": separate}


def series(conn, market, key, start, end, window, sources, summary=False):
    # Resume an individual offer by its own key. Never backfill a candidate from a NULL binding.
    # Publication checks at most one known currency per offer. A status-only day
    # (e.g. DISCONTINUED) has no currency or price, but still has evidence.
    ids = rows(
        conn,
        BASE
        + """select offer_id,source,max(currency) as currency from catalog
             where selection_id=? or offer_id=? group by offer_id,source order by source,offer_id""",
        [market, key, key],
    )
    first(ids)
    result = []
    for item in ids:
        if sources and item["source"] not in sources:
            continue
        agg = """select count(price) n,min(day) filter(where price is not null) first_day,
           max(day) filter(where price is not null) last_day,arg_max(price,day) latest,
           min(price) minimum,max(price) maximum,round(avg(price),2) average,
           case when count(price)=0 then 'NO_VALID_PRICE' end as reason from points"""
        sql = (
            (BASE if summary else INTERPOLATED)
            + """, points as (
        SELECT t.dt::date as day,d.valid_price price,d.estimate,d.observation_id,d.quality_issue,d.delta_pct,
            coalesce(d.availability,'NO_OBSERVATION') availability,d.aggregate_low,d.aggregate_high,
            s.median_price,s.q1-1.5*(s.q3-s.q1) threshold,s.n
        FROM generate_series(?::date,?::date,interval 1 day) t(dt)
        LEFT JOIN catalog d ON d.business_date=t.dt AND d.offer_id=? AND (d.selection_id=? OR d.offer_id=?)
        LEFT JOIN gold_price_stats s ON d.business_date=s.business_date AND s.offer_id=d.offer_id
              AND s.currency=d.currency AND s.window_days=?)
        """
            + (agg if summary else "select * from points order by day")
        )
        values = rows(
            conn, sql, [market, start, end, item["offer_id"], key, key, window]
        )
        result.append(item | (values[0] if summary else {"points": values}))
    return {"date_from": start, "date_to": end, "series": result}


def signals(conn, market, start, end, window, source, brand):
    sql = (
        BASE
        + """select d.*,s.q1,s.q3,s.q1-1.5*(s.q3-s.q1) threshold,s.vs_median_pct,
          s.window_days,s.first_valid_date,s.n as sample_count,s.median_price as baseline
        from catalog d join gold_price_stats s using(offer_id,business_date,currency)
        where s.window_days=? and s.label='ANOMALY_DROP' and business_date between ? and ?"""
    )
    args = [market, window, start, end]
    if source:
        sql += " and d.source=?"
        args.append(source)
    if brand:
        sql += " and d.brand=?"
        args.append(brand)
    found = rows(
        conn, sql + " order by s.vs_median_pct, business_date desc,offer_id", args
    )
    for row in found:
        row.update(
            n=row.pop("sample_count"),
            median_price=row.pop("baseline"),
            label="ANOMALY_DROP",
        )
    return found
