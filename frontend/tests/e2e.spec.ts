import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

function findDatasetJpg(dir: string): string | null {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      const found = findDatasetJpg(full);
      if (found) return found;
    } else if (entry.name.toLowerCase().endsWith(".jpg") && fs.statSync(full).size > 40_000) {
      return full;
    }
  }
  return null;
}

test.describe("WeaveID Phase 6 Full-Stack E2E (Buyer, Seller, Slideshow, Auth, Verify, Escrow)", () => {
  test("Landing, Language Switcher, Buyer & Seller Registration Redirect, Role Protection & Catalogue Slideshow", async ({ page, isMobile }) => {
    page.on("pageerror", (err) => console.log("BROWSER_PAGEERROR:", err.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") console.log("BROWSER_CONSOLE_ERR:", msg.text());
    });
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Direct Commerce Between Indian Weavers/i })).toBeVisible();

    // Language switcher translates UI labels (e.g. Hindi)
    await page.getByLabel("Select interface and AI language").selectOption("hi");
    await expect(page.getByRole("link", { name: /लॉग इन/i })).toBeVisible();
    await page.getByLabel("Select interface and AI language").selectOption("en");

    // 1. Register Seller (maps to artisan -> redirects to /seller)
    const suffix = Date.now();
    const sellerEmail = `pw_seller_${suffix}@weaveid.in`;
    const buyerEmail = `pw_buyer_${suffix}@weaveid.in`;

    await page.goto("/register?role=artisan");
    await page.locator("#reg-name").fill("Ramesh Sambalpuri Weaver");
    await page.locator("#reg-email").fill(sellerEmail);
    await page.locator("#reg-pw").fill("StrongPassword!123");
    await page.locator("#reg-state").fill("Odisha");
    await page.locator("#reg-place").fill("Bargarh");
    await page.getByRole("button", { name: /Register as Seller/i }).click();

    await expect(page).toHaveURL(/\/seller$/);
    await expect(page.getByRole("heading", { name: /Namaste, Ramesh Sambalpuri Weaver/i })).toBeVisible();

    // Role protection: Seller cannot stay on /buyer
    await page.goto("/buyer");
    await expect(page).toHaveURL(/\/seller$/);

    // Check 6 Seller quick action buttons & mobile nav
    const qa = page.getByRole("region", { name: "Seller Quick Actions" });
    await expect(qa.getByRole("link", { name: /Sell a Product/i })).toBeVisible();
    await expect(qa.getByRole("link", { name: /Find Buyers/i })).toBeVisible();
    await expect(qa.getByRole("link", { name: /My Orders/i })).toBeVisible();
    await expect(qa.getByRole("link", { name: /My Money/i })).toBeVisible();
    await expect(qa.getByRole("link", { name: /Register Cloth/i })).toBeVisible();
    await expect(qa.getByRole("link", { name: /Approvals/i })).toBeVisible();
    if (isMobile) {
      await expect(page.getByRole("navigation", { name: "Mobile Seller Navigation" })).toBeVisible();
    }

    // Verify AI Assistant text conversation on Seller Home
    await page.getByPlaceholder(/Ask in your language/i).fill("Explain fair price for my saree");
    await page.getByRole("button", { name: "Send" }).click();
    await expect(page.getByText(/\[WeaveID Assistant\]/i)).toBeVisible();

    // Check voice-first product registration -> create draft product -> approve publish
    await page.goto("/seller/products/new");
    const answers = [
      "Sambalpuri Playwright Saree",
      "Saree",
      "Cotton",
      "Sambalpuri Ikat",
      "10",
      "Maroon & Ivory",
      "2200",
      "3500",
      "3000",
      "10",
      "14",
      "Odisha",
      "unverified",
    ];
    for (let i = 0; i < answers.length; i++) {
      const inp = page.locator("form input").first();
      await inp.fill(answers[i]);
      await page.getByRole("button", { name: "Next Step" }).click();
    }
    await page.getByRole("button", { name: /^Save Draft$/i }).click();
    await expect(page.getByText(/Draft #\d+ saved/i)).toBeVisible();
    await page.getByRole("button", { name: /^Publish Product$/i }).click();
    await expect(page).toHaveURL(/\/seller\/products$/);
    await expect(page.getByText("Sambalpuri Playwright Saree")).toBeVisible();

    // Register Fabric Fingerprint in shared /verify page using real high-res textile dataset image
    const dsDir = path.resolve(process.cwd(), "..", "datasets", "HandloomGCN");
    const sampleImg = findDatasetJpg(dsDir);
    expect(sampleImg).toBeTruthy();
    await page.goto("/verify");
    await page.locator("select").first().selectOption({ index: 1 });
    await page.locator('input[type="file"]').nth(1).setInputFiles(sampleImg!);
    await page.getByRole("button", { name: /Register Fabric Fingerprint/i }).click();
    await expect(page.getByText(/Registered fabric fingerprint #/i)).toBeVisible();

    // Return to Seller Portal -> Logout Seller -> Register Buyer -> Redirect to /buyer
    await page.getByRole("link", { name: /Back to Seller Portal/i }).click();
    await expect(page).toHaveURL(/\/seller$/);
    await expect(page.getByRole("heading", { name: /Namaste, Ramesh Sambalpuri Weaver/i })).toBeVisible();
    await page.getByRole("button", { name: "Logout" }).click();
    await expect(page).toHaveURL(/\/(login)?$/);

    await page.goto("/register?role=buyer");
    await page.locator("#reg-name").fill("Kalinga Buyer");
    await page.locator("#reg-email").fill(buyerEmail);
    await page.locator("#reg-pw").fill("StrongPassword!123");
    await page.locator("#reg-state").fill("Karnataka");
    await page.locator("#reg-place").fill("Bengaluru");
    await page.getByRole("button", { name: /Register as Buyer/i }).click();

    await expect(page).toHaveURL(/\/buyer$/);

    // Role protection: Buyer cannot access /seller
    await page.goto("/seller");
    await expect(page).toHaveURL(/\/buyer$/);

    // Verify 2,000ms automatic slideshow advances & controls pause it
    const slideTitle = page.getByTestId("hero-slide-title");
    await expect(slideTitle).toBeVisible();
    const firstTitle = await slideTitle.textContent();
    await page.waitForTimeout(2400);
    const secondTitle = await slideTitle.textContent();
    expect(secondTitle).not.toBe(firstTitle);

    await page.getByRole("button", { name: /Pause slideshow/i }).click();
    await expect(page.getByRole("button", { name: /Resume slideshow/i })).toBeVisible();

    // Verify Catalogue reference items, DB INR prices, clickable detail page & live image rendering
    await page.goto("/buyer/catalogue");
    await expect(page.getByText(/Reference Catalogue \(123\)/i)).toBeVisible();
    await expect(page.getByText(/₹/).first()).toBeVisible();
    const firstImgOk = await page.locator("a img").first().evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0);
    expect(firstImgOk).toBe(true);

    // Click first catalogue card -> opens /buyer/catalogue/W001 -> verify zoom, pricing source, refresh & browser back
    await page.locator('a[href^="/buyer/catalogue/W"]').first().click();
    await expect(page).toHaveURL(/\/buyer\/catalogue\/W\d+/);
    await expect(page.getByRole("button", { name: /Zoom image/i })).toBeVisible();
    await page.getByRole("button", { name: /Zoom image/i }).click();
    await expect(page.getByRole("button", { name: /Reset zoom/i })).toBeVisible();
    await page.reload();
    await expect(page).toHaveURL(/\/buyer\/catalogue\/W\d+/);
    await expect(page.getByText(/Related Clothing Styles/i)).toBeVisible();
    await page.goBack();
    await expect(page).toHaveURL(/\/buyer\/catalogue$/);

    // Switch to Purchasable Artisan Listings -> Open Sambalpuri Playwright Saree -> Create Order
    await page.getByRole("button", { name: /Purchasable Artisan Listings/i }).click();
    await page.getByText("Sambalpuri Playwright Saree").first().click();
    await expect(page).toHaveURL(/\/buyer\/products\/\d+/);
    await expect(page.getByText(/Seller:/i).first()).toBeVisible();
    await page.getByRole("button", { name: /Request Order/i }).click();
    await expect(page).toHaveURL(/\/buyer\/orders\/\d+/);

    // Buyer verifies Seller-private fields are NOT shown anywhere on product or order pages
    await expect(page.getByText("production_cost_paise")).toHaveCount(0);

    // Buyer AI Assistant chat & Photo upload analyze-image endpoint
    await page.goto("/buyer/assistant");
    await page.locator('input[type="file"]').setInputFiles(sampleImg!);
    await expect(page.getByText(/Photo received|WeaveID Assistant/i).first()).toBeVisible();

    // Buyer logs out -> Seller logs in to confirm the DRAFT order -> Buyer logs back in -> creates & funds escrow
    await page.getByRole("button", { name: "Logout" }).click();
    await expect(page).toHaveURL(/\/(login)?$/);

    await page.goto("/login");
    await page.locator("#login-email").fill(sellerEmail);
    await page.locator("#login-password").fill("StrongPassword!123");
    await page.getByRole("button", { name: /Sign In|Login|Log In/i }).click();
    await expect(page).toHaveURL(/\/seller$/);

    await page.goto("/seller/orders");
    await expect(page.getByRole("button", { name: /Confirm Order/i }).first()).toBeVisible();
    await page.getByRole("button", { name: /Confirm Order/i }).first().click();
    await expect(page.getByText(/CONFIRMED/i).first()).toBeVisible();

    await page.getByRole("button", { name: "Logout" }).click();
    await expect(page).toHaveURL(/\/(login)?$/);

    await page.goto("/login");
    await page.locator("#login-email").fill(buyerEmail);
    await page.locator("#login-password").fill("StrongPassword!123");
    await page.getByRole("button", { name: /Sign In|Login|Log In/i }).click();
    await expect(page).toHaveURL(/\/buyer$/);

    await page.goto("/buyer/orders");
    await expect(page.getByRole("button", { name: /Create Escrow/i }).first()).toBeVisible();
    await page.getByRole("button", { name: /Create Escrow/i }).first().click();
    await expect(page.getByRole("link", { name: /Escrow Timeline/i }).first()).toBeVisible();
    await page.getByRole("link", { name: /Escrow Timeline/i }).first().click();
    await expect(page.getByRole("button", { name: /Simulate Fund/i })).toBeVisible();
    await page.getByRole("button", { name: /Simulate Fund/i }).click();
    await expect(page.getByText(/FUNDED/i).first()).toBeVisible();
  });
});
