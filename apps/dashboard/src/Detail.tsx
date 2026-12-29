import { useState } from "react";
import {
  ArrowLeft,
  ScanSearch,
  ExternalLink,
  Info,
  ChartNoAxesCombined,
  ChevronDown,
} from "lucide-react";
import {
  type Product,
  type Estimate,
  type Line,
  type Stat,
  useApp,
  useApi,
  nameOf,
  storage,
  colorName,
  money,
  priceSpan,
  dateVN,
  shortDate,
  shift,
  stores,
  status,
} from "./data";
import { Chart } from "./Chart";
import { Pending, Photo, Price, Card, DateField, Empty } from "./ui";

function EstimateBasis({
  estimate,
  currency,
}: {
  estimate: Estimate;
  currency: string | null;
}) {
  const { inspect } = useApp();
  return (
    <div className="estimateBasis">
      <span>{estimate.next_id ? "Hai giá dùng để tính trung bình" : "Giá gần nhất trước đó"}</span>
      <button onClick={() => inspect(estimate.previous_id)}>
        {shortDate(estimate.previous_day)} · {priceSpan(estimate.previous_price, estimate.previous_high, currency)}{" "}
        <ScanSearch size={14} />
      </button>
      {estimate.next_id && estimate.next_day && (
        <button onClick={() => inspect(estimate.next_id!)}>
          {shortDate(estimate.next_day)} · {priceSpan(estimate.next_price, estimate.next_high, currency)}{" "}
          <ScanSearch size={14} />
        </button>
      )}
    </div>
  );
}

function StoreRow({
  item: p,
  separate = false,
}: {
  item: Product;
  separate?: boolean;
}) {
  const { inspect, go } = useApp();
  return (
    <div className={"storeRow " + (separate ? "separate" : "")}>
      <div>
        <b>{stores[p.source]}</b>
        {p.source === "tiki" && (
          <small>{p.seller_raw || "Chưa rõ người bán"}</small>
        )}
        {p.observed_at_utc && (
          <small>
            {new Date(p.observed_at_utc).toLocaleTimeString("vi-VN", {
              timeZone: "UTC",
              hour: "2-digit",
              minute: "2-digit",
            })}{" "}
            UTC
          </small>
        )}
      </div>
      <div className="rowStatus">
        {p.estimate
          ? "Ước tính"
          : p.aggregate_low !== null
            ? "Khoảng giá"
            : status[p.availability]}
        {p.estimate && <small>Thiếu quan sát</small>}
        {p.preview_rank != null && !separate && (
          <small>Hạng thử nghiệm {p.preview_rank}</small>
        )}
        {separate && <small>Chưa xác minh mạng</small>}
        {p.quality_issue && (
          <small title={p.quality_issue}>Dữ liệu cần kiểm tra</small>
        )}
      </div>
      <div>
        <strong>
          <Price p={p} />
        </strong>
        {separate && (
          <button
            onClick={() =>
              go({ product: p.local_product_id, variant: p.offer_id })
            }
          >
            Xem riêng
          </button>
        )}
      </div>
      <div>
        {p.observation_id && (
          <button
            aria-label={"Bằng chứng " + stores[p.source]}
            title="Truy vết"
            onClick={() => inspect(p.observation_id!)}
          >
            <ScanSearch size={19} />
          </button>
        )}
        {/^https?:\/\//.test(p.product_url) && (
          <a
            aria-label={"Mở " + stores[p.source]}
            href={p.product_url}
            title="Trang bán gốc"
            target="_blank"
            rel="noreferrer"
          >
            <ExternalLink size={17} />
          </a>
        )}
      </div>
      {p.estimate && (
        <EstimateBasis
          estimate={p.estimate}
          currency={p.currency}
        />
      )}
    </div>
  );
}
function Timeline({ selection, range }: { selection: string; range: boolean }) {
  const { day, info, inspect } = useApp();
  const [period, choose] = useState("30");
  const [estimates, setEstimates] = useState(true);
  const [custom, set] = useState([info.first_day, day]);
  const from =
    period === "custom"
      ? custom[0]
      : period === "all"
        ? info.first_day
        : [shift(day, 1 - Number(period)), info.first_day].sort().at(-1)!;
  const args = {
    date_from: from,
    date_to: period === "custom" ? custom[1] : day,
  };
  const history = useApi<{ series: Line[] }>(
    "variants/" + selection + "/history",
    args,
  );
  const stats = useApi<{ series: Stat[] }>(
    "variants/" + selection + "/stats",
    args,
  );
  const lines = history.data?.series;
  const estimatedCount =
    lines?.reduce(
      (count, l) => count + l.points.filter((p) => p.estimate).length,
      0,
    ) ?? 0;
  const any = lines?.some((l) =>
    l.points.some((p) => p.price !== null || p.aggregate_low !== null),
  );
  return (
    <section className="panel section timeline" id="history">
      <div className="between">
        <h2>
          <ChartNoAxesCombined />
          {range ? "Lịch sử khoảng giá" : "Lịch sử giá"}
        </h2>
        <div className="seg">
          {Object.entries({
            "7": "7 ngày",
            "30": "30 ngày",
            all: "Toàn kỳ",
            custom: "Tùy chọn",
          }).map(([k, v]) => (
            <button
              key={k}
              className={period === k ? "active" : ""}
              onClick={() => choose(k)}
            >
              {v}
            </button>
          ))}
        </div>
      </div>
      {period === "custom" && (
        <div className="custom">
          <DateField
            label="Từ ngày"
            value={custom[0]}
            min={info.first_day}
            max={custom[1]}
            onChange={(v) => set([v, custom[1]])}
          />
          –
          <DateField
            label="Đến ngày"
            value={custom[1]}
            min={custom[0]}
            max={info.last_day}
            onChange={(v) => set([custom[0], v])}
          />
        </div>
      )}
      <p className="dim">
        {dateVN(args.date_from)} – {dateVN(args.date_to)} · {info.currency} ·
        Bấm điểm giá đã quan sát để truy vết.
      </p>
      {estimatedCount > 0 && (
        <div className="estimateNote">
          <label>
            <input
              type="checkbox"
              checked={estimates}
              onChange={(e) => setEstimates(e.target.checked)}
            />
            Hiện {estimatedCount} điểm ước tính
          </label>
          <span>
            ◇ là giá ước tính của Gold. Bảng thống kê
            chỉ tính giá đã quan sát.
          </span>
        </div>
      )}
      {!lines ? (
        <Pending error={history.error} />
      ) : any || (estimates && estimatedCount > 0) ? (
        <Chart lines={lines} estimates={estimates} />
      ) : (
        <Empty>Không có giá hợp lệ trong khoảng này.</Empty>
      )}
      {!range && stats.data && (
        <div className="tableWrap">
          <table>
            <thead>
              <tr>
                {[
                  "Cửa hàng",
                  "Gần nhất",
                  "Thấp nhất",
                  "Cao nhất",
                  "Trung bình",
                  "Số ngày",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {stats.data.series.map((s) => (
                <tr key={s.offer_id}>
                  <td>{stores[s.source]}</td>
                  <td data-label="Gần nhất">
                    {money(s.latest, s.currency)}
                    <small>{s.last_day && dateVN(s.last_day)}</small>
                  </td>
                  <td data-label="Thấp nhất">{money(s.minimum, s.currency)}</td>
                  <td data-label="Cao nhất">{money(s.maximum, s.currency)}</td>
                  <td data-label="Trung bình">
                    {money(s.average, s.currency)}
                  </td>
                  <td data-label="Số ngày">{s.n}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {stats.error && <Pending error={stats.error} />}
      {lines && (
        <details>
          <summary>
            Quan sát theo ngày <ChevronDown size={16} />
          </summary>
          {lines.map((l) => (
            <div key={l.offer_id}>
              <h3>{stores[l.source]}</h3>
              {l.points.map((p) =>
                estimates && p.estimate ? (
                  <div className="auditEstimate" key={p.day}>
                    <div className="audit">
                      <span>{dateVN(p.day)}</span>
                      <span>Ước tính</span>
                      <b>≈ {priceSpan(p.estimate.price, p.estimate.upper_price, l.currency)}</b>
                    </div>
                    <EstimateBasis
                      estimate={p.estimate}
                      currency={l.currency}
                    />
                  </div>
                ) : (
                  <button
                    className="audit"
                    disabled={!p.observation_id}
                    key={p.day}
                    onClick={() => inspect(p.observation_id!)}
                  >
                    <span>{dateVN(p.day)}</span>
                    <span>{status[p.availability]}</span>
                    <b>
                      {p.aggregate_low !== null
                        ? money(p.aggregate_low, l.currency) +
                          " – " +
                          money(p.aggregate_high, l.currency)
                        : money(p.price, l.currency)}
                    </b>
                    <ScanSearch size={16} />
                  </button>
                ),
              )}
            </div>
          ))}
        </details>
      )}
    </section>
  );
}
function OfferView({
  selected: p,
  images,
  options,
}: {
  selected: Product;
  images: string[];
  options: Product[];
}) {
  const { day, go } = useApp();
  const { data, error } = useApi<{ items: Product[]; unranked: Product[] }>(
    "variants/" + p.selection_id + "/offers",
    { business_date: day },
  );
  const [active, setImage] = useState("");
  const lead = data?.items[0];
  const pics = [
    ...new Set(
      [lead?.image_id || p.image_id, ...images].filter(Boolean) as string[],
    ),
  ];
  const group = (v: Product) =>
    [
      v.ram
        ? v.ram + " GB RAM"
        : v.series_kind === "regular"
          ? "Chưa rõ RAM"
          : null,
      storage(v.storage) ||
        (v.series_kind === "regular" ? "Chưa rõ dung lượng" : null),
      v.network || (v.series_kind === "regular" ? "Chưa rõ mạng" : null),
    ]
      .filter(Boolean)
      .join(" · ") || "Theo nguồn";
  const configs = [...new Set(options.map(group))];
  const choose = (v: Product) => go({ variant: v.selection_id }, false, true);
  return (
    <>
      <section className="panel product">
        <div className="gallery">
          <div className="galleryMain">
            <Photo id={active || pics[0]} alt={nameOf(p)} />
          </div>
          {pics.length > 1 && (
            <div className="thumbs">
              {pics.map((id, i) => (
                <button
                  key={id}
                  aria-label={"Ảnh " + (i + 1)}
                  className={(active || pics[0]) === id ? "active" : ""}
                  onClick={() => setImage(id)}
                >
                  <Photo id={id} lazy />
                </button>
              ))}
            </div>
          )}
          <small>Ảnh minh họa theo mẫu máy, màu sắc có thể khác.</small>
        </div>
        <div className="buy">
          <div className="eyebrow">
            {lead?.estimate ? "Giá ước tính ngày" : "Giá ngày"} {dateVN(day)}
          </div>
          <h1>{nameOf(p)}</h1>
          <div className="price">
            {lead ? <Price p={lead} /> : error ? "—" : "…"}
          </div>
          {lead?.estimate && (
            <p className="dim">
              {lead.estimate.next_day
                ? `Trung bình giá tại ${stores[lead.source]} ngày ${shortDate(lead.estimate.previous_day)} và ${shortDate(lead.estimate.next_day)}.`
                : `Dùng giá tại ${stores[lead.source]} ngày ${shortDate(lead.estimate.previous_day)} vì chưa có giá hợp lệ sau đó.`} Chưa rõ
              tình trạng hàng ngày {shortDate(day)}.
            </p>
          )}
          <h4>Cấu hình</h4>
          <div className="chips">
            {configs.map((k) => (
              <button
                key={k}
                onClick={() => choose(options.find((v) => group(v) === k)!)}
                className={group(p) === k ? "active" : ""}
              >
                {k}
              </button>
            ))}
          </div>
          {p.series_kind !== "aggregate_range" && (
            <>
              <h4>Màu sắc</h4>
              <div className="chips">
                {options
                  .filter((v) => group(v) === group(p))
                  .map((v) => (
                    <button
                      key={v.selection_id}
                      onClick={() => choose(v)}
                      className={
                        p.selection_id === v.selection_id ? "active" : ""
                      }
                    >
                      {v.color_raw || colorName(v.color)}
                    </button>
                  ))}
              </div>
            </>
          )}
          <div className="notice">
            <Info size={17} />
            {p.series_kind === "aggregate_range"
              ? "Giá theo khoảng của hãng, không xếp hạng cấu hình."
              : p.variant_candidate_id
                ? "So sánh thử nghiệm trên các cấu hình ứng viên. Liên kết giữa các cửa hàng chưa được xác minh."
                : "Chuỗi riêng theo nguồn. Chưa đủ bằng chứng ghép với cửa hàng khác."}
          </div>
          {!data ? (
            <Pending error={error} />
          ) : (
            <>
              <h3>Giá tại cửa hàng</h3>
              {data.items.map((o) => (
                <StoreRow key={o.offer_id} item={o} />
              ))}
              {data.unranked.length > 0 && (
                <>
                  <h4 className="dim">
                    Tham khảo riêng · Không xếp hạng chung
                  </h4>
                  {data.unranked.map((o) => (
                    <StoreRow key={o.offer_id} item={o} separate />
                  ))}
                </>
              )}
            </>
          )}
        </div>
      </section>
      <Timeline
        selection={p.selection_id}
        range={p.series_kind === "aggregate_range"}
      />
    </>
  );
}
export default function Detail() {
  const { params, day, go } = useApp();
  const path = "products/" + encodeURIComponent(params.product);
  const { data, error } = useApi<{ options: Product[]; images: string[] }>(
    path,
    { business_date: day },
  );
  const related = useApi<Product[]>(path + "/related", { business_date: day });
  const selected =
    data?.options.find((x) => x.selection_id === params.variant) ||
    data?.options[0];
  return (
    <>
      <button
        className="back"
        onClick={() =>
          go({
            product: "",
            variant: "",
            day: params.returnDay || day,
            returnDay: "",
            tab: params.signal ? "analysis" : "",
          })
        }
      >
        <ArrowLeft size={17} />
        Quay lại danh sách
      </button>
      {selected && data ? (
        <OfferView
          selected={selected}
          options={data.options}
          images={data.images}
          key={selected.selection_id}
        />
      ) : (
        <Pending error={error} />
      )}
      {!!related.data?.length && (
        <>
          <h2 className="related">Cùng phân khúc giá</h2>
          <div className="cards relatedCards">
            {related.data.map((v) => (
              <Card key={v.local_product_id} p={v} />
            ))}
          </div>
        </>
      )}
    </>
  );
}
