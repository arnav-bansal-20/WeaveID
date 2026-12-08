import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

test.describe("Phase 10: Catalogue Restoration, 2s Slideshow & Two-Session Seller-to-Buyer Sync", () => {
  test("123 catalogue items, Everyday Sarees (W091-W099), 2s slideshow & dual-session Seller->Buyer sync", async ({ browser }) => {
    const suffix = `${Date.now()}_${Math.floor(Math.random() * 1000)}`;
    const sellerContext = await browser.newContext();
    const buyerContext = await browser.newContext();
    const sellerPage = await sellerContext.newPage();
    const buyerPage = await buyerContext.newPage();

    // Intercept buyer /api/chat cleanly so AI context assertion doesn't burn Lyzr credits
    const chatPayloads: Array<Record<string, unknown>> = [];
    await buyerPage.route("**/api/chat", async (route) => {
      if (route.request().method() === "POST") {
        const body = route.request().postDataJSON() as Record<string, unknown>;
        chatPayloads.push(body);
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            session_id: `sync_sess_${chatPayloads.length}`,
            agent_id: "6b10f5b24ff17e921e241164",
            reply: `Context received for product_id=${String(body.product_id)}`,
            http_status: 200,
            latency_ms: 25,
            context_label: `Product #${String(body.product_id)}`,
            context_fields: ["product", "current_page", "buyer_account"],
            tools_called: ["lookup_product"],
            correlation_id: `wid_sync_${chatPayloads.length}`,
          }),
        });
        return;
      }
      await route.continue();
    });

    // 1. Register Seller & Buyer in separate browser sessions
    await sellerPage.goto("/register?role=artisan");
    await sellerPage.locator("#reg-name").fill("DualSync Weaver");
    await sellerPage.locator("#reg-email").fill(`dualseller_${suffix}@weaveid.in`);
    await sellerPage.locator("#reg-pw").fill("StrongPassword!123");
    await sellerPage.getByRole("button", { name: /Register as Seller/i }).click();
    await expect(sellerPage).toHaveURL(/\/seller$/);

    await buyerPage.goto("/register?role=buyer");
    await buyerPage.locator("#reg-name").fill("DualSync Buyer");
    await buyerPage.locator("#reg-email").fill(`dualbuyer_${suffix}@weaveid.in`);
    await buyerPage.locator("#reg-pw").fill("StrongPassword!123");
    await buyerPage.getByRole("button", { name: /Register as Buyer/i }).click();
    await expect(buyerPage).toHaveURL(/\/buyer$/);

    // 2. Verify Buyer 2-second Hero Slideshow & Everyday Sarees collection
    const slideBefore = await buyerPage.getByTestId("hero-slide-title").innerText();
    await expect(buyerPage.getByTestId("hero-slide-title")).not.toHaveText(slideBefore, { timeout: 6000 });

    await buyerPage.goto("/buyer/catalogue?collection=everyday_sarees");
    await expect(buyerPage.getByText("Plain cotton saree")).toBeVisible();
    await expect(buyerPage.getByText("Striped saree")).toBeVisible();
    await buyerPage.getByRole("button", { name: /Reset/i }).click();
    await expect(buyerPage.getByRole("button", { name: /Reference Catalogue \(123\)/i })).toBeVisible();

    // Keep Buyer open on /buyer homepage to verify automatic live polling synchronization!
    await buyerPage.goto("/buyer");
    await expect(buyerPage.getByRole("heading", { name: /Newly Listed Products/i })).toBeVisible();

    // 3. Seller uploads photo & publishes a new advertisement on /seller/products/new
    const relImg = "assets/clothing/everyday/sarees/plain_cotton_saree.webp";
    const sampleImg = fs.existsSync(relImg)
      ? path.resolve(relImg)
      : path.resolve(process.cwd(), "..", relImg);
    await sellerPage.goto("/seller/products/new");

    const prodName = `Sync Live Saree ${suffix}`;
    const slotInputs: Array<{ step: number; val: string }> = [
      { step: 0, val: prodName },
      { step: 1, val: "Saree" },
      { step: 2, val: "Pure Silk" },
      { step: 3, val: "Sambalpuri Ikat" },
      { step: 4, val: "7" },
      { step: 5, val: "Maroon" },
      { step: 6, val: "2200" },
      { step: 7, val: "4200" },
      { step: 8, val: "3600" },
      { step: 9, val: "10" },
      { step: 10, val: "14" },
      { step: 11, val: "Odisha" },
    ];
    for (const s of slotInputs) {
      const box = sellerPage.locator("form input").first();
      await box.fill(s.val);
      await sellerPage.getByRole("button", { name: /Next Step/i }).click();
    }
    await sellerPage.locator("input[type='file']").first().setInputFiles(sampleImg);
    await expect(sellerPage.getByRole("button", { name: /^Publish Product$/i })).toBeVisible();
    await sellerPage.getByRole("button", { name: /^Publish Product$/i }).click();
    await expect(sellerPage).toHaveURL(/\/seller\/products$/);
    await expect(sellerPage.getByText(prodName)).toBeVisible();

    // 4. Already-open Buyer homepage automatically receives the new product via polling!
    const newCard = buyerPage.locator("article").filter({ hasText: prodName });
    await expect(newCard).toBeVisible({ timeout: 12_000 });
    await expect(newCard.getByText(/₹4,200/)).toBeVisible();
    await expect(newCard.getByText(/Available Stock: 7/)).toBeVisible();
    await expect(newCard.getByRole("link", { name: /View Details/i })).toBeVisible();
    await expect(newCard.getByRole("button", { name: /Add to Cart/i })).toBeVisible();
    await expect(newCard.getByRole("button", { name: /Buy Now/i })).toBeVisible();
    await expect(newCard.getByRole("link", { name: /Negotiate Price/i })).toBeVisible();
    await expect(newCard.getByRole("link", { name: /Ask AI/i })).toBeVisible();

    // Verify navigation to product detail page
    await newCard.getByRole("link", { name: prodName, exact: true }).click();
    await expect(buyerPage).toHaveURL(/\/buyer\/products\/\d+$/);
    const prodId = buyerPage.url().split("/").pop() || "";

    // Ask AI on product detail -> confirms product_id is passed
    await buyerPage.getByPlaceholder(/Ask/i).fill("Can I buy this?");
    await buyerPage.getByRole("button", { name: /^Send$/i }).click();
    await expect.poll(() => chatPayloads.length).toBeGreaterThanOrEqual(1);
    expect(Number(chatPayloads[0].product_id)).toBeGreaterThan(0);

    // Buyer submits negotiation offer
    await buyerPage.getByPlaceholder(/Offer INR/i).fill("4000");
    await buyerPage.getByRole("button", { name: /Submit Offer/i }).click();
    await expect(buyerPage.getByText(/Offer recorded/i)).toBeVisible();

    // 5. Seller sees buyer negotiation request, updates price & stock, then unpublishes
    await sellerPage.goto("/seller/negotiations");
    await expect(sellerPage.getByText(`Product #${prodId}`)).toBeVisible({ timeout: 10_000 });

    await sellerPage.goto("/seller/products");
    await sellerPage.getByRole("button", { name: /Edit Price \/ Stock/i }).first().click();
    await sellerPage.getByLabel(/Asking Price \(INR\)/i).fill("4800");
    await sellerPage.getByLabel(/Available Stock/i).fill("4");
    await sellerPage.getByRole("button", { name: /Save Changes/i }).click();
    await expect(sellerPage.getByText(`Updated ${prodName} price/stock!`)).toBeVisible();

    // Buyer page automatically reflects updated price (4800) and stock (4)
    await expect(buyerPage.getByText("₹4,800", { exact: true })).toBeVisible({ timeout: 12_000 });
    await expect(buyerPage.getByText("Available Stock: 4")).toBeVisible({ timeout: 12_000 });

    // Seller unpublishes -> Buyer page marks unavailable & /buyer removes it
    await sellerPage.getByRole("button", { name: /^Unpublish$/i }).first().click();
    await expect(buyerPage.getByText(/Listing Unavailable/i)).toBeVisible({ timeout: 12_000 });

    await buyerPage.goto("/buyer");
    await expect(buyerPage.getByText(prodName)).toHaveCount(0);

    await sellerContext.close();
    await buyerContext.close();
  });
});
