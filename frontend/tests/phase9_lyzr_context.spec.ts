import { expect, test } from "@playwright/test";

test.describe("Phase 9: Role-Aware AI Context, Quick Actions & Session Isolation", () => {
  test("Buyer W003 -> W001 context payload, quick actions, session reset, and Seller context", async ({ page }) => {
    const emailSuffix = `${Date.now()}_${Math.floor(Math.random() * 1000)}`;
    const chatRequests: Array<Record<string, unknown>> = [];

    // Intercept /api/chat and /api/chat/tool-action to inspect exact browser payloads cleanly
    await page.route("**/api/chat", async (route) => {
      if (route.request().method() === "POST") {
        const body = route.request().postDataJSON() as Record<string, unknown>;
        chatRequests.push(body);
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            session_id: `mock_sess_${body.catalogue_id || body.product_id || "gen"}_${chatRequests.length}`,
            agent_id: "6b10f5b24ff17e921e241164",
            reply: `Verified reply for page=${String(body.current_page)} cat=${String(body.catalogue_id)} prod=${String(body.product_id)}`,
            http_status: 200,
            latency_ms: 42,
            context_label: `${String(body.catalogue_id || body.product_id || "General")}`,
            context_fields: body.catalogue_id ? ["catalogue_item", "current_page", "buyer_account"] : ["current_page"],
            tools_called: body.catalogue_id ? ["lookup_catalogue_item"] : [],
            correlation_id: `wid_e2e_${chatRequests.length}`,
          }),
        });
        return;
      }
      await route.continue();
    });

    await page.route("**/api/chat/diagnostics*", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          {
            correlation_id: "wid_e2e_1",
            timestamp: new Date().toISOString(),
            user_role: "buyer",
            agent_id: "6b10f5b24ff17e921e241164",
            channel: "core_chat",
            session_id: "mock_sess_W003_1",
            current_page: "buyer-catalogue-detail",
            selected_product_id: null,
            selected_catalogue_id: "W003",
            selected_order_id: null,
            selected_escrow_id: null,
            selected_fingerprint_id: null,
            selected_verification_id: null,
            context_fields_included: ["catalogue_item", "current_page", "buyer_account"],
            backend_tools_called: ["lookup_catalogue_item"],
            lyzr_http_status: 200,
            latency_ms: 42,
            source_mode: "backend_tool_with_core",
          },
        ]),
      });
    });

    // 1. Register & login as Buyer
    await page.goto("/register?role=buyer");
    await page.locator("#reg-name").fill("E2E Buyer");
    await page.locator("#reg-email").fill(`e2e_buyer_${emailSuffix}@weaveid.in`);
    await page.locator("#reg-pw").fill("StrongPassword!123");
    await page.getByRole("button", { name: /Register as Buyer/i }).click();
    await expect(page).toHaveURL(/\/buyer/);

    // 2. Open Catalogue W003 directly
    await page.goto("/buyer/catalogue/W003");
    await expect(page.getByTestId("ai-active-context")).toContainText("W003");
    await expect(page.getByTestId("ai-active-context")).toContainText("Arunachal Pradesh");

    // Verify contextual buyer clothing quick actions (NO Escrow button on style reference!)
    await expect(page.getByRole("button", { name: /Tell Me About This Cloth/i })).toBeVisible();
    await expect(page.getByRole("button", { name: /Explain Its Price/i })).toBeVisible();
    await expect(page.getByRole("button", { name: /Find Similar Clothes/i })).toBeVisible();
    await expect(page.getByRole("button", { name: /Find Sellers/i })).toBeVisible();
    await expect(page.getByRole("button", { name: /Check Payment \/ Escrow Status/i })).toHaveCount(0);

    // Ask "Which state makes this?" and verify W003 payload
    await page.getByPlaceholder(/Ask/i).fill("Which state makes this?");
    await page.getByRole("button", { name: /Send/i }).click();
    await expect.poll(() => chatRequests.length).toBeGreaterThanOrEqual(1);
    expect(chatRequests[0].catalogue_id).toBe("W003");
    expect(chatRequests[0].current_page).toBe("buyer-catalogue-detail");
    expect(chatRequests[0].session_id).toBeNull();

    // Open Dev Diagnostics drawer
    await page.getByRole("button", { name: /Dev Diagnostics/i }).click();
    await expect(page.getByTestId("ai-diagnostics-panel")).toBeVisible();
    await expect(page.getByTestId("ai-diagnostics-panel")).toContainText("wid_e2e_1");

    // 3. Switch to W001 -> session must reset, old W003 chat cleared, W001 payload sent
    await page.goto("/buyer/catalogue/W001");
    await expect(page.getByTestId("ai-active-context")).toContainText("W001");
    await expect(page.getByTestId("ai-active-context")).toContainText("Andhra Pradesh");
    await expect(page.getByText("Which state makes this?")).toHaveCount(0);

    await page.getByPlaceholder(/Ask/i).fill("What is the price of this?");
    await page.getByRole("button", { name: /Send/i }).click();
    await expect.poll(() => chatRequests.length).toBeGreaterThanOrEqual(2);
    expect(chatRequests[1].catalogue_id).toBe("W001");
    expect(chatRequests[1].session_id).toBeNull();

    // 4. Verify Verification Centre contextual quick actions
    await page.goto("/verify");
    await expect(page.getByRole("button", { name: /How to Take a Photo/i })).toBeVisible();
    await expect(page.getByTestId("ai-active-context")).toContainText("Fabric Verification Centre");

    // 5. Clear session & register as Seller -> verify Seller quick actions ("How Much Money Received?")
    await page.evaluate(() => localStorage.clear());
    await page.goto("/register?role=artisan");
    await page.locator("#reg-name").fill("E2E Artisan");
    await page.locator("#reg-email").fill(`e2e_seller_${emailSuffix}@weaveid.in`);
    await page.locator("#reg-pw").fill("StrongPassword!123");
    await page.getByRole("button", { name: /Register as Seller/i }).click();
    await expect(page).toHaveURL(/\/seller/);
    await expect(page.getByRole("button", { name: /How Much Money Received/i })).toBeVisible();
    await expect(page.getByTestId("ai-active-context")).toContainText("Seller Business & Voice Workspace");
  });
});
