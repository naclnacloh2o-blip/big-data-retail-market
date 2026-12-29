"""Integration tests on the supplied immutable Gold bundle, plus atomic publication failures."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import duckdb
import pytest
from fastapi.testclient import TestClient

from retail_lakehouse.serving import api, versions

ROOT = Path(os.getenv("GOLD_ROOT", versions.REPO / "Gold_Nhom9_Full48_20261229"))
DAY = "2026-12-14"
VN = "v_d6b3f0c293eecde628a69b10"
PID = "p_426320f91b13f21e61c14d6d"


@pytest.fixture(scope="module")
def bundle(tmp_path_factory):
    if not ROOT.exists():
        pytest.skip("Set GOLD_ROOT to run snapshot tests")
    state = tmp_path_factory.mktemp("versions")
    key = versions.publish(ROOT, store=state)

    def pin(version=None):
        return versions.pin(version, state)

    with patch.object(api, "pin", pin), TestClient(api.app) as client:
        yield client, state, key


@pytest.fixture
def client(bundle):
    return bundle[0]


@pytest.fixture
def db(bundle):
    with duckdb.connect(
        versions.pin(bundle[2], bundle[1])[1]["db"], read_only=True
    ) as conn:
        yield conn


def test_health_and_data(client, db):
    response = client.get("/api/meta")
    assert response.headers["X-Data-Version"] == response.json()["data_version"]
    assert response.json()["markets"]["VN"]["last_day"] == "2026-12-22"
    assert response.json()["markets"]["US"]["last_day"] == "2026-12-21"
    assert "2026-11-26" not in response.json()["markets"]["VN"]["dates"]
    assert client.get("/api/health").json()["daily_rows"] == 17100
    assert db.execute("select count(*) from observation_bindings").fetchone() == (
        18739,
    )
    assert db.execute(
        "select count(valid_price) from dashboard_prices where not is_imputed"
    ).fetchone() == (11289,)
    assert db.execute(
        "select count(*) from dashboard_ranges where not is_imputed"
    ).fetchone() == (449,)
    assert db.execute(
        "select count(*) from daily_price where price_rank is not null or comparison_eligible"
    ).fetchone() == (0,)
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_q01_matches_macro(client, db):
    pages = [
        client.get(f"/api/products?page={p}&page_size=60&sort=price_asc").json()
        for p in [1, 2]
    ]
    items = pages[0]["items"] + pages[1]["items"]
    assert len(items) == pages[0]["total"] == 114
    sql = db.execute(
        "select local_product_id,offer_id,from_price::double from products_on('2026-12-22','VN')"
    ).fetchall()
    assert sorted(
        (r["local_product_id"], r["offer_id"], r["valid_price"]) for r in items
    ) == sorted(sql)
    assert all(
        r["availability"] == "IN_STOCK" and r["currency"] == "VND" for r in items
    )
    assert [r["valid_price"] for r in items] == sorted(r["valid_price"] for r in items)
    assert client.get("/api/products?business_date=2026-11-26").json()["total"] == 0


def test_filter_and_unknown(client):
    result = client.get(
        "/api/products",
        params={
            "q": "iphone 17",
            "brand": "apple",
            "storage": 256,
            "source": "cellphones",
            "market": "VN",
            "network": "5G",
            "ram": 8,
            "color": "lavender",
            "business_date": DAY,
            "min_price": 28990000,
            "max_price": 28990000,
        },
    ).json()
    assert result["total"] == 1 and result["items"][0]["source"] == "cellphones"
    for arg in [
        "page_size=101",
        "market=XX",
        "page=0",
        "sort=drop",
        "min_price=3&max_price=1",
        "business_date=1999-01-01",
    ]:
        assert client.get("/api/products?" + arg).status_code == 422
    assert (
        client.get("/api/products", params={"q": "x' OR 1=1 --"}).json()["total"] == 0
    )
    assert client.get("/api/products/nope").status_code == 404
    assert client.get("/api/evidence/missing").status_code == 404
    assert client.get("/api/images/fake").status_code == 404
    assert client.get("/api/meta?version=..").status_code == 404
    assert client.get("/api/anomalies?window_days=32").status_code == 422


def test_q02_q03_evidence(client):
    data = client.get(f"/api/products/{PID}?business_date={DAY}").json()
    assert data["images"] and any(x["selection_id"] == VN for x in data["options"])
    assert (
        client.get("/api/images/" + data["images"][0])
        .headers["content-type"]
        .startswith("image/")
    )
    stores = client.get(f"/api/variants/{VN}/offers?business_date={DAY}").json()
    assert [
        (v["source"], v["valid_price"], v["preview_rank"]) for v in stores["items"]
    ] == [("hoangha", 27990000, 1), ("cellphones", 28990000, 2)]
    fpt = stores["unranked"][0]
    assert (fpt["source"], fpt["valid_price"], fpt["network"], fpt["preview_rank"]) == (
        "fptshop",
        28490000,
        None,
        None,
    )
    evidence = client.get("/api/evidence/" + fpt["observation_id"]).json()
    assert (
        len(evidence["raw_sha256"]) == 64
        and evidence["request_id"]
        and not evidence["raw_available"]
    )
    tied = client.get(f"/api/variants/{VN}/offers?business_date=2026-11-30").json()[
        "items"
    ]
    assert [x["preview_rank"] for x in tied] == [1, 1]
    no_day = client.get(f"/api/variants/{VN}/offers?business_date=2026-11-26").json()[
        "items"
    ]
    gaps = client.get(f"/api/products/{PID}?business_date=2026-11-26").json()["options"]
    assert gaps and all(
        o["observation_id"] is None and o["valid_price"] is None for o in gaps
    )
    assert all(
        r["availability"] == "NO_OBSERVATION" and r["valid_price"] is None
        for r in no_day
    )


def test_q04_related(client):
    items = client.get(f"/api/products/{PID}/related?business_date={DAY}").json()
    assert 0 < len(items) <= 4
    assert all(
        x["local_product_id"] != PID
        and x["currency"] == "VND"
        and x["market"] == "VN"
        and 27990000 * 0.8 <= x["valid_price"] <= 27990000 * 1.2
        for x in items
    )


def test_q05_q06_series(client, db):
    url = f"/api/variants/{VN}/"
    dates = "?date_from=2026-11-15&date_to=" + DAY
    history = client.get(url + "history" + dates).json()["series"]
    stats = client.get(url + "stats" + dates).json()["series"]
    assert len(history) == len(stats) == 2
    for line, metric in zip(history, stats):
        points = line["points"]
        assert len(points) == 30 and points[11]["day"] == "2026-11-26"
        assert points[11]["price"] is None and points[12]["delta_pct"] is None
        direct = db.execute(
            """select count(valid_price),min(valid_price),max(valid_price),round(avg(valid_price),2),
                    arg_max(valid_price,business_date) from dashboard_prices
                    where not is_imputed and offer_id=? and variant_candidate_id=? and business_date between '2026-11-15' and ?""",
            [line["offer_id"], VN, DAY],
        ).fetchone()
        assert [
            metric[k] for k in ("n", "minimum", "maximum", "average", "latest")
        ] == list(map(float, direct))
    assert (
        client.get(url + "stats?date_from=2026-12-14&date_to=2026-11-01").status_code
        == 422
    )
    empty = client.get(url + "stats?date_from=2026-11-26&date_to=2026-11-26").json()[
        "series"
    ]
    assert empty and all(
        x["reason"] == "NO_VALID_PRICE"
        and x["n"] == 0
        and x["latest"] is None
        and x["average"] is None
        for x in empty
    )


def test_currency_gap_ranges_and_conditions(client, db):
    key = db.execute(
        "select offer_id from daily_price where source_key='sku:SM-S741ULGAXAA' limit 1"
    ).fetchone()[0]
    series = client.get(
        f"/api/variants/{key}/history?market=US&date_from=2026-11-17&date_to=2026-11-19"
    ).json()["series"][0]
    assert series["currency"] == "USD"
    _, gap, last = series["points"]
    assert gap["observation_id"] is None and gap["price"] is None
    assert last["price"] == 499.99 and last["delta_pct"] is None
    assert client.get(f"/api/variants/{key}/history?market=VN").status_code == 404
    for market, ccy in [("US", "USD"), ("KR", "KRW")]:
        items = client.get(f"/api/products?market={market}&brand=apple").json()["items"]
        assert items and all(
            p["valid_price"] is None and p["aggregate_low"] > 0 and p["currency"] == ccy
            for p in items
        )
    for state, market in [("out_of_stock", "VN"), ("conditional", "KR")]:
        items = client.get(
            f"/api/products?availability={state}&market={market}"
        ).json()["items"]
        assert items and all(
            p["valid_price"] is None and p["preview_rank"] is None for p in items
        )


def test_anomalies(client, db):
    for w in [30, 45]:
        found = []
        for market in ["VN", "KR", "US"]:
            result = client.get(
                f"/api/anomalies?window_days={w}&market={market}"
            ).json()
            assert result["affected"] == len({x["offer_id"] for x in result["items"]})
            for x in result["items"]:
                assert (
                    x["vs_median_pct"] <= -10
                    and x["n"] >= 10
                    and x["valid_price"] < x["threshold"]
                )
                found.append(x["observation_id"])
        assert len(found) == 39
        assert sorted(found) == [
            r[0]
            for r in db.execute(
                """select observation_id from
           dashboard_prices join gold_price_stats s using(offer_id,business_date,currency)
           where s.window_days=? and s.label='ANOMALY_DROP' order by observation_id""",
                [w],
            ).fetchall()
        ]


def test_publish_and_rollback(bundle, tmp_path):
    client, store, key = bundle
    pointer = store / "current_version.json"
    before = pointer.read_bytes()
    with (
        patch.object(versions, "digest", return_value="bad"),
        pytest.raises(ValueError),
    ):
        versions.publish(ROOT, store=store)
    assert pointer.read_bytes() == before
    replace = os.replace

    def fail(src, dst):
        if dst == pointer:
            raise OSError("simulated interruption before pointer swap")
        replace(src, dst)

    with patch.object(versions.os, "replace", side_effect=fail), pytest.raises(OSError):
        versions.publish(ROOT, store=store)
    assert pointer.read_bytes() == before
    assert client.get("/api/health").json()["data_version"] == key
    # Same immutable snapshot under a second test version, no changes to the Gold source.
    (tmp_path / "runs/gold_local").mkdir(parents=True)
    import shutil

    shutil.copytree(ROOT / "runs/gold_images", tmp_path / "runs/gold_images")
    shutil.copytree(
        ROOT / "runs/gold_local" / versions.DEFAULT_VERSION,
        tmp_path / "runs/gold_local/test_v2",
    )
    with ThreadPoolExecutor(max_workers=4) as pool:
        pending = [pool.submit(client.get, "/api/products") for _ in range(16)]
        key2 = versions.publish(tmp_path, version="test_v2", store=store)
        for task in pending:
            r = task.result()
            assert r.json()["total"] == 114 and r.headers["X-Data-Version"] in [
                key,
                key2,
            ]
    assert json.loads(pointer.read_text())["data_version"] == key2
    assert client.get("/api/meta?version=" + key).json()["data_version"] == key
    versions.publish(ROOT, store=store)
    assert pointer.read_bytes() == before


def test_request_validation_and_unpublished_store(tmp_path):
    """Unit checks, independent of the external handoff."""
    from fastapi import HTTPException, Response
    from pydantic import ValidationError

    assert api.Filters().market == "VN"
    with pytest.raises(ValidationError):
        api.Filters(min_price=5, max_price=1)
    with pytest.raises(ValidationError):
        api.Filters(page_size=101)
    with patch.object(api, "pin", lambda version: versions.pin(version, tmp_path)):
        with pytest.raises(HTTPException) as missing:
            api.snapshot(Response())
        assert missing.value.status_code == 503
        with pytest.raises(HTTPException) as unknown:
            api.snapshot(Response(), "unknown")
        assert unknown.value.status_code == 404


def test_daily_selection_has_no_carry_forward():
    """Synthetic unit fixture for a missing day, never part of the published bundle."""
    from datetime import date

    from retail_lakehouse.serving.queries import mask_other_days

    when = date(2026, 11, 26)
    record = {
        "business_date": date(2026, 11, 25),
        "availability": "IN_STOCK",
        "valid_price": 100,
        "price_amount": 100,
        "preview_rank": 1,
        "observation_id": "test",
        "ram": None,
    }
    selected = dict(record, business_date=when)
    mask_other_days([record, selected], when)
    assert (
        record["business_date"] == when and record["availability"] == "NO_OBSERVATION"
    )
    assert all(
        record[key] is None
        for key in (
            "valid_price",
            "price_amount",
            "preview_rank",
            "observation_id",
            "ram",
        )
    )
    assert selected["valid_price"] == 100 and selected["observation_id"] == "test"


def test_iphone_against_daily_sql(client, db):
    rows = db.execute(
        """select source,observation_id,valid_price,network,preview_rank
        from daily_price where business_date=? and market='VN' and family='iphone-17'
        and storage=256 and color='lavender' and source in ('cellphones','hoangha','fptshop')
        and valid_price is not null""",
        [DAY],
    ).fetchall()
    data = client.get(f"/api/variants/{VN}/offers?business_date={DAY}").json()
    assert len(rows) == 3
    assert sorted(rows) == sorted(
        (
            item["source"],
            item["observation_id"],
            item["valid_price"],
            item["network"],
            item["preview_rank"],
        )
        for item in data["items"] + data["unranked"]
    )
    history = client.get(f"/api/variants/{VN}/history?source=hoangha").json()["series"]
    assert len(history) == 1 and history[0]["source"] == "hoangha"


def test_discontinued_keeps_evidence_without_a_price(client):
    day = "2026-12-22"
    listing = client.get("/api/products?availability=discontinued").json()
    assert listing["total"] > 0
    item = listing["items"][0]
    assert item["currency"] is None and item["valid_price"] is None
    point = client.get(
        f"/api/variants/{item['offer_id']}/history?date_from={day}&date_to={day}"
    ).json()["series"][0]["points"][0]
    assert point["availability"] == "DISCONTINUED"
    assert point["price"] is None and point["observation_id"] == item["observation_id"]


def test_interpolation_uses_both_neighbours_outside_selected_range(client):
    offer = "ce84bb9b2d46edb083ffc8d02563ee91"
    url = f"/api/variants/{offer}/history?market=US&date_from=2026-11-18&date_to=2026-11-18"
    points = client.get(url).json()["series"][0]["points"]
    assert len(points) == 1
    p = points[0]
    e = p["estimate"]
    assert (e["previous_price"], e["next_price"], e["price"]) == (
        549.99,
        499.99,
        524.99,
    )
    assert p["price"] is p["observation_id"] is p["delta_pct"] is None
    assert p["availability"] == "NO_OBSERVATION"
    for side, expected in [("previous", "2026-11-17"), ("next", "2026-11-19")]:
        evidence = client.get("/api/evidence/" + e[side + "_id"]).json()
        assert evidence["source_key"] == "sku:SM-S741ULGAXAA"
        assert evidence["business_date"] == expected
        assert (
            evidence["crawl_date"] != expected
        )  # US business day precedes the crawl partition


def test_estimates_do_not_rank_or_fill_other_fields(client):
    path = "/api/products?business_date=2026-11-26&include_estimates=true"
    assert client.get(path).json()["total"] == 137
    filtered = client.get(path + "&max_price=10000000&sort=price_desc").json()["items"]
    prices = [r["estimate"]["price"] for r in filtered]
    assert prices and max(prices) <= 10000000 and prices == sorted(prices, reverse=True)
    assert client.get(path + "&availability=in_stock").json()["total"] == 0
    data = client.get(f"/api/variants/{VN}/offers?business_date=2026-11-26").json()
    stores = {x["source"]: x for x in data["items"] + data["unranked"]}
    assert stores["hoangha"]["estimate"]["price"] == 27990000
    assert stores["fptshop"]["estimate"]["price"] == 27990000
    assert stores["fptshop"]["network"] is None
    assert stores["cellphones"]["estimate"] is None
    for record in stores.values():
        assert all(
            record[k] is None
            for k in (
                "valid_price",
                "price_amount",
                "observation_id",
                "preview_rank",
                "delta_pct",
                "observed_at_utc",
                "label",
            )
        )


def test_estimates_match_gold_and_link_to_observations(db):
    from retail_lakehouse.serving.queries import INTERPOLATED

    for market, prices, ranges in (("VN", 1258, 0), ("US", 617, 55), ("KR", 111, 5)):
        actual = db.execute(
            INTERPOLATED
            + """
            select offer_id,business_date,estimate.price,estimate.upper_price
            from catalog where estimate is not null order by 1,2""",
            [market],
        ).fetchall()
        direct = db.execute(
            """
            select offer_id,business_date,valid_price,null from dashboard_prices
            where is_imputed and valid_price is not null and market=?
            union all
            select offer_id,business_date,aggregate_low,aggregate_high from dashboard_ranges
            where is_imputed and market=? order by 1,2
            """,
            [market, market],
        ).fetchall()
        assert len(actual) == prices + ranges
        assert actual == direct
        assert db.execute(
            INTERPOLATED
            + """
            select count(*) from catalog c
            left join daily_price a on a.observation_id=c.estimate.previous_id
            left join daily_price b on b.observation_id=c.estimate.next_id
            where c.estimate is not null and (
                c.observation_id is not null or c.valid_price is not null
                or c.preview_rank is not null or c.delta_pct is not null
                or a.offer_id is distinct from c.offer_id
                or a.business_date >= c.business_date
                or a.business_date is distinct from c.estimate.previous_day
                or b.business_date is distinct from c.estimate.next_day
                or (c.estimate.next_id is not null and
                    (b.offer_id is distinct from c.offer_id or b.business_date <= c.business_date))
                or (c.estimate.next_id is null and c.estimate.price <> a.valid_price))""",
            [market],
        ).fetchone() == (0,)
