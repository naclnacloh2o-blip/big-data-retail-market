import { chromium } from "playwright";
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { fileURLToPath } from "node:url";
const base = process.env.DEMO_URL || "http://127.0.0.1:8000/";
const dir = fileURLToPath(
  new URL("../../.serving/screenshots/", import.meta.url),
);
await mkdir(dir, { recursive: true });
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
  headless: true,
});
const errors = [];
try {
  for (const [width, height] of [
    [1440, 900],
    [1366, 768],
    [390, 844],
  ]) {
    const page = await browser.newPage({
      viewport: { width, height },
      locale: "vi-VN",
    });
    page.setDefaultTimeout(6000);
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text());
    });
    page.on("request", (r) => {
      if (
        r.url().startsWith("http") &&
        new URL(r.url()).origin !== new URL(base).origin
      )
        errors.push("Unexpected external dependency: " + r.url());
    });
    page.on("response", (r) => {
      if (r.status() >= 400) errors.push(r.url() + " " + r.status());
    });
    const l = (s) => page.locator(s);
    const btn = (name) => page.getByRole("button", { name, exact: true });
    async function settle() {
      await page.waitForLoadState("networkidle");
      await page.evaluate(async () => {
        await document.fonts.ready;
        await Promise.all(
          [...document.images].map((img) => {
            img.loading = "eager";
            return img.decode();
          }),
        );
      });
      assert.equal(
        await page.evaluate(() => document.documentElement.scrollWidth),
        width,
        "Tràn chiều ngang",
      );
      assert.equal(
        await l("img").evaluateAll(
          (imgs) => imgs.filter((i) => !i.naturalWidth).length,
        ),
        0,
      );
    }
    async function snap(screen, fullPage = false) {
      await settle();
      await page.screenshot({
        path: dir + screen + "-" + width + "x" + height + ".png",
        fullPage,
      });
    }
    await page.goto(base);
    await l(width < 600 ? ".hero img" : ".hero canvas").waitFor();
    if (width >= 600) {
      await l('.dots button[aria-label="Xem Nubia Neo 5 Max"]').click();
      await l(".heroChart .dates").getByText("◇ 1 ngày ước tính").waitFor();
      assert.match(await l(".heroChart .mini").getAttribute("aria-label"), /ước tính/);
    }
    assert.match(await l(".catalogTitle").innerText(), /114 kết quả/);
    const items = await (await page.request.get(base + "api/products")).json();
    assert.equal(await l(".card").count(), 20);
    assert.equal(
      await l(".card").first().locator(".price").innerText(),
      items.items[0].valid_price.toLocaleString("vi-VN") + " ₫",
    );
    assert.equal(
      await l(".cards")
        .first()
        .evaluate(
          (e) => getComputedStyle(e).gridTemplateColumns.split(" ").length,
        ),
      width < 600 ? 2 : 5,
    );
    await snap("catalog");
    if (width === 1440) {
      await l(".card").first().click();
      await l(".storeRow").first().waitFor();
      await btn("Đen").first().click();
      await page.waitForFunction(() =>
        document
          .querySelector(".buy .price")
          ?.textContent.includes("47.490.000"),
      );
      await l(".chips button").filter({ hasText: "512 GB" }).first().click();
      await page.waitForFunction(() =>
        document
          .querySelector(".buy .price")
          ?.textContent.includes("50.990.000"),
      );
      await l(".chart canvas").waitFor();
      await page.goto(base);
      await l(".card").first().waitFor();
    }
    await btn("Apple").click();
    await page.waitForURL(/brand=apple/);
    await l(".card").first().waitFor();
    await l('.filters select[aria-label="Cửa hàng"]').selectOption("fptshop");
    await page.waitForURL(/source=fptshop/);
    await l(".card").first().waitFor();
    assert(
      (await l(".source").allInnerTexts()).every((t) => t.includes("FPT Shop")),
    );
    await l(".card").first().click();
    await l(".buy").waitFor();
    await page.goBack();
    await l(".card").first().waitFor();
    assert.match(page.url(), /source=fptshop/);
    await page.goto(base + "?day=2026-12-14");
    const search = l(".search input");
    await search.fill("iphone 17 256");
    await l(".suggest button").first().waitFor();
    await search.press("ArrowDown");
    await search.press("Escape");
    // Submit a catalog query and follow the linked candidate rather than a guessed mapping.
    await search.fill("iphone 17");
    await search.press("Enter");
    await page.waitForURL(/q=iphone/);
    await l(".card").first().waitFor();
    const card = l(".card")
      .filter({ hasText: "Hoàng Hà Mobile" })
      .filter({ hasText: "27.990.000" });
    await card.first().click();
    await l(".chart canvas").waitFor();
    assert.match(page.url(), /p_426320f91b13f21e61c14d6d/);
    const text = await l(".buy").innerText();
    for (const value of [
      "27.990.000",
      "28.490.000",
      "28.990.000",
      "Tím Oải Hương",
    ])
      assert(text.includes(value), value);
    assert.match(await l(".separate").innerText(), /FPT Shop/);
    assert.equal(await l("tbody tr").count(), 2);
    await snap("detail", true);
    await btn("Bằng chứng Hoàng Hà Mobile").click();
    await l("dialog code").first().waitFor();
    assert.match(await l("dialog").innerText(), /raw_sha256/);
    await page.keyboard.press("Escape");
    await btn("7 ngày").click();
    await btn("Toàn kỳ").click();
    await l(".timeline details summary").click();
    assert.match(
      await l(".audit").filter({ hasText: "26/11/2026" }).first().innerText(),
      /Thiếu quan sát/,
    );
    await btn("Phân tích biến động").click();
    await l(".report canvas").waitFor();
    assert.match(await l(".overview").innerText(), /35/);
    await snap("analysis", true);
    await btn("Truy vết dữ liệu").click();
    await l("dialog code").first().waitFor();
    await btn("Đóng").click();
    await btn("45 ngày").click();
    await page.waitForURL(/window=45/);
    await l(".report canvas").waitFor();
    await l('select[aria-label="Nguồn"]').selectOption("hoangha");
    await l(".report canvas").waitFor();
    await page.waitForFunction(() =>
      document.querySelector(".reportHeader")?.textContent.includes("Hoàng Hà"),
    );
    await page.goto(base + "?day=2026-11-26");
    await l(".estimateTag").first().waitFor();
    assert.match(await l(".catalogTitle").innerText(), /137 kết quả/);
    assert.equal(await l(".card .estimateTag").count(), 20);
    await snap("estimates");
    await l(".card").first().click();
    await l(".storeRow .estimateBasis button").first().waitFor();
    assert.match(await l(".buy .eyebrow").textContent(), /ước tính/);
    await l(".storeRow .estimateBasis button").first().click();
    await l("dialog code").first().waitFor();
    assert.match(await l("dialog").innerText(), /25\/11\/2026/);
    await page.keyboard.press("Escape");
    await l(".region select").selectOption("US");
    await btn("Apple").click();
    await l(".rangeprice").first().waitFor();
    assert.match(await l(".cards").first().innerText(), /USD/);
    assert.doesNotMatch(await l(".cards").first().innerText(), /₫|₩/);
    await l(".card").first().click();
    await l(".timeline canvas").waitFor();
    await l(".region select").selectOption("KR");
    await l(".card").first().waitFor();
    assert.match(await l(".cards").first().innerText(), /₩/);
    await settle();
    await page.goto(
      base +
        "?market=US&day=2026-11-19&product=ce84bb9b2d46edb083ffc8d02563ee91",
    );
    await l(".storeRow").first().waitFor();
    assert.match(await l(".buy .price").innerText(), /499,99 USD/);
    await l(".timeline details summary").click();
    const missing = l(".audit").filter({ hasText: "18/11/2026" }).first();
    assert.match(await missing.innerText(), /Ước tính[\s\S]*524,99 USD/);
    await l(".timeline .estimateNote input").uncheck();
    assert.match(await missing.innerText(), /Thiếu quan sát/);
    await l(".timeline .estimateNote input").check();
    assert.match(await missing.innerText(), /524,99 USD/);
    await l(".timeline details summary").click();
    await l(".timeline").scrollIntoViewIfNeeded();
    await settle();
    await l(".timeline").screenshot({
      path: dir + "samsung-" + width + "x" + height + ".png",
    });
    await page.goto(base + "?availability=out_of_stock");
    await l(".card").first().waitFor();
    assert(
      (await l(".card .price").allInnerTexts()).every((t) =>
        t.includes("Hết hàng"),
      ),
    );
    await l(".card").first().click();
    await l(".storeRow").first().waitFor();
    assert.match(await l(".buy").innerText(), /Hết hàng/);
    await settle();
    if (width === 1440) {
      await page.goto(base + "docs");
      await l(".swagger-ui .opblock").first().waitFor();
      assert.equal(await l(".swagger-ui .opblock").count(), 10);
    }
    console.log("OK", width, height);
    await page.close();
  }
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
