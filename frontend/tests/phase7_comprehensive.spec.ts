import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

function findDatasetImages(): { primary: string; alternate: string } {
  const gcnDir = path.resolve(process.cwd(), "..", "datasets", "HandloomGCN", "Our_Handloom_Dataset");
  const nlDir = path.resolve(process.cwd(), "..", "datasets", "Neural-Loom", "saree body");
  const walk = (dir: string, minSize: number, maxSize: number): string[] => {
    const out: string[] = [];
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) out.push(...walk(full, minSize, maxSize));
      else if (
        entry.name.toLowerCase().endsWith(".jpg") &&
        fs.statSync(full).size > minSize &&
        fs.statSync(full).size < maxSize
      ) {
        out.push(full);
      }
    }
    return out;
  };
  const gcn = walk(gcnDir, 30_000, 2_000_000);
  const nl = walk(nlDir, 30_000, 2_000_000);
  if (!gcn.length || !nl.length) throw new Error("Required dataset test images missing");
  return { primary: gcn[0], alternate: nl[0] };
}

test.describe("WeaveID Phase 7 — Comprehensive Integration, Security, CV & Responsive Suite", () => {
  test("Responsive viewports (360px, 390px, 768px, 1280px, 1920px), zero 404/500 console errors, reduced-motion carousel, session persistence & full workflows", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    const failedApiRequests: string[] = [];
    page.on("pageerror", (err) => consoleErrors.push(`pageerror: ${err.message}`));
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("response", (res) => {
      if (res.status() >= 500 || (res.url().includes("/favicon") && res.status() >= 400)) {
        failedApiRequests.push(`${res.status()} ${res.url()}`);
      }
    });

    const { primary, alternate } = findDatasetImages();

    // 1. Check horizontal overflow across mobile/tablet/desktop viewports on Landing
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
      const hasOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth + 1,
      );
      expect(hasOverflow, `Horizontal overflow detected at viewport ${vp.width}x${vp.height}`).toBe(false);
    }

    // 2. Security: Production bundle must contain zero Lyzr secrets
    const distAssets = path.resolve(process.cwd(), "dist", "assets");
    if (fs.existsSync(distAssets)) {
      for (const f of fs.readdirSync(distAssets)) {
        if (f.endsWith(".js")) {
          const jsContent = fs.readFileSync(path.join(distAssets, f), "utf8");
          expect(jsContent).not.toContain("LYZR_API_KEY");
          expect(jsContent).not.toContain("studio.lyzr.ai/v3");
        }
      }
    }

    // 3. Seller Full Journey: Register -> Chat -> Photo AI -> 13-Step Product (10 x INR 3500) -> Pricing Check -> Publish -> Match -> Register Swatch
    await page.setViewportSize({ width: 1280, height: 720 });
    const uid = Date.now();
    const sellerEmail = `p7_seller_${uid}@weaveid.in`;
    const buyerEmail = `p7_buyer_${uid}@weaveid.in`;

    await page.goto("/register?role=artisan");
    await page.locator("#reg-name").fill("Keshav P7 Weaver");
    await page.locator("#reg-email").fill(sellerEmail);
    await page.locator("#reg-pw").fill("StrongPassword!123");
    await page.locator("#reg-state").fill("Odisha");
    await page.locator("#reg-place").fill("Bargarh");
    await page.getByRole("button", { name: /Register as Seller/i }).click();
    await expect(page).toHaveURL(/\/seller$/);

    // Session persistence across reload + Check 360px Seller mobile overflow
    await page.reload();
    await expect(page).toHaveURL(/\/seller$/);
    await page.setViewportSize({ width: 360, height: 740 });
    const sellerMobileOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth + 1,
    );
    expect(sellerMobileOverflow).toBe(false);
    await page.setViewportSize({ width: 1280, height: 720 });

    // Create 10 x 3500 product with photo & pricing calculation
    await page.goto("/seller/products/new");
    const slots = [
      "P7 Sambalpuri Demonstration Saree",
      "Saree",
      "Cotton",
      "Sambalpuri Ikat",
      "10",
      "Maroon & Ivory",
      "2200",
      "3500",
      "3100",
      "10",
      "14",
      "Odisha",
      "unverified",
    ];
    for (const val of slots) {
      await page.locator("form input").first().fill(val);
      await page.getByRole("button", { name: "Next Step" }).click();
    }
    await page.locator('input[type="file"]').first().setInputFiles(primary);
    await page.getByRole("button", { name: /^Save Draft$/i }).click();
    await expect(page.getByText(/Draft #\d+ saved/i)).toBeVisible();
    await page.getByRole("button", { name: /^Publish Product$/i }).click();
    await expect(page).toHaveURL(/\/seller\/products$/);

    // Match eligible buyers
    await page.getByRole("link", { name: /Find Buyers/i }).first().click();
    await page.getByRole("button", { name: /Match Buyers Now/i }).click();
    await expect(page.getByText(/Score/i).first()).toBeVisible();

    // Register cloth fingerprint swatch on /verify
    await page.goto("/verify");
    await page.locator("select").first().selectOption({ index: 1 });
    await page.locator('input[type="file"]').nth(1).setInputFiles(primary);
    await page.getByRole("button", { name: /Register Fabric Fingerprint/i }).click();
    await expect(page.getByText(/Registered fabric fingerprint #/i)).toBeVisible();

    await page.getByRole("link", { name: /Back to Seller Portal/i }).click();
    await page.getByRole("button", { name: "Logout" }).click();

    // 4. Buyer Full Journey: Register -> Reduced Motion Carousel Check -> Cart -> Negotiation -> Order -> Confirm -> Fund Escrow -> Milestone -> Verify Centre Outcomes
    await page.goto("/register?role=buyer");
    await page.locator("#reg-name").fill("Meera P7 Buyer");
    await page.locator("#reg-email").fill(buyerEmail);
    await page.locator("#reg-pw").fill("StrongPassword!123");
    await page.locator("#reg-state").fill("Karnataka");
    await page.locator("#reg-place").fill("Bengaluru");
    await page.getByRole("button", { name: /Register as Buyer/i }).click();
    await expect(page).toHaveURL(/\/buyer$/);

    // Check 360px Buyer mobile overflow
    await page.setViewportSize({ width: 360, height: 740 });
    const buyerMobileOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth + 1,
    );
    expect(buyerMobileOverflow).toBe(false);
    await page.setViewportSize({ width: 1280, height: 720 });

    // Reduced-motion media pauses slideshow automatically
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/buyer");
    const firstHero = await page.getByTestId("hero-slide-title").textContent();
    await page.waitForTimeout(2300);
    expect(await page.getByTestId("hero-slide-title").textContent()).toBe(firstHero);
    await page.emulateMedia({ reducedMotion: "no-preference" });

    // Buyer adds product to cart & checks out 10 sarees @ 3500 = INR 35,000
    await page.goto("/buyer/catalogue");
    await page.getByRole("button", { name: /Purchasable Artisan Listings/i }).click();
    await page.getByText("P7 Sambalpuri Demonstration Saree").first().click();
    await page.locator('input[type="number"]').first().fill("10");
    await page.getByRole("button", { name: /Add to Cart/i }).click();
    await page.goto("/buyer/cart");
    await expect(page.getByText(/35,000/).first()).toBeVisible();
    await page.getByRole("button", { name: /Initiate Order Checkout/i }).click();
    await expect(page).toHaveURL(/\/buyer\/orders\/\d+/);
    const orderUrl = page.url();

    // Buyer logs out -> Seller confirms order -> Buyer creates & funds simulated escrow -> Seller uploads Milestone 1 -> Buyer accepts & releases
    await page.getByRole("button", { name: "Logout" }).click();
    await expect(page).toHaveURL(/\/(login)?$/);
    await page.goto("/login");
    await page.locator("#login-email").fill(sellerEmail);
    await page.locator("#login-password").fill("StrongPassword!123");
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/seller$/);
    await page.goto("/seller/orders");
    await page.getByRole("button", { name: /Confirm Order/i }).first().click();
    await expect(page.getByText(/CONFIRMED/i).first()).toBeVisible();
    await page.getByRole("button", { name: "Logout" }).click();
    await expect(page).toHaveURL(/\/(login)?$/);

    await page.goto("/login");
    await page.locator("#login-email").fill(buyerEmail);
    await page.locator("#login-password").fill("StrongPassword!123");
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/buyer$/);
    await page.goto(orderUrl);
    await page.getByRole("button", { name: /Create Simulated Escrow/i }).click();
    await page.getByRole("button", { name: /Simulate Fund/i }).click();
    await expect(page.getByText(/FUNDED/i).first()).toBeVisible();
    // Verify 5% commission = 1,750 shown clearly
    await expect(page.getByText(/1,750/).first()).toBeVisible();

    // Seller uploads Milestone 1 evidence & dispatches parcel with Fingerprint
    await page.getByRole("button", { name: "Logout" }).click();
    await expect(page).toHaveURL(/\/(login)?$/);
    await page.goto("/login");
    await page.locator("#login-email").fill(sellerEmail);
    await page.locator("#login-password").fill("StrongPassword!123");
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/seller$/);
    await page.goto("/seller/orders");
    await page.getByRole("link", { name: /Milestone Evidence/i }).first().click();
    await page.getByPlaceholder("Progress note...").first().fill("Pure cotton yarn batch proof");
    await page.getByRole("button", { name: /Upload Evidence/i }).first().click();
    await expect(page.getByText(/EVIDENCE_SUBMITTED/i).first()).toBeVisible();

    await page.goto("/seller/orders");
    await page.getByLabel("Attach Fabric Fingerprint").first().selectOption({ index: 1 });
    await page.getByRole("button", { name: /Dispatch Order/i }).first().click();
    await expect(page.getByText(/Dispatched/i).first()).toBeVisible();
    await page.getByRole("button", { name: "Logout" }).click();
    await expect(page).toHaveURL(/\/(login)?$/);

    // Buyer confirms parcel receipt -> verifies duplicate & different cloth on /verify -> technical metrics hidden by default
    await page.goto("/login");
    await page.locator("#login-email").fill(buyerEmail);
    await page.locator("#login-password").fill("StrongPassword!123");
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/buyer$/);
    await page.goto(orderUrl);
    await page.getByRole("button", { name: /Confirm Receipt of Cloth/i }).click();
    await page.getByRole("link", { name: /Verify Received Cloth/i }).click();
    await expect(page).toHaveURL(/\/verify/);

    // Same-image duplicate detection
    await page.locator('input[type="file"]').nth(1).setInputFiles(primary);
    await page.getByRole("button", { name: /Verify Fabric Photo/i }).click();
    await expect(page.getByText(/POSSIBLE_REUSED_IMAGE/i).first()).toBeVisible();
    // Technical metrics must remain hidden by default!
    await expect(page.getByText(/RANSAC Inliers:/i)).toHaveCount(0);
    await page.getByRole("button", { name: /Show Advanced Details/i }).click();
    await expect(page.getByText(/RANSAC Inliers:/i)).toBeVisible();

    // Different fabric comparison -> MISMATCH
    await page.locator('input[type="file"]').nth(1).setInputFiles(alternate);
    await page.getByRole("button", { name: /Verify Fabric Photo/i }).click();
    await expect(page.getByText(/MISMATCH/i).first()).toBeVisible();

    expect(consoleErrors, `Console errors observed: ${consoleErrors.join(" | ")}`).toEqual([]);
    expect(failedApiRequests, `Server/favicon errors: ${failedApiRequests.join(" | ")}`).toEqual([]);

    // Token expiration / tampering -> clean 401 rejection & redirect to /login
    await page.evaluate(() => localStorage.setItem("weaveid_jwt", "tampered.invalid.jwt"));
    await page.goto("/buyer/orders");
    await expect(page).toHaveURL(/\/login$/);
  });
});
