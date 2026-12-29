import { useState } from "react";
import {
  ArrowRight,
  ArrowUpDown,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChartSpline,
  SlidersHorizontal,
  Store,
  HardDrive,
  Wallet,
  TrendingDown,
  RotateCcw,
  X,
} from "lucide-react";
import {
  useApp,
  useApi,
  type Product,
  type Page,
  type Line,
  type Params,
  storage,
  stores,
  brands,
  nameOf,
  dateVN,
  shortDate,
  money,
  colorName,
} from "./data";
import { Card, Empty, Pick, Photo, Pending, useOpen } from "./ui";
import { Chart } from "./Chart";

function Highlight({ item: p }: { item: Product }) {
  const { data } = useApi<{ series: Line[] }>(
    "variants/" + p.offer_id + "/history",
    { date_to: p.business_date },
  );
  const open = useOpen();
  const points = data?.series[0].points || [];
  const valid = points.filter((d) => d.price != null);
  const estimatedCount = points.filter((d) => d.estimate != null).length;
  return (
    <>
      <div className="heroCopy">
        <div className="kicker">
          <TrendingDown size={17} />
          {p.label === "AT_HISTORICAL_LOW"
            ? "Chạm đáy lịch sử"
            : p.label === "ANOMALY_DROP"
              ? "Giảm bất thường"
              : "Giá nổi bật"}
          <span>•</span>
          {dateVN(p.business_date)}
        </div>
        <h1>
          {nameOf(p)} <span>{storage(p.storage)}</span>
        </h1>
        <p>
          <b>{money(p.valid_price, p.currency)}</b> tại {stores[p.source]}
        </p>
        <button className="primary" onClick={() => open(p)}>
          Xem chi tiết <ArrowRight size={17} />
        </button>
      </div>
      <div className="stage">
        <div />
        <Photo id={p.image_id} alt={nameOf(p)} />
      </div>
      <div className="heroChart">
        <div className="between">
          <b>
            <ChartSpline size={17} />
            Lịch sử giá
          </b>
          <span>{points.length || "…"} ngày</span>
        </div>
        {valid.length > 0 && data ? (
          <>
            <div className="heroValues">
              {money(Math.min(...valid.map((x) => x.price!)), p.currency)}{" "}
              <span>–</span>{" "}
              {money(Math.max(...valid.map((x) => x.price!)), p.currency)}
            </div>
            <Chart lines={data.series} mode="mini" />
            <div className="between dates">
              <span>{shortDate(points[0].day)}</span>
              {estimatedCount > 0 && <span>◇ {estimatedCount} ngày ước tính</span>}
              <span>{shortDate(points.at(-1)!.day)}</span>
            </div>
          </>
        ) : null}
      </div>
    </>
  );
}
function Hero() {
  const { day } = useApp();
  const { data, isLoading } = useApi<Page>("products", {
    business_date: day,
    availability: "in_stock",
    page_size: "100",
  });
  const [index, set] = useState(0);
  if (isLoading) return <div className="hero skeleton" />;
  if (!data?.items.length) return null;
  const featured = [...data.items].sort((a, b) => score(b) - score(a));
  function score(p: Product) {
    return (
      (p.label === "ANOMALY_DROP"
        ? 12
        : p.label === "AT_HISTORICAL_LOW"
          ? 6
          : 0) +
      (p.variant_candidate_id ? 3 : 0) +
      (p.n || 0) / 30
    );
  }
  const slides = featured
    .filter((p, i) => featured.findIndex((x) => x.brand === p.brand) === i)
    .slice(0, 4);
  return (
    <section className="hero">
      <Highlight item={slides[index] || slides[0]} />
      {slides.length > 1 && (
        <div className="dots">
          {slides.map((p, i) => (
            <button
              key={p.offer_id}
              aria-label={"Xem " + nameOf(p)}
              className={index === i ? "on" : ""}
              onClick={() => set(i)}
            />
          ))}
        </div>
      )}
    </section>
  );
}
function PriceFilter() {
  const { params: p, go, info } = useApp();
  const [show, toggle] = useState(false);
  const active = p.min_price || p.max_price;
  return (
    <div
      className="cost"
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) toggle(false);
      }}
    >
      <button
        className={"pick " + (active ? "picked" : "")}
        aria-expanded={show}
        onClick={() => toggle(!show)}
      >
        <Wallet size={16} />
        {active
          ? [p.min_price || "0", p.max_price || "…"].join(" – ")
          : "Khoảng giá"}
        <ChevronDown size={14} />
      </button>
      {show && (
        <form
          className="panel"
          onSubmit={(e) => {
            e.preventDefault();
            const data = new FormData(e.currentTarget);
            go({
              min_price: String(data.get("min")),
              max_price: String(data.get("max")),
              page: "",
            });
            toggle(false);
          }}
        >
          <b>Khoảng giá ({info.currency})</b>
          <div className="between">
            <input
              placeholder="Từ"
              defaultValue={p.min_price}
              name="min"
              min="0"
              step="any"
              type="number"
            />
            <input
              placeholder="Đến"
              defaultValue={p.max_price}
              name="max"
              min="0"
              step="any"
              type="number"
            />
          </div>
          <div className="between">
            <button
              type="button"
              onClick={() => {
                go({ min_price: "", max_price: "", page: "" });
                toggle(false);
              }}
            >
              Xóa giá
            </button>
            <button className="primary">Áp dụng</button>
          </div>
        </form>
      )}
    </div>
  );
}
const fields = [
  "q",
  "brand",
  "source",
  "storage",
  "ram",
  "color",
  "network",
  "availability",
  "min_price",
  "max_price",
  "page",
  "sort",
];
export default function Catalog() {
  const { info, day, params: p, market, go } = useApp();
  const filters = Object.fromEntries(
    fields.filter((k) => p[k]).map((k) => [k, p[k]]),
  );
  const { data, error } = useApi<Page>("products", {
    business_date: day,
    include_estimates: "true",
    ...filters,
  });
  const reset = () => go({ market, day }, true);
  const filter = (key: string, v: string) => go({ page: "", [key]: v });
  const [more, setMore] = useState(false);
  function dropdown(id: string, label: string, opts: Params) {
    return (
      <Pick
        key={id}
        label={label}
        options={{ "": label, ...opts }}
        value={p[id] || ""}
        onChange={(v) => filter(id, v)}
        icon={
          id === "source" ? (
            <Store size={16} />
          ) : id === "storage" ? (
            <HardDrive size={16} />
          ) : null
        }
      />
    );
  }
  const labels = (a: (number | string)[], fn: (k: string) => string) =>
    Object.fromEntries(a.map((v) => [v, fn(String(v))]));
  const page = Number(p.page || 1),
    total = Math.ceil((data?.total || 0) / 20);
  const dirty = Object.keys(filters).some((k) => !["page", "sort"].includes(k));
  return (
    <>
      {!dirty && page === 1 && <Hero key={market + day} />}
      <section className="tools">
        <div className="brands">
          {[
            "",
            ...Object.keys(brands).filter((b) => info.brand.includes(b)),
          ].map((b) => (
            <button
              key={b}
              onClick={() => filter("brand", b)}
              className={
                (b === (p.brand || "") ? "chosen " : "") + "brand " + b
              }
            >
              {brands[b] || "Tất cả"}
            </button>
          ))}
        </div>
        <div className={"filters " + (more ? "more" : "")}>
          <button
            className="pick mobile"
            aria-expanded={more}
            onClick={() => setMore(!more)}
          >
            <SlidersHorizontal size={16} />
            Bộ lọc
          </button>
          <PriceFilter />
          {dropdown(
            "source",
            "Cửa hàng",
            labels(info.source, (k) => stores[k]),
          )}
          {dropdown(
            "storage",
            "Dung lượng",
            labels(info.storage, (k) => storage(+k)),
          )}
          {dropdown(
            "ram",
            "RAM",
            labels(info.ram, (k) => k + " GB RAM"),
          )}
          {dropdown("color", "Màu sắc", labels(info.color, colorName))}
          {!!info.network.length &&
            dropdown(
              "network",
              "Mạng",
              labels(info.network, (k) => k),
            )}
          {dropdown("availability", "Tình trạng", {
            in_stock: "Còn hàng",
            out_of_stock: "Hết hàng",
            ...(market === "VN"
              ? { preorder: "Đặt trước", discontinued: "Ngừng bán" }
              : {}),
            range: "Khoảng giá",
            ...(market === "KR" ? { conditional: "Trả góp" } : {}),
            all: "Mọi trạng thái",
          })}
          {dirty && (
            <button onClick={reset} className="reset">
              <RotateCcw size={14} />
              Xóa lọc
            </button>
          )}
        </div>
      </section>
      <div className="catalogTitle between">
        <h2>
          {p.q ? (
            <button className="keyword" onClick={() => filter("q", "")}>
              {p.q}
              <X size={16} />
            </button>
          ) : (
            "Điện thoại"
          )}{" "}
          <small>{data && data.total + " kết quả"}</small>
        </h2>
        <Pick
          icon={<ArrowUpDown size={16} />}
          label="Sắp xếp"
          value={p.sort || ""}
          options={{
            "": "Nổi bật",
            price_asc: "Giá thấp đến cao",
            price_desc: "Giá cao đến thấp",
            change_asc: "Giảm nhiều nhất",
            change_desc: "Tăng nhiều nhất",
            name_asc: "Tên A – Z",
          }}
          onChange={(v) => filter("sort", v)}
        />
      </div>
      {!data ? (
        <Pending error={error} count={5} />
      ) : !data.total ? (
        <Empty reset={dirty ? reset : undefined}>
          {info.dates.includes(day)
            ? "Không có điện thoại phù hợp với bộ lọc."
            : "Không có dữ liệu ngày " +
              dateVN(day) +
              ". Vui lòng chọn ngày khác."}
        </Empty>
      ) : (
        <>
          {data.items.some((p) => p.estimate) && (
            <p className="estimateNote">
              Dấu ≈ chỉ giá ước tính. Xem chi tiết để kiểm tra ngày và giá gốc.
              Chưa có thông tin xác nhận tình trạng hàng trong ngày này cho các máy đó.
            </p>
          )}
          <div className="cards">
            {data.items.map((x) => (
              <Card key={x.local_product_id} p={x} />
            ))}
          </div>
          {total > 1 && (
            <div className="pagination">
              <button
                disabled={page === 1}
                aria-label="Trang trước"
                onClick={() => filter("page", String(page - 1))}
              >
                <ChevronLeft size={18} />
              </button>
              {Array.from({ length: total }, (_, i) => i + 1).map((i) => (
                <button
                  className={page === i ? "active" : ""}
                  key={i}
                  onClick={() => filter("page", String(i))}
                >
                  {i}
                </button>
              ))}
              <button
                disabled={page === total}
                aria-label="Trang sau"
                onClick={() => filter("page", String(page + 1))}
              >
                <ChevronRight size={18} />
              </button>
            </div>
          )}
        </>
      )}
    </>
  );
}
