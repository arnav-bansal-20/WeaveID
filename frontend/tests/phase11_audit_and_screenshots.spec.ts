import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

test.describe("Phase 11: Responsive Audit (360-1920px), Zero Errors & Real UI Screenshots", () => {
  test("Verify all 5 viewports, capture real screenshots for Word docs, and test zero console/500 errors", async ({ page }) => {
    const outDir = path.resolve(process.cwd(), "docs_assets", "screenshots");
    const resolvedOut = fs.existsSync(path.resolve(process.cwd(), "frontend"))
      ? outDir
      : path.resolve(process.cwd(), "..", "docs_assets", "screenshots");
    fs.mkdirSync(resolvedOut, { recursive: true });

    const consoleErrors: string[] = [];
    const failedResponses: string[] = [];
    page.on("pageerror", (err) => consoleErrors.push(err.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("response", (res) => {
      if (res.status() >= 500) failedResponses.push(`${res.status()} ${res.url()}`);
    });

    // 1. Check all 5 viewports for zero horizontal overflow on Landing
    for (const vp of [
      { width: 360, height: 740 },
      { width: 390, height: 844 },
      { width: 768, height: 1024 },
      { width: 1280, height: 720 },
      { width: 1920, height: 1080 },
    ]) {
      await page.setViewportSize(vp);
      await page.goto("/");
      await expect(page.getByRole("heading", { name: /Direct Commerce Between Indian Weavers/i })).toBeVisible();
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
      expect(overflow, `Overflow at ${vp.width}x${vp.height}`).toBe(false);
    }

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto("/");
    await page.screenshot({ path: path.join(resolvedOut, "01_landing_desktop.png"), fullPage: false });

    // 2. Register Buyer & capture Buyer screenshots
    const uid = Date.now();
    await page.goto("/register?role=buyer");
    await page.locator("#reg-name").fill("Doc Audit Buyer");
    await page.locator("#reg-email").fill(`doc_buyer_${uid}@weaveid.in`);
    await page.locator("#reg-pw").fill("StrongPassword!123");
    await page.getByRole("button", { name: /Register as Buyer/i }).click();
    await expect(page).toHaveURL(/\/buyer$/);
    await page.waitForTimeout(600);
    await page.screenshot({ path: path.join(resolvedOut, "02_buyer_home_desktop.png"), fullPage: false });

    // 360px mobile overflow + screenshot
    await page.setViewportSize({ width: 360, height: 740 });
    await page.waitForTimeout(300);
    const buyerMobileOverflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    expect(buyerMobileOverflow).toBe(false);
    await page.screenshot({ path: path.join(resolvedOut, "08_buyer_mobile_360.png"), fullPage: false });

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto("/buyer/catalogue?collection=everyday_sarees");
    await expect(page.getByText("Plain cotton saree")).toBeVisible();
    await page.screenshot({ path: path.join(resolvedOut, "03_buyer_everyday_sarees.png"), fullPage: false });

    await page.goto("/buyer/catalogue/W003");
    await expect(page.getByTestId("ai-active-context")).toContainText("W003");
    await page.screenshot({ path: path.join(resolvedOut, "04_buyer_catalogue_w003_ai.png"), fullPage: false });

    await page.goto("/verify");
    await expect(page.getByRole("heading", { name: /Fabric Verification Centre/i })).toBeVisible();
    await page.screenshot({ path: path.join(resolvedOut, "07_verification_centre.png"), fullPage: false });

    // 3. Switch to Seller & capture Seller screenshots + check 360px Seller overflow
    await page.evaluate(() => localStorage.clear());
    await page.goto("/register?role=artisan");
    await page.locator("#reg-name").fill("Doc Audit Weaver");
    await page.locator("#reg-email").fill(`doc_seller_${uid}@weaveid.in`);
    await page.locator("#reg-pw").fill("StrongPassword!123");
    await page.getByRole("button", { name: /Register as Seller/i }).click();
    await expect(page).toHaveURL(/\/seller$/);
    await page.waitForTimeout(500);
    await page.screenshot({ path: path.join(resolvedOut, "05_seller_home_desktop.png"), fullPage: false });

    await page.setViewportSize({ width: 360, height: 740 });
    await page.waitForTimeout(200);
    const sellerMobileOverflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    expect(sellerMobileOverflow).toBe(false);

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto("/seller/products/new");
    await expect(page.getByRole("heading", { name: /Sell a Product/i })).toBeVisible();
    await page.screenshot({ path: path.join(resolvedOut, "06_seller_create_product.png"), fullPage: false });

    expect(consoleErrors, `Browser console errors: ${consoleErrors.join("; ")}`).toEqual([]);
    expect(failedResponses, `Server 5xx errors: ${failedResponses.join("; ")}`).toEqual([]);
  });
});
