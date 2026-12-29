"""PriceLens · API chỉ đọc cho bản Gold của Nhóm 9."""

from datetime import date
from pathlib import Path
from typing import Annotated, Literal

import duckdb
from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import queries as q
from .versions import REPO, digest, inside, pin

app = FastAPI(
    title="PriceLens · Nhóm 9",
    version="1.0",
    docs_url=None,
    redoc_url=None,
    description="Tra cứu Gold LOCAL_PREVIEW. Chỉ so sánh thử nghiệm, chưa có mapping VERIFIED.",
)
Market = Literal["VN", "US", "KR"]
Source = Literal[
    "cellphones",
    "hoangha",
    "fptshop",
    "tiki",
    "samsung_us",
    "samsung_kr",
    "apple_us",
    "apple_kr",
]


@app.get("/docs", include_in_schema=False)
def docs():
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="PriceLens · API",
        swagger_js_url="/swagger/swagger-ui-bundle.js",
        swagger_css_url="/swagger/swagger-ui.css",
        swagger_favicon_url="/lens.svg",
        swagger_ui_parameters={"validatorUrl": None},
    )


class Health(BaseModel):
    status: str
    data_version: str
    mode: str
    daily_rows: int


class MarketInfo(BaseModel):
    currency: str
    first_day: date
    last_day: date
    dates: list[date]
    source: list[str]
    brand: list[str]
    storage: list[int]
    ram: list[int]
    color: list[str]
    network: list[str]


class Metadata(BaseModel):
    data_version: str
    silver: str
    mode: str
    markets: dict[Market, MarketInfo]


class Evidence(BaseModel):
    model_config = ConfigDict(extra="allow")
    observation_id: str
    request_id: str
    source: str
    raw_sha256: str | None
    evidence_locator: str | None
    product_url: str
    crawl_date: date
    business_date: date | None
    data_version: str
    raw_available: bool


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    market: Market = "VN"
    business_date: date | None = None
    include_estimates: bool = Field(
        False, description="Hiện thêm giá ước tính cho ngày thiếu quan sát."
    )
    q: str = Field("", max_length=100)
    brand: str | None = Field(None, max_length=60)
    color: str | None = Field(None, max_length=80)
    ram: int | None = Field(None, ge=1, le=256)
    storage: int | None = Field(None, ge=1, le=16384)
    network: Literal["4G", "5G"] | None = None
    source: Source | None = None
    availability: Literal[
        "available",
        "in_stock",
        "out_of_stock",
        "discontinued",
        "all",
        "conditional",
        "preorder",
        "range",
    ] = "available"
    min_price: float | None = Field(None, ge=0, le=1e12)
    max_price: float | None = Field(None, ge=0, le=1e12)
    sort: Literal[
        "featured", "price_asc", "price_desc", "change_asc", "change_desc", "name_asc"
    ] = "featured"
    page: int = Field(1, ge=1, le=10000)
    page_size: int = Field(20, ge=1, le=100)
    version: str | None = None

    @model_validator(mode="after")
    def valid_bounds(self):
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("Giá tối đa phải từ giá tối thiểu trở lên.")
        return self


class Estimate(BaseModel):
    """Giá hoặc khoảng giá ước tính trong Gold và các quan sát dùng để tính."""

    price: float
    upper_price: float | None
    previous_price: float
    next_price: float | None
    previous_high: float | None
    next_high: float | None
    previous_day: date
    next_day: date | None
    previous_id: str
    next_id: str | None


class Record(BaseModel):
    model_config = ConfigDict(extra="allow")
    local_product_id: str
    variant_candidate_id: str | None
    selection_id: str
    offer_id: str
    source: str
    product_url: str
    series_kind: str
    source_key: str | None
    seller_raw: str | None
    observed_at_utc: str | None
    quality_issue: str | None
    color_raw: str | None
    product_name_raw: str
    business_date: date
    currency: str | None
    market: Market
    availability: str
    valid_price: float | None
    estimate: Estimate | None = None
    image_id: str | None
    brand: str | None
    family: str | None
    network: str | None
    storage: int | None
    ram: int | None
    color: str | None
    delta_pct: float | None
    aggregate_low: float | None
    aggregate_high: float | None
    observation_id: str | None
    preview_rank: int | None
    label: str | None


class Page(BaseModel):
    total: int
    page: int
    business_date: date
    items: list[Record]


class Detail(BaseModel):
    options: list[Record]
    images: list[str]


class Offers(BaseModel):
    items: list[Record]
    unranked: list[Record]


class Point(BaseModel):
    day: date
    price: float | None
    estimate: Estimate | None
    observation_id: str | None
    availability: str
    quality_issue: str | None
    median_price: float | None
    threshold: float | None
    n: int | None
    aggregate_low: float | None
    aggregate_high: float | None
    delta_pct: float | None


class Series(BaseModel):
    source: str
    currency: str | None
    offer_id: str


class Summary(Series):
    n: int
    minimum: float | None
    maximum: float | None
    average: float | None
    latest: float | None
    first_day: date | None
    last_day: date | None
    reason: str | None


class History(Series):
    points: list[Point]


class Period(BaseModel):
    date_from: date
    date_to: date


class Timeline(Period):
    series: list[History]


class Statistics(Period):
    series: list[Summary]


class Signal(Record):
    q1: float
    q3: float
    threshold: float
    median_price: float
    prior_all_time_min: float
    n: int
    vs_median_pct: float
    window_days: int


class Signals(Period):
    total: int
    affected: int
    items: list[Signal]


def snapshot(response: Response, version: str | None = None):
    try:
        key, marker = pin(version)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404 if version else 503, "Phiên bản chưa được công bố.")
    response.headers["X-Data-Version"] = key
    response.headers["Cache-Control"] = "no-store"
    return key, marker


Snap = Annotated[tuple, Depends(snapshot)]


def connection(snap: Snap):
    with duckdb.connect(snap[1]["db"], read_only=True) as c:
        yield c


Conn = Annotated[duckdb.DuckDBPyConnection, Depends(connection)]


@app.get("/api/health")
def health(c: Conn, snap: Snap) -> Health:
    return {
        "status": "ok",
        "data_version": snap[0],
        "mode": "LOCAL_PREVIEW",
        "daily_rows": c.execute("select count(*) from daily_price").fetchone()[0],
    }


@app.get("/api/meta")
def meta(c: Conn, snap: Snap) -> Metadata:
    markets = {}
    for m in ("VN", "US", "KR"):
        fields = ("source", "brand", "storage", "ram", "color", "network")
        sql = ",".join(
            f"list(distinct {k} order by {k}) filter(where {k} is not null) as {k}"
            for k in fields
        )
        choices = q.rows(
            c, q.BASE + f"select min(currency) as currency,{sql} from catalog", [m]
        )[0]
        markets[m] = q.calendar(c, m) | {k: v or [] for k, v in choices.items()}
    return {
        "data_version": snap[0],
        "silver": snap[1]["silver"],
        "mode": "LOCAL_PREVIEW",
        "markets": markets,
    }


@app.get("/api/products", summary="Q-01 · Danh sách giá theo ngày")
def products(c: Conn, filters: Annotated[Filters, Query()]) -> Page:
    return q.cards(c, filters)


@app.get("/api/products/{id}", summary="Q-02 · Tổ hợp đã quan sát")
def detail(
    id: str, c: Conn, market: Market = "VN", business_date: date | None = None
) -> Detail:
    return q.product(c, market, id, q.day(c, market, business_date))


@app.get("/api/products/{id}/related", summary="Q-04 · Máy cùng phân khúc ±20%")
def related(
    id: str,
    c: Conn,
    market: Market = "VN",
    business_date: date | None = None,
    limit: int = Query(4, ge=1, le=4),
) -> list[Record]:
    return q.cards(c, Filters(market=market, business_date=business_date), id)[:limit]


@app.get(
    "/api/variants/{id}/offers",
    summary="Q-03 · Chào bán theo variant_candidate_id hoặc offer_id",
)
def offers(
    id: str, c: Conn, market: Market = "VN", business_date: date | None = None
) -> Offers:
    return q.offers(c, market, id, q.day(c, market, business_date))


def history_params(
    id: str,
    c: Conn,
    market: Market = "VN",
    date_from: date | None = None,
    date_to: date | None = None,
    window_days: int = Query(30, ge=30, le=45),
    source: Annotated[list[Source] | None, Query()] = None,
):
    if window_days not in (30, 45):
        raise HTTPException(422, "Chọn 30 hoặc 45 ngày.")
    return (
        c,
        market,
        id,
        *q.interval(c, market, date_from, date_to),
        window_days,
        source,
    )


@app.get("/api/variants/{id}/history", summary="Q-05 · Lịch sử theo ngày lịch")
def history(params: Annotated[tuple, Depends(history_params)]) -> Timeline:
    return q.series(*params)


@app.get("/api/variants/{id}/stats", summary="Q-06 · Thống kê trong kỳ")
def stats(params: Annotated[tuple, Depends(history_params)]) -> Statistics:
    return q.series(*params, summary=True)


@app.get("/api/anomalies", summary="Tín hiệu giảm bất thường so với kỳ trước D")
def anomalies(
    c: Conn,
    market: Market = "VN",
    date_from: date | None = None,
    date_to: date | None = None,
    window_days: int = 30,
    source: Source | None = None,
    brand: str | None = Query(None, max_length=60),
) -> Signals:
    if window_days not in (30, 45):
        raise HTTPException(422, "Chọn 30 hoặc 45 ngày.")
    start, end = q.interval(c, market, date_from, date_to, full=True)
    items = q.signals(c, market, start, end, window_days, source, brand)
    return {
        "items": items,
        "total": len(items),
        "affected": len({r["offer_id"] for r in items}),
        "date_from": start,
        "date_to": end,
    }


@app.get("/api/evidence/{observation_id}")
def evidence(observation_id: str, c: Conn, snap: Snap) -> Evidence:
    row = q.first(
        q.rows(
            c,
            """SELECT observation_id,request_id,raw_sha256,evidence_locator,
         source,source_key,product_url,observed_at_utc,crawl_date,parser_version,market,price_raw,
         currency,availability,quality_issue,match_status,binding_reason,spec_locators_json,business_date
         FROM observation_bindings
         LEFT JOIN (SELECT observation_id,business_date FROM daily_price) USING(observation_id)
         WHERE observation_id=?""",
            [observation_id],
        )
    )
    return row | {"data_version": snap[0], "raw_available": False}


@app.get("/api/images/{sha}", include_in_schema=False)
def image(sha: str, snap: Snap):
    meta = snap[1]
    try:
        root = Path(meta["root"])
        path = inside(root, meta["images"][sha])
        if (
            not path.is_relative_to(root / "runs/gold_images/files")
            or digest(path) != sha
        ):
            raise ValueError
    except (KeyError, ValueError):
        raise HTTPException(404, "Không tìm thấy ảnh đã xác minh.")
    return FileResponse(
        path,
        headers={
            "Cache-Control": "public,max-age=31536000,immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )


dist = REPO / "apps/dashboard/dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="PriceLens")
