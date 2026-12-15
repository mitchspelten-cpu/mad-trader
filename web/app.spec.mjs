import { test, expect } from "@playwright/test";
import { pages } from "./format.mjs";
test.use({ channel: "chrome", baseURL: "http://127.0.0.1:8766" });
test.setTimeout(100000);
test("offline workspace and evidence", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (e) => {
    errors.push(e.message);
    console.log(e);
  });
  page.on("response", (r) => {
    if (r.status() >= 400 && !r.url().includes("favicon"))
      errors.push(r.url() + " " + r.status());
  });
  await page.route("**/*", (route) =>
    new URL(route.request().url()).hostname === "127.0.0.1"
      ? route.continue()
      : route.abort(),
  );

  await page.goto("/");
  await page.getByLabel("Owner password").waitFor();
  await page.screenshot({ path: "screens/login.png" });
  await page.getByLabel("Owner password").fill(process.env.MAD_BROWSER_FIXTURE);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator("h1")).toHaveText("Mission Control");
  const initial = await (await page.request.get("/api/v1/catalog")).json();
  expect(
    initial.drafts,
    "Run browser tests only in a dedicated empty draft workspace",
  ).toEqual([]);
  expect(initial.experiments.some((r) => r.state === "running")).toBeFalsy();
  // Exercise first use and an obsolete preference without writing corrupt catalog rows.
  for (const selected of ["", "retired-recording"]) {
    await page.route("**/api/v1/catalog", (route) =>
      route.fulfill({
        json: { ...initial, preferences: { ...initial.preferences, selected } },
      }),
    );
    await page.goto("/");
    await expect(page.locator("h1")).toHaveText("Mission Control");
    await expect(page.locator("header select")).toHaveValue("agents");
    await expect(page.getByText("Combined research equity")).toBeVisible();
    await expect(page.locator(".library")).toHaveCount(0);
    await page.unroute("**/api/v1/catalog");
  }
  await page.goto("/");
  const selector = page.getByLabel("Selected experiment");
  await expect(
    page.locator('header select optgroup[label="Synthetic recordings"] option'),
  ).toHaveCount(7);
  const options = await page
    .locator('header select optgroup[label="Synthetic recordings"] option')
    .allTextContents();
  expect(options.sort()).toEqual(
    [
      "AI Agents",
      "Simulation",
      "Portfolio",
      "Risk Controller",
      "Market Data",
      "Learning Lab",
      "Original Replay",
    ].sort(),
  );
  await selector.selectOption("market-data");
  await expect(
    page.getByRole("heading", { name: "Market Data · Historical report" }),
  ).toBeVisible();
  await page.reload();
  await expect(selector).toHaveValue("market-data");

  await expect(page.locator("header .stop")).toBeDisabled();
  await expect(page.locator("header .state")).toContainText("Historical");
  const btn = (name) => page.getByRole("button", { name, exact: true }).first();
  const choose = async (kind) => {
    await page.getByLabel("Selected experiment").selectOption(kind);
    await expect(page.locator(".heading .link")).toBeVisible();
    await expect(page.getByLabel("Selected experiment")).toHaveValue(kind);
  };
  async function go(i) {
    if (page.viewportSize().width < 1024)
      await btn("Toggle navigation").click();
    await page
      .locator("nav")
      .getByRole("button", { name: pages[i], exact: true })
      .click();
    await expect(page.locator("h1")).toHaveText(pages[i]);
    if (i !== 7)
      await expect(
        page.getByText("Recorded experiments", { exact: true }),
      ).toHaveCount(0);
  }
  async function shot(name) {
    await page.waitForTimeout(240);
    await expect(page.locator("header .stop")).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      "layout " + name,
    ).toBeTruthy();
    await page.screenshot({ path: "screens/" + name + ".png" });
  }
  for (const width of [1440, 390]) {
    const key = width === 390 ? "mobile-" : "";
    await page.setViewportSize({ width, height: width === 390 ? 844 : 980 });
    await go(0);
    await choose("agents");
    await expect(page.getByText("Combined research equity")).toBeVisible();
    await page.locator(".plot").focus();
    await page.keyboard.press("Home");
    await page.locator(".plot").press("Enter");
    await expect(page.locator(".evidence")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.locator(".metrics")).toBeVisible();
    await page.locator("h1").click();
    await shot(key + "mission");
    await page
      .locator("header")
      .screenshot({ path: "screens/" + key + "selector.png" });
    await btn("Filters").click();
    await page.getByLabel("Reporting clock").selectOption("Simulation");
    await page.getByLabel("Reporting period").selectOption("Today");
    await expect(page.locator(".metrics")).toBeVisible();
    await page
      .locator("#productivity")
      .evaluate((e) =>
        window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 125),
      );
    await shot(key + "productivity");
    await go(1);
    await expect(page.getByText("Agent Debate", { exact: true })).toBeVisible();
    await shot(key + "agents");
    await expect(selector).toHaveValue("agents");
    await page
      .getByText("Agent Debate", { exact: true })
      .evaluate((e) => window.scrollBy(0, e.getBoundingClientRect().top - 135));
    await shot(key + "debate");
    await go(2);
    await choose("simulate");
    await expect(page.getByText("Order lifecycle")).toBeVisible();
    await shot(key + "floor");
    await go(3);
    await choose("portfolio");
    await expect(page.getByText("Holdings and concentration")).toBeVisible();
    await shot(key + "portfolio");
    await go(4);
    await shot(key + "capital");
    await page.locator("header .primary").click();
    await shot(key + "funds");
    await page.getByLabel("Amount", { exact: true }).fill("250");
    await page.getByLabel("Expires (local time)").fill("2031-02-01T10:00");
    await selector.selectOption("agents");
    await expect(page.getByLabel("Amount", { exact: true })).toHaveValue("250");
    await selector.selectOption("portfolio");
    await btn("Review funding").click();
    await expect(btn("Continue to broker")).toBeDisabled();
    await btn("Save local draft").click();
    await expect(page.locator("h1")).toHaveText("Capital Management");
    await btn("Cancel draft").last().click();
    await go(5);
    await expect(page.locator("table")).toBeVisible();
    await shot(key + "dividends");
    await go(6);
    await choose("simulate");
    await expect(page.getByText("Protection", { exact: true })).toBeVisible();
    await shot(key + "risk");
    await go(7);
    await choose("learn");
    await expect(page.getByText("Controlled acceptance fixture")).toBeVisible();
    await shot(key + "learning");
    await btn("Recorded experiments").click();
    await expect(page.locator(".library")).toBeVisible();
    for (const name of options)
      await expect(
        page.locator(".archiveEntry b").getByText(name, { exact: true }),
      ).toBeVisible();
    await shot(key + "recordings");
    await page
      .locator(".archiveEntry b")
      .getByText("Original Replay", { exact: true })
      .click();
    await expect(selector).toHaveValue("replay");
    await expect(page.locator("h1")).toHaveText("Trading Floor");
    await go(8);
    await page.locator(".prompt").first().click();
    await shot(key + "ask");
    await selector.selectOption("market-data");
    await expect(page.getByLabel("Research request")).toHaveValue(/KLM/);
    await expect(selector).toHaveValue("market-data");
    await go(9);
    await page.getByLabel(/Instrument and exchange/).fill("Meta");
    await page.getByLabel("Amount", { exact: true }).fill("100");
    await page.getByLabel(/Maximum budget/).fill("100");
    await page.getByLabel("Expires (local time)").fill("2031-02-02T10:00");
    await shot(key + "orders");
    await btn("Review instruction").click();
    await expect(btn("Confirm and execute")).toBeDisabled();
    await btn("Save local draft").click();
    await btn("Edit").click();
    await btn("Cancel draft").click();
    await go(10);
    await shot(key + "settings");
    await page.getByLabel("zone", { exact: true }).selectOption("UTC");
    await expect(page.locator("header")).toContainText("UTC");
    await page.reload();
    await expect(page.getByLabel("zone", { exact: true })).toHaveValue("UTC");
    await expect(selector).toHaveValue("market-data");
    await page
      .getByLabel("zone", { exact: true })
      .selectOption("Europe/Amsterdam");
  }
  for (const width of [320, 768, 1024, 1280]) {
    await page.setViewportSize({ width, height: 820 });
    await go(0);
    await choose("agents");
    for (let i = 0; i < pages.length; i++) {
      await go(i);
      const kind = [
        "agents",
        "agents",
        "simulate",
        "portfolio",
        "portfolio",
        "portfolio",
        "simulate",
        "learn",
        "learn",
        "learn",
        "learn",
      ][i];
      if ((await selector.inputValue()) !== kind)
        await selector.selectOption(kind);
      await expect(selector).toHaveValue(kind);
      await expect(page.locator("main section").first()).toBeVisible();
      await expect(page.locator("header .stop")).toBeInViewport();
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        "viewport " + width + " " + pages[i],
      ).toBeTruthy();
      await page.screenshot({ path: "layout/" + width + "-" + i + ".png" });
    }
    await go(0);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      "layout " + width,
    ).toBeTruthy();
    await expect(page.locator("header .stop")).toBeInViewport();
  }
  expect(errors).toEqual([]);
  await go(7);
  await btn("Start simulation").click();
  await expect(page.locator("header .stop")).toBeEnabled();
  await expect(page.locator("header")).toContainText("Running");
  await page.locator("header .stop").click();
  await expect(page.getByText(/Verified halt receipt/)).toBeVisible({
    timeout: 15000,
  });
  await page.reload();
  await expect(page.locator("header .stop")).toBeDisabled();
  await go(0);
  await choose("agents");
  await expect(page.locator(".metrics")).toBeVisible();
  await go(9);
  await shot("instruction-review");
  await btn("Confirm synthetic instruction").click();
  await btn("Authorize offline session").click();
  await expect(page.locator("header .stop")).toBeEnabled();
  await page.reload();
  await expect(page.locator(".unified")).toContainText("Emergency stopped", {
    timeout: 20000,
  });
  await go(0);
  await expect(page.locator(".unified")).toContainText("99.3468 USD");
  await go(4);
  await expect(page.locator(".unified")).toContainText("73.9740 USD");
  await go(5);
  await expect(page.locator(".unified")).toContainText("1.6132 USD");
  await go(8);
  await page.getByLabel("Research request").fill("Monitor PINE");
  await btn("Save research draft").click();
  await expect(page.getByText("Monitoring intent · buy")).toBeVisible();
  await shot("ask-evidence");
  await btn("Cancel draft").last().click();
  for (const n of [0, 1, 4, 5, 9, 10]) {
    await go(n);
    await page.screenshot({ path: "screens/unified-" + n + ".png" });
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await go(0);
  await shot("mobile-unified");
  await go(10);
  await btn("Sign out").click();
  await expect(page.getByLabel("Owner password")).toBeVisible();
  expect(errors).toEqual([]);
  await page.getByLabel("Owner password").fill(process.env.MAD_BROWSER_FIXTURE);
  await btn("Sign in").click();
  await expect(page.locator("header")).toBeVisible();
  await page.context().clearCookies();
  await expect(page.getByLabel("Owner password")).toBeVisible();
  expect(errors.every((e) => e.endsWith(" 401"))).toBeTruthy();
});
