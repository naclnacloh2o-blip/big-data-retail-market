import * as echarts from "echarts/core";
import { LineChart } from "echarts/charts";
import {
  LegendComponent,
  GridComponent,
  TooltipComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";
import {
  type Line,
  useApp,
  money,
  shortDate,
  dateVN,
  stores,
  status,
} from "./data";
echarts.use([
  LineChart,
  LegendComponent,
  GridComponent,
  TooltipComponent,
  CanvasRenderer,
]);
type Trace = {
  name: string;
  line: Line;
  values: (number | null)[];
  dashed?: boolean;
  upper?: boolean;
};
const colors = [
  "#008b79",
  "#f08531",
  "#5367db",
  "#ce4362",
  "#2583bc",
  "#8849ad",
];
export function Chart({
  lines,
  mode = "price",
  estimates = true,
}: {
  lines: Line[];
  mode?: "price" | "signal" | "mini";
  estimates?: boolean;
}) {
  const el = useRef<HTMLDivElement>(null);
  const { inspect } = useApp();
  const mini = mode === "mini";
  useEffect(() => {
    if (!el.current || !lines.length) return;
    const chart = echarts.init(el.current);
    const first = lines[0],
      days = first.points.map((p) => p.day);
    const traces: Trace[] = [];
    for (const line of lines) {
      const ranges = line.points.some((p) => p.aggregate_low != null || p.estimate?.upper_price != null);
      const name =
        stores[line.source] +
        (lines.filter((l) => l.source === line.source).length > 1
          ? " · " + line.offer_id.slice(0, 5)
          : "");
      if (ranges) {
        traces.push({
          line,
          name: name + " · Thấp",
          values: line.points.map((p) => p.aggregate_low),
        });
        traces.push({
          line,
          name: name + " · Cao",
          upper: true,
          values: line.points.map((p) => p.aggregate_high),
        });
      } else
        traces.push({
          line,
          name: mode === "signal" ? "Giá thực tế" : name,
          values: line.points.map((p) => p.price),
        });
    }
    if (mode === "signal") {
      traces.push(
        {
          name: "Trung vị",
          line: first,
          values: first.points.map((p) => p.median_price),
          dashed: true,
        },
        {
          name: "Ngưỡng IQR",
          line: first,
          values: first.points.map((p) => p.threshold),
          dashed: true,
        },
      );
    }
    // Keep observed segments separate. Each dashed bridge uses the same
    // legend entry as its store, even when two gaps sit close together.
    const bridges = traces.flatMap((trace, index) =>
      !estimates || trace.dashed
        ? []
        : trace.line.points.flatMap((p, day) => {
            if (!p.estimate) return [];
            const color = colors[index % colors.length];
            const values = trace.values.map((v, i) =>
              i === day
                ? trace.upper ? p.estimate!.upper_price : p.estimate!.price
                : Math.abs(i - day) === 1
                  ? v ?? (trace.upper ? trace.line.points[i].estimate?.upper_price : trace.line.points[i].estimate?.price) ?? null
                  : null,
            );
            return [
              {
                type: "line",
                name: trace.name,
                data: values,
                silent: true,
                connectNulls: false,
                showAllSymbol: true,
                symbol: "diamond",
                symbolSize: (_: unknown, point: { dataIndex: number }) =>
                  point.dataIndex === day ? (mini ? 6 : 11) : 0,
                itemStyle: {
                  color: "#fff",
                  borderColor: color,
                  borderWidth: 2,
                },
                lineStyle: { color, type: "dashed", width: 2 },
              },
            ];
          }),
    );
    const resize = new ResizeObserver(() => chart.resize());
    resize.observe(el.current);
    const all = [
      ...traces.map((t) => t.values),
      ...bridges.map((b) => b.data),
    ].flatMap((values) => values.filter((v): v is number => v !== null));
    const pad = Math.max(
      (Math.max(...all) - Math.min(...all)) * 0.22,
      Math.max(...all) * 0.007,
      1,
    );
    chart.setOption({
      animation: false,
      color: colors,
      textStyle: { fontFamily: "Be Vietnam Pro" },
      grid: {
        left: mini ? 5 : 10,
        right: mini ? 6 : 20,
        top: mini ? 9 : 22,
        bottom: mini ? 6 : 52,
        containLabel: !mini,
      },
      legend: {
        data: traces.map((t) => t.name),
        show: !mini,
        bottom: 2,
        type: "scroll",
        icon: "roundRect",
        itemWidth: 17,
        itemHeight: 5,
        textStyle: { color: "#345360", fontSize: 12 },
      },
      tooltip: {
        trigger: "axis",
        confine: true,
        renderMode: "richText",
        textStyle: { fontSize: 12 },
        formatter: (pts: { dataIndex: number; seriesIndex: number }[]) => {
          if (!pts.length) return "";
          const i = pts[0].dataIndex;
          return [
            dateVN(days[i]),
            ...pts
              .filter((pt) => pt.seriesIndex < traces.length)
              .map((pt) => {
                const t = traces[pt.seriesIndex],
                  p = t.line.points[i];
                if (estimates && p.estimate && !t.dashed) {
                  const prefix = mode === "signal" ? "Giá" : t.name;
                  return (
                    prefix +
                    " · Ước tính   " +
                    money(t.upper ? p.estimate.upper_price : p.estimate.price, t.line.currency)
                  );
                }
                return (
                  t.name +
                  "   " +
                  (t.values[i] === null && !t.dashed
                    ? p.observation_id
                      ? status[p.availability] === "Còn hàng"
                        ? "Giá chưa xác minh"
                        : status[p.availability]
                      : "Thiếu quan sát"
                    : money(t.values[i], t.line.currency))
                );
              }),
          ].join("\n");
        },
      },
      xAxis: {
        type: "category",
        boundaryGap: false,
        data: days,
        show: !mini,
        axisTick: { show: false },
        axisLine: { lineStyle: { color: "#dbe7e7" } },
        axisLabel: {
          formatter: shortDate,
          color: "#627382",
          hideOverlap: true,
        },
      },
      yAxis: {
        type: "value",
        scale: true,
        show: !mini,
        min: all.length ? Math.max(0, Math.min(...all) - pad) : 0,
        max: all.length ? Math.max(...all) + pad : 1,
        splitNumber: 4,
        splitLine: { lineStyle: { color: "#e3ebed", type: "dashed" } },
        axisLabel: {
          showMaxLabel: false,
          showMinLabel: false,
          fontSize: 10,
          color: "#657681",
          formatter: (v: number) =>
            Number(v.toFixed(2)).toLocaleString("vi-VN"),
        },
      },
      series: [
        ...traces.map((t, i) => ({
          type: "line",
          name: t.name,
          color: colors[i % colors.length],
          data: t.values,
          connectNulls: false,
          symbol: "circle",
          showAllSymbol: true,
          symbolSize: mini ? 4 : 7,
          emphasis: { scale: 1.6 },
          lineStyle: {
            width: t.dashed ? 2 : mini ? 3 : 2.5,
            type: t.dashed ? "dashed" : "solid",
          },
          areaStyle:
            i === 0 && (mini || lines.length === 1)
              ? {
                  color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                    { offset: 0, color: "rgba(0,184,143,.38)" },
                    { offset: 1, color: "rgba(0,184,143,0)" },
                  ]),
                }
              : undefined,
        })),
        ...bridges,
      ],
    });
    chart.on("click", (e) => {
      const point = traces[e.seriesIndex ?? 0]?.line.points[e.dataIndex];
      if (point?.observation_id) inspect(point.observation_id);
    });
    return () => {
      resize.disconnect();
      chart.dispose();
    };
  }, [lines, inspect, mini, mode, estimates]);
  return (
    <div
      ref={el}
      role="img"
      aria-label={
        estimates
          ? "Biểu đồ giá theo ngày. Hình thoi và nét đứt trên đường giá là ước tính."
          : "Giá theo quan sát thực tế, khoảng đứt là ngày thiếu giá hợp lệ"
      }
      className={mini ? "mini" : "chart"}
    />
  );
}
