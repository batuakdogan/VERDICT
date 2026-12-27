import { test, expect } from "@playwright/test";
for (const mobile of [false, true])
  test(mobile ? "mobile" : "desktop", async ({ page, browser }) => {
    if (mobile) await page.setViewportSize({ width: 390, height: 844 });
    const btn = (name: string) =>
      page.getByRole("button", { name, exact: true });
    const nav = async (name: string) => {
      if (mobile) await btn("Toggle navigation").click();
      await page
        .locator("aside")
        .getByRole("button", { name, exact: true })
        .click();
    };
    const shot = async (name: string) => {
      await page.waitForTimeout(300);
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBeTruthy();
      await page.screenshot({
        path: "test-results/" + (mobile ? "mobile-" : "") + name + ".png",
      });
    };
    page.on("pageerror", (err) => console.log(err.message));
    page.on("response", (r) => {
      if (r.status() >= 400) console.log(r.status(), r.url());
    });
    await page.goto("/");
    await expect(page.locator(".threshold")).toHaveCount(1);
    await shot("landing");
    for (const days of [45, 60, 30]) {
      await btn(days + " days").click();
      await expect(page.locator(".margin")).toContainText(
        days === 30 ? "15 days over policy" : "Compliant",
      );
      await expect(btn(days + " days")).toHaveAttribute("aria-pressed", "true");
    }
    await btn("Explore a contract").press("Enter");
    await nav("Contracts");
    await expect(page.locator(".contract")).toHaveCount(3);
    await shot("contracts");
    await page
      .locator(".contract")
      .filter({ hasText: "SaaS Agreement" })
      .click();
    await expect(page.locator("#f-payment")).toContainText("Violation");
    await shot("review");
    await page.locator(".quote").first().click();
    await expect(page.locator(".passage.selected").first()).toContainText(
      "45 days",
    );
    await page.locator(".passage.selected").first().click();
    await nav("Playbooks");
    await shot("playbooks");
    await page.locator(".policy").filter({ hasText: "Payment terms" }).click();
    await page.getByLabel("Threshold in days").fill("60");
    await btn("Apply changes").click();
    await expect(page.locator(".content .success")).toContainText(
      "0 additional AI calls",
    );
    await btn("View review").click();
    await expect(page.locator("#f-payment")).toContainText("Compliant");
    await btn("correct").click();
    await page
      .getByLabel("Classification")
      .selectOption("REQUIRES_HUMAN_REVIEW");
    await page.getByLabel("Reason").fill("Check the first invoice exception.");
    await btn("Save decision").click();
    await btn("Create evaluation candidate").click();
    await expect(page.locator(".panel .success")).toContainText("Pending");
    await page.reload();
    await expect(page.locator(".panel .success")).toContainText("Pending");
    await shot("history");
    await nav("Evaluations");
    await page.getByRole("button", { name: /Unchanged/ }).click();
    await expect(page.locator(".case")).toHaveCount(38);
    await page.getByRole("button", { name: /Regressed/ }).click();
    await expect(page.getByText("No cases in this category.")).toBeVisible();
    await page.getByRole("button", { name: /Improved/ }).click();
    await expect(page.locator(".case")).toHaveCount(2);
    await page.locator(".content h1").scrollIntoViewIfNeeded();
    await shot("evaluations");
    await nav("Playground");
    await shot("playground");
    await expect(page.locator("fieldset")).toContainText(
      process.env.LIVE_TEST === "1"
        ? "Live Gemini enabled"
        : "Live inference disabled",
    );
    await page.getByRole("checkbox").check();
    await expect(btn("Compare v1 vs v2")).toBeEnabled();
    // Preserve the last local demo allowance on repeated visual checks.
    if (process.env.VISUAL_ONLY !== "1") {
      await btn("Compare v1 vs v2").click();
      await expect(
        page.getByText(
          process.env.LIVE_TEST === "1"
            ? "v2 · Live Gemini"
            : "v2 · Offline rules",
        ),
      ).toBeVisible();
    }
    const otherContext = await browser.newContext();
    const other = await otherContext.newPage();
    await other.goto("/#Review/saas");
    await expect(other.locator("#f-payment")).toContainText("Violation");
    await other.goto("/#Review%20History/saas");
    await expect(other.getByText(/No decisions yet/)).toBeVisible();
    for (const [client, days, count] of [
      [page, 60, 1],
      [other, 30, 0],
    ] as const) {
      const state = await client.evaluate(async () =>
        (await fetch("/api/v1/activity")).json(),
      );
      expect(state.latest.saas.policy.rules.payment.days).toBe(days);
      expect(state.events).toHaveLength(count);
      expect(
        state.events.filter((e: { candidate: boolean }) => e.candidate),
      ).toHaveLength(count);
    }
    await otherContext.close();
    await page.route("**/api/v1/playground", (route) =>
      route.fulfill({ status: 503, json: { error: "Provider unavailable" } }),
    );
    await btn("Analyze").click();
    await expect(page.locator("main").getByRole("alert")).toContainText(
      "Provider unavailable",
    );
    await expect(page.getByText(/Saved Gemini comparison/)).toBeVisible();
  });
