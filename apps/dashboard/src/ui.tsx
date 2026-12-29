import { useState, type ReactNode } from "react";
import {
  ChevronDown,
  ChevronRight,
  History,
  Smartphone,
  Store,
  TrendingDown,
  TriangleAlert,
  SearchX,
  CalendarDays,
} from "lucide-react";
import {
  useApp,
  photo,
  type Product,
  money,
  priceSpan,
  storage,
  nameOf,
  stores,
  status,
  signed,
  dateVN,
} from "./data";
export function Photo({
  id,
  alt = "",
  lazy = false,
}: {
  id: string | null;
  alt?: string;
  lazy?: boolean;
}) {
  const { version } = useApp();
  const [failed, set] = useState("");
  return id && failed !== id ? (
    <img
      width="240"
      height="240"
      src={photo(id, version)}
      loading={lazy ? "lazy" : "eager"}
      alt={alt}
      onError={() => set(id)}
    />
  ) : (
    <Smartphone aria-label="Chưa có ảnh" className="fallback" />
  );
}
export function Empty({
  children,
  reset,
}: {
  children: ReactNode;
  reset?: () => void;
}) {
  return (
    <section className="empty panel">
      <SearchX size={34} />
      <p>{children}</p>
      {reset && (
        <button className="primary" onClick={reset}>
          Xóa bộ lọc
        </button>
      )}
    </section>
  );
}
export function Pending({
  error,
  count = 1,
}: {
  error?: Error | null;
  count?: number;
}) {
  if (error)
    return (
      <div className="empty panel" role="alert">
        <TriangleAlert />
        {error.message}
        <button className="outline" onClick={() => location.reload()}>
          Tải lại
        </button>
      </div>
    );
  return (
    <div
      role="status"
      aria-label="Đang tải"
      className={count > 1 ? "cards" : ""}
    >
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="skeleton" />
      ))}
    </div>
  );
}
export function DateField({
  value,
  onChange,
  min,
  max,
  label,
}: {
  value: string;
  onChange: (v: string) => void;
  min: string;
  max: string;
  label: string;
}) {
  return (
    <label className="datefield">
      <CalendarDays size={17} />
      {dateVN(value)}
      <ChevronDown size={15} />
      <input
        type="date"
        aria-label={label}
        min={min}
        max={max}
        value={value}
        onClick={(e) => e.currentTarget.showPicker?.()}
        onChange={(e) => {
          const v = e.target.value;
          if (v >= min && v <= max) onChange(v);
        }}
      />
    </label>
  );
}
export function Pick({
  label,
  value,
  options,
  onChange,
  icon,
}: {
  label: string;
  value: string;
  options: Record<string, string>;
  onChange: (v: string) => void;
  icon?: ReactNode;
}) {
  return (
    <label className={"pick " + (value ? "picked" : "")}>
      {icon}
      <span>{options[value || ""] || label}</span>
      <ChevronDown size={14} />
      <select
        aria-label={label}
        value={value || ""}
        onChange={(e) => onChange(e.target.value)}
      >
        {Object.entries(options).map(([k, v]) => (
          <option key={k} value={k}>
            {v}
          </option>
        ))}
      </select>
    </label>
  );
}
export function Price({ p }: { p: Product }) {
  if (p.estimate)
    return (
      <span className={p.estimate.upper_price === null ? "estimatePrice" : "estimatePrice rangeprice"}>
        ≈ {priceSpan(p.estimate.price, p.estimate.upper_price, p.currency)}
      </span>
    );
  if (p.availability === "NO_OBSERVATION" || p.availability === "OUT_OF_STOCK")
    return <span className="unavailable">{status[p.availability]}</span>;
  if (p.aggregate_low !== null)
    return (
      <span className="rangeprice">
        {money(p.aggregate_low, p.currency)} –{" "}
        {money(p.aggregate_high, p.currency)}
      </span>
    );
  if (p.series_kind === "carrier_installment")
    return (
      <span className="rangeprice">
        {money(p.price_amount, p.currency)} · Trả góp
      </span>
    );
  return p.valid_price != null ? (
    <>{money(p.valid_price, p.currency)}</>
  ) : (
    <span className="unavailable">
      {p.availability === "IN_STOCK"
        ? "Chưa xác minh giá"
        : status[p.availability]}
    </span>
  );
}
export function useOpen() {
  const { go } = useApp();
  return (p: Product) =>
    go({
      product: p.local_product_id,
      variant: p.selection_id,
      tab: "",
      day: p.business_date,
    });
}
export function Card({ p }: { p: Product }) {
  const open = useOpen();
  const low = p.label === "AT_HISTORICAL_LOW",
    drop = p.label === "ANOMALY_DROP";
  const label = drop
    ? "Giảm mạnh"
    : low
      ? "Chạm đáy"
      : p.aggregate_low != null
        ? "Khoảng giá"
        : null;
  return (
    <button className="card panel" onClick={() => open(p)}>
      <div className="cardimage">
        <Photo id={p.image_id} alt={nameOf(p)} lazy />
        {p.estimate && <span className="tag estimateTag">Ước tính</span>}
        {label && (
          <span className={"tag " + (drop ? "hot" : "")}>
            <TrendingDown size={14} />
            {label}
          </span>
        )}
      </div>
      <div className="cardname">
        {nameOf(p)} {p.network}
      </div>
      <div className="spec">
        {[p.ram && p.ram + " GB RAM", storage(p.storage), p.color_raw]
          .filter(Boolean)
          .join(" · ") || "Thông tin từ nguồn"}
      </div>
      <div className="price">
        <Price p={p} />
      </div>
      <div className="source">
        <Store size={15} />
        {stores[p.source]}
        {p.delta_pct != null && (
          <span
            title="So với hôm trước"
            className={
              p.delta_pct < 0 ? "down" : p.delta_pct > 0 ? "up" : "flat"
            }
          >
            {p.delta_pct === 0 ? "→ " : ""}
            {signed(p.delta_pct)}
          </span>
        )}
      </div>
      <div className="cardfoot">
        <History size={16} />
        Xem lịch sử giá
        <ChevronRight size={15} />
      </div>
    </button>
  );
}
