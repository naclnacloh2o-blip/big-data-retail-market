import { createRoot } from "react-dom/client";
import { useCallback, useEffect, useState, useRef } from "react";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import {
  Search,
  X,
  ChartNoAxesCombined,
  Smartphone,
  Database,
  ChevronDown,
  ExternalLink,
} from "lucide-react";
import "@fontsource/be-vietnam-pro/400.css";
import "@fontsource/be-vietnam-pro/500.css";
import "@fontsource/be-vietnam-pro/600.css";
import "@fontsource/be-vietnam-pro/700.css";
import "@fontsource/be-vietnam-pro/800.css";
import "./style.css";
import {
  Context,
  useApp,
  useApi,
  type Meta,
  type Params,
  type Page,
  markets,
  nameOf,
  request,
  storage,
  stores,
  dateVN,
} from "./data";
import { Photo, Pending, DateField, Price, useOpen } from "./ui";
import Catalog from "./Catalog";
import Detail from "./Detail";
import Analysis from "./Analysis";

function SearchBar() {
  const { go, day, params } = useApp();
  const [text, set] = useState(params.q || ""),
    [query, debounce] = useState(""),
    [focused, focus] = useState(false),
    [index, highlight] = useState(-1);
  const open = useOpen();
  useEffect(() => {
    const t = setTimeout(() => debounce(text.trim()), 200);
    return () => clearTimeout(t);
  }, [text]);
  const result = useApi<Page>(
    "products",
    { q: query, business_date: day, page_size: "6", include_estimates: "true" },
    !!query && focused,
  );
  const items = result.data?.items || [];
  function choose(i: number) {
    if (items[i]) {
      set(nameOf(items[i]));
      open(items[i]);
    } else go({ q: text.trim(), day }, true);
    focus(false);
  }
  return (
    <form
      role="search"
      className="search"
      onSubmit={(e) => {
        e.preventDefault();
        choose(index);
      }}
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) focus(false);
      }}
    >
      <Search size={21} />
      <input
        aria-label="Tìm điện thoại"
        placeholder="Tìm điện thoại, thương hiệu, cấu hình..."
        maxLength={100}
        value={text}
        onKeyDown={(e) => {
          if (e.key === "Escape") {
            focus(false);
            highlight(-1);
          }
          if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            highlight(
              Math.min(
                items.length - 1,
                Math.max(-1, index + (e.key === "ArrowDown" ? 1 : -1)),
              ),
            );
          }
        }}
        onChange={(e) => {
          set(e.target.value);
          focus(true);
          highlight(-1);
        }}
        onFocus={() => {
          focus(true);
          highlight(-1);
        }}
      />
      {text ? (
        <button
          type="button"
          aria-label="Xóa tìm kiếm"
          onClick={() => {
            set("");
            go({ q: "", page: "" });
          }}
        >
          <X size={18} />
        </button>
      ) : (
        <kbd>/</kbd>
      )}
      {focused && query && (
        <div className="suggest panel">
          {items.map((p, i) => (
            <button
              type="button"
              key={p.local_product_id}
              className={index === i ? "current" : ""}
              onClick={() => choose(i)}
            >
              <Photo id={p.image_id} />
              <span>
                {nameOf(p)} {storage(p.storage)}
                <small>
                  {stores[p.source]}
                  {p.estimate && " · Ước tính"}
                </small>
              </span>
              <b>
                <Price p={p} />
              </b>
            </button>
          ))}
          <button type="submit">
            Tìm “{query}” {result.data && "(" + result.data.total + ")"}
          </button>
        </div>
      )}
    </form>
  );
}
function Header() {
  const { params, market, go, info, day } = useApp();
  const analysis = params.tab === "analysis";
  return (
    <header>
      <div className="top">
        <div className="wrap">
          <button className="logo" onClick={() => go({ market, day }, true)}>
            <img src="/lens.svg" alt="" />
            Price<span>Lens</span>
          </button>
          <SearchBar
            key={[params.q, params.product, market, params.tab].join("|")}
          />
          <div className="controls">
            <label className="region">
              <span>
                {({ VN: "🇻🇳", US: "🇺🇸", KR: "🇰🇷" } as Params)[market]}
              </span>
              {markets[market]}
              <ChevronDown size={15} />
              <select
                aria-label="Thị trường"
                value={market}
                onChange={(e) =>
                  go({ market: e.target.value, tab: params.tab }, true)
                }
              >
                {Object.entries(markets).map(([id, n]) => (
                  <option key={id} value={id}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
            <DateField
              label={analysis ? "Ngày kết thúc" : "Ngày tra cứu"}
              min={info.first_day}
              max={info.last_day}
              value={day}
              onChange={(v) =>
                go({
                  day: v,
                  page: "",
                  from: "",
                  ...(analysis ? { signal: "", make: "" } : {}),
                })
              }
            />
          </div>
        </div>
      </div>
      <nav>
        <div className="wrap">
          <button
            className={!analysis ? "active" : ""}
            onClick={() => go({ market, day }, true)}
          >
            <Smartphone />
            Tra cứu điện thoại
          </button>
          <button
            className={analysis ? "active" : ""}
            onClick={() => go({ tab: "analysis", market }, true)}
          >
            <ChartNoAxesCombined />
            Phân tích biến động
          </button>
          <span className="preview">
            <Database size={14} /> Dữ liệu thử nghiệm <i /> Nhóm 9 · HUST
          </span>
        </div>
      </nav>
    </header>
  );
}
function Evidence({ id, close }: { id: string; close: () => void }) {
  const { data: r, error } = useApi<Params>("evidence/" + id);
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <article>
        <div className="between">
          <h2>Truy vết dữ liệu</h2>
          <button onClick={close} aria-label="Đóng">
            <X />
          </button>
        </div>
        {r ? (
          <>
            <p>
              {stores[r.source]}
              {r.business_date && " · Giá ngày " + dateVN(r.business_date)}
              {" · Thu thập ngày " + dateVN(r.crawl_date)}
            </p>
            {[
              "observation_id",
              "request_id",
              "source_key",
              "raw_sha256",
              "evidence_locator",
              "parser_version",
              "observed_at_utc",
              "quality_issue",
              "data_version",
            ].map((k) => (
              <div key={k} className="datum">
                <b>{k}</b>
                <code>{r[k] || "—"}</code>
              </div>
            ))}
            <p className="notice">
              Bản Gold không chứa HTML gốc. Nội dung trang hiện tại có thể khác
              lúc thu thập.
            </p>
            {/^https?:\/\//.test(r.product_url) && (
              <a href={r.product_url} target="_blank" rel="noreferrer">
                Mở URL nguồn <ExternalLink size={16} />
              </a>
            )}
          </>
        ) : (
          <Pending error={error} />
        )}
      </article>
    </dialog>
  );
}
function read() {
  return Object.fromEntries(new URLSearchParams(location.search));
}
function App() {
  const meta = useQuery({
    queryKey: ["meta"],
    queryFn: ({ signal }) => request<Meta>("meta", {}, signal),
    staleTime: Infinity,
  });
  const [params, set] = useState<Params>(read),
    [id, inspect] = useState("");
  useEffect(() => {
    const back = () => {
      set(read());
      inspect("");
    };
    const shortcut = (e: KeyboardEvent) => {
      if (e.key === "/" && !(e.target instanceof HTMLInputElement)) {
        e.preventDefault();
        document.querySelector<HTMLInputElement>(".search input")?.focus();
      }
    };
    window.addEventListener("popstate", back);
    window.addEventListener("keydown", shortcut);
    return () => {
      window.removeEventListener("popstate", back);
      window.removeEventListener("keydown", shortcut);
    };
  }, []);
  const go = useCallback((values: Params, reset = false, replace = false) => {
    const now = read();
    const next = { ...(reset ? { market: now.market } : now), ...values };
    const search = new URLSearchParams(
      Object.entries(next).filter(([, v]) => v),
    );
    history[replace ? "replaceState" : "pushState"]({}, "", "?" + search);
    set(read());
    if (values.product || values.tab !== undefined || values.page || reset)
      window.scrollTo(0, 0);
  }, []);
  if (!meta.data) return <Pending error={meta.error} />;
  const market = Object.hasOwn(markets, params.market) ? params.market : "VN";
  const info = meta.data.markets[market];
  const day =
    params.day >= info.first_day && params.day <= info.last_day
      ? params.day
      : info.last_day;
  const version = meta.data.data_version;
  return (
    <Context.Provider
      value={{ params, day, info, version, market, inspect, go }}
    >
      <Header />
      <main className="wrap">
        {params.product ? (
          <Detail key={params.product + day} />
        ) : params.tab === "analysis" ? (
          <Analysis />
        ) : (
          <Catalog />
        )}
      </main>
      <footer className="wrap">
        <b>PriceLens · Nhóm 9 · HUST SOICT</b>
        <span>
          So sánh thử nghiệm · LOCAL_PREVIEW · {version.split("-")[0]}
        </span>
        <a href="/docs">
          API <ExternalLink size={14} />
        </a>
      </footer>
      {id && <Evidence key={id} id={id} close={() => inspect("")} />}
    </Context.Provider>
  );
}
const client = new QueryClient({
  defaultOptions: {
    queries: { staleTime: 300000, retry: 1, refetchOnWindowFocus: false },
  },
});
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={client}>
    <App />
  </QueryClientProvider>,
);
