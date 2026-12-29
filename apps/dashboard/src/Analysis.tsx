import { useState } from "react";
import {
  ArrowDownRight,
  Activity,
  Layers,
  ScanSearch,
  ArrowRight,
  ChartColumn,
} from "lucide-react";
import {
  useApp,
  useApi,
  type Signal,
  type Line,
  stores,
  brands,
  storage,
  money,
  nameOf,
  dateVN,
  signed,
} from "./data";
import { Pending, Empty, DateField, Pick, Photo } from "./ui";
import { Chart } from "./Chart";

function Report({ p }: { p: Signal }) {
  const { go, info, inspect, params } = useApp();
  const { data, error } = useApi<{ series: Line[] }>(
    "variants/" + p.offer_id + "/history",
    {
      date_from: info.first_day,
      date_to: p.business_date,
      window_days: String(p.window_days),
    },
  );
  return (
    <article className="panel report section">
      <div className="reportHeader">
        <Photo id={p.image_id} />
        <div>
          <h2>
            {nameOf(p)} {storage(p.storage)}
          </h2>
          <p>
            {stores[p.source]} · {p.color_raw && p.color_raw + " · "}
            {dateVN(p.business_date)}
          </p>
        </div>
      </div>
      <div className="metrics">
        {[
          ["Giá quan sát", p.valid_price],
          ["Trung vị", p.median_price],
          ["Đáy trước đó", p.prior_all_time_min],
          ["Ngưỡng IQR", p.threshold],
        ].map(([key, v]) => (
          <div key={key}>
            <small>{key}</small>
            <b>{money(v, p.currency)}</b>
          </div>
        ))}
      </div>
      {data ? (
        <Chart lines={data.series} mode="signal" />
      ) : (
        <Pending error={error} />
      )}
      {data?.series.some((l) => l.points.some((p) => p.estimate)) && (
        <p className="dim">
          ◇ là giá ước tính từ hai ngày liền kề. Hệ thống chỉ dùng giá đã quan
          sát để phát hiện bất thường.
        </p>
      )}
      <div className="explain">
        <b>Vì sao có tín hiệu?</b>
        <p>
          Giá thấp hơn trung vị{" "}
          <strong>{signed(-p.vs_median_pct).replace("+", "")}</strong> và dưới
          ngưỡng IQR. Có {p.n} ngày có giá hợp lệ trong {p.window_days} ngày
          trước ngày chọn. Đây là tín hiệu thống kê, chưa xác nhận khuyến mại.
        </p>
        <small>
          Q1 = {money(p.q1, p.currency)} · Q3 = {money(p.q3, p.currency)} ·
          Ngưỡng = Q1 − 1,5 × (Q3 − Q1)
        </small>
      </div>
      <div className="actions">
        <button className="primary" onClick={() => inspect(p.observation_id!)}>
          <ScanSearch size={17} /> Truy vết dữ liệu
        </button>
        <button
          onClick={() =>
            go({
              product: p.local_product_id,
              variant: p.selection_id,
              day: p.business_date,
              signal: p.observation_id!,
              returnDay: params.day || info.last_day,
              tab: "",
            })
          }
        >
          Xem lịch sử <ArrowRight size={16} />
        </button>
      </div>
    </article>
  );
}
export default function Analysis() {
  const { go, day, params: p, info } = useApp();
  const window_days = p.window || "30";
  const [show, set] = useState(false);
  const { data, error } = useApi<{
    items: Signal[];
    total: number;
    affected: number;
  }>("anomalies", {
    window_days,
    date_from: p.from || info.first_day,
    date_to: day,
    source: p.shop,
  });
  const counts: Record<string, number> = {};
  data?.items.forEach((x) => (counts[x.brand] = (counts[x.brand] || 0) + 1));
  const items = data?.items.filter((x) => !p.make || p.make === x.brand) || [];
  const selected = items.find((x) => x.observation_id === p.signal) || items[0];
  return (
    <>
      <div className="analysisTitle">
        <h1>Phân tích biến động giá</h1>
        <p>Phát hiện giá giảm bất thường theo từng chuỗi giá và cửa hàng.</p>
      </div>
      <div className="analysisFilters">
        <DateField
          label="Từ ngày"
          value={p.from || info.first_day}
          min={info.first_day}
          max={day}
          onChange={(v) => go({ from: v, make: "", signal: "" })}
        />
        –
        <DateField
          label="Đến ngày"
          value={day}
          min={p.from || info.first_day}
          max={info.last_day}
          onChange={(v) => go({ day: v, make: "", signal: "" })}
        />
        <Pick
          label="Nguồn"
          options={{
            "": "Tất cả cửa hàng",
            ...Object.fromEntries(info.source.map((k) => [k, stores[k]])),
          }}
          value={p.shop}
          onChange={(shop) => go({ shop, signal: "", make: "" })}
        />
        <div className="seg">
          {["30", "45"].map((w) => (
            <button
              key={w}
              className={w === window_days ? "active" : ""}
              onClick={() => go({ window: w, make: "", signal: "" })}
            >
              {w} ngày
            </button>
          ))}
        </div>
      </div>
      {!data ? (
        <Pending error={error} />
      ) : (
        <>
          <div className="overview panel">
            <div>
              <Activity />
              <b>{data.total}</b> tín hiệu
            </div>
            <div>
              <Layers />
              <b>{data.affected}</b> chuỗi giá
            </div>
            <div className="brandCount">
              <ChartColumn />
              {Object.entries(counts)
                .sort((a, b) => b[1] - a[1])
                .map(([k, v]) => (
                  <button
                    key={k}
                    className={p.make === k ? "active" : ""}
                    onClick={() =>
                      go({ make: p.make === k ? "" : k, signal: "" })
                    }
                  >
                    {brands[k]} <b>{v}</b>
                  </button>
                ))}
            </div>
          </div>
          {selected ? (
            <div className="analysisGrid">
              <section
                className={"panel signalList " + (show ? "expanded" : "")}
              >
                <h3>Giảm giá bất thường ({items.length})</h3>
                <div>
                  {(show || !selected || items.slice(0, 2).includes(selected)
                    ? items
                    : [selected, ...items.filter((x) => x !== selected)]
                  ).map((x) => (
                    <button
                      key={x.observation_id}
                      className={x === selected ? "active" : ""}
                      onClick={() => {
                        go({ signal: x.observation_id! }, false, true);
                        set(false);
                      }}
                    >
                      <Photo id={x.image_id} lazy />
                      <span>
                        <b>
                          {nameOf(x)} {storage(x.storage)}
                        </b>
                        <small>
                          {stores[x.source]} · {dateVN(x.business_date)}
                        </small>
                        <strong>{money(x.valid_price, x.currency)}</strong>
                        <small>
                          Trung vị {money(x.median_price, x.currency)}
                        </small>
                      </span>
                      <em>
                        <ArrowDownRight size={15} />
                        {signed(x.vs_median_pct)}
                      </em>
                    </button>
                  ))}
                </div>
                {items.length > 2 && (
                  <button className="mobile" onClick={() => set(!show)}>
                    {show ? "Thu gọn" : "Xem tất cả tín hiệu"}
                  </button>
                )}
              </section>
              <Report p={selected} />
            </div>
          ) : (
            <Empty>Không có tín hiệu giảm bất thường trong bộ lọc này.</Empty>
          )}
        </>
      )}
    </>
  );
}
