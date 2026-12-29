import { createContext, useContext } from "react";
import { useQuery } from "@tanstack/react-query";

export type Params = Record<string, string>;
export interface Estimate {
  price: number;
  previous_price: number;
  upper_price: number | null;
  previous_high: number | null;
  next_high: number | null;
  previous_day: string;
  next_day: string | null;
  next_price: number | null;
  previous_id: string;
  next_id: string | null;
}
export interface Product {
  local_product_id: string;
  selection_id: string;
  variant_candidate_id: string | null;
  offer_id: string;
  product_name_raw: string;
  brand: string;
  family: string;
  currency: string | null;
  market: string;
  color: string | null;
  color_raw: string | null;
  ram: number | null;
  storage: number | null;
  network: string | null;
  source: string;
  seller_raw: string | null;
  business_date: string;
  availability: string;
  image_id: string | null;
  product_url: string;
  observation_id: string | null;
  observed_at_utc: string | null;
  quality_issue: string | null;
  preview_rank: number | null;
  series_kind: string;
  price_amount: string | null;
  valid_price: number | null;
  estimate: Estimate | null;
  delta_pct: number | null;
  aggregate_low: number | null;
  aggregate_high: number | null;
  label: string | null;
  n: number;
  median_price: number | null;
  prior_all_time_min: number | null;
}
export interface Signal extends Product {
  threshold: number;
  vs_median_pct: number;
  q1: number;
  q3: number;
  window_days: number;
}
export interface Page {
  total: number;
  items: Product[];
}
export interface Point {
  day: string;
  price: number | null;
  estimate: Estimate | null;
  availability: string;
  observation_id: string | null;
  median_price: number | null;
  threshold: number | null;
  n: number | null;
  aggregate_low: number | null;
  aggregate_high: number | null;
}
export interface Line {
  offer_id: string;
  source: string;
  currency: string | null;
  points: Point[];
}
export interface Stat {
  offer_id: string;
  source: string;
  currency: string | null;
  first_day: string | null;
  last_day: string | null;
  minimum: number | null;
  maximum: number | null;
  average: number | null;
  latest: number | null;
  n: number;
}
export interface Market {
  first_day: string;
  last_day: string;
  dates: string[];
  currency: string;
  brand: string[];
  ram: number[];
  network: string[];
  storage: number[];
  color: string[];
  source: string[];
}
export type Meta = { data_version: string; markets: Record<string, Market> };
export interface State {
  version: string;
  market: string;
  info: Market;
  day: string;
  params: Params;
  go: (v: Params, reset?: boolean, replace?: boolean) => void;
  inspect: (id: string) => void;
}
export const Context = createContext<State>(null!);
export const useApp = () => useContext(Context);
export async function request<T>(
  path: string,
  params: Params,
  signal: AbortSignal,
): Promise<T> {
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v));
  const r = await fetch("/api/" + path + "?" + qs, { signal });
  if (!r.ok) {
    const e = await r.json();
    throw new Error(
      typeof e.detail === "string" ? e.detail : "Vui lòng kiểm tra lại bộ lọc.",
    );
  }
  return r.json();
}
export function useApi<T>(path: string, filters: Params = {}, enabled = true) {
  const { market, version } = useApp();
  const params = { market, version, ...filters };
  return useQuery({
    queryKey: [path, params],
    queryFn: ({ signal }) => request<T>(path, params, signal),
    enabled,
  });
}
export const brands: Params = {
  apple: "Apple",
  samsung: "Samsung",
  oppo: "OPPO",
  xiaomi: "Xiaomi",
  honor: "HONOR",
  nubia: "nubia",
  tecno: "TECNO",
  meizu: "Meizu",
  itel: "itel",
};
export const stores: Params = {
  cellphones: "CellphoneS",
  fptshop: "FPT Shop",
  hoangha: "Hoàng Hà Mobile",
  tiki: "Tiki",
  samsung_us: "Samsung US",
  samsung_kr: "Samsung KR",
  apple_us: "Apple US",
  apple_kr: "Apple KR",
};
export const markets: Params = { VN: "Việt Nam", US: "Hoa Kỳ", KR: "Hàn Quốc" };
export const status: Params = {
  IN_STOCK: "Còn hàng",
  OUT_OF_STOCK: "Hết hàng",
  NO_OBSERVATION: "Thiếu quan sát",
  PREORDER: "Đặt trước",
  DISCONTINUED: "Ngừng bán",
  UNKNOWN: "Chưa rõ",
};
export const colorName = (key: string | null) =>
  key
    ? (
        {
          lavender: "Tím Oải Hương",
          black: "Đen",
          white: "Trắng",
          silver: "Bạc",
          blue: "Xanh dương",
          orange: "Cam",
          green: "Xanh lá",
          pink: "Hồng",
          gray: "Xám",
          "sky-blue": "Xanh da trời",
          "cobalt-violet": "Tím Cobalt",
        } as Params
      )[key] || key[0].toUpperCase() + key.slice(1).replaceAll("-", " ")
    : "Chưa rõ màu";
export const storage = (n: number | null) =>
  !n ? "" : n % 1024 === 0 ? n / 1024 + " TB" : n + " GB";
export const money = (v: number | string | null, c: string | null) =>
  v == null || c == null
    ? "—"
    : Number(v).toLocaleString("vi-VN", { maximumFractionDigits: 2 }) +
      ({ VND: " ₫", USD: " USD", KRW: " ₩" } as Params)[c];
export const priceSpan = (low: number | null, high: number | null, currency: string | null) =>
  high === null ? money(low, currency) : money(low, currency) + " – " + money(high, currency);
export const dateVN = (s: string) => s.split("-").reverse().join("/");
export const shortDate = (s: string) => dateVN(s).slice(0, 5);
export const shift = (s: string, days: number) =>
  new Date(Date.parse(s) + 86400000 * days).toISOString().slice(0, 10);
export const signed = (n: number) =>
  (n > 0 ? "+" : "") +
  n.toLocaleString("vi-VN", { maximumFractionDigits: 2 }) +
  "%";
export function nameOf(p: Product) {
  const raw = p.product_name_raw
    .split("|")[0]
    .replace(/^điện thoại\s+/i, "")
    .split(/ - [Hh]àng chính hãng|, /)[0];
  if (p.market === "KR" && p.family && p.brand === "samsung")
    return (
      "Samsung " +
      p.family
        .split("-")
        .map((v) => (v === "fe" ? "FE" : v[0].toUpperCase() + v.slice(1)))
        .join(" ")
    );
  return raw
    .replace(/\(?\b\d+\s*(GB|TB)\b(\s*\/)?\)?/gi, "")
    .replace(/\s*5G\b|\s*4G\b|\(Unlocked\)/gi, "")
    .replace(/\s+-\s*$/, "")
    .replace(/\s+/g, " ")
    .trim();
}
export const photo = (id: string, version: string) =>
  "/api/images/" + id + "?version=" + version;
