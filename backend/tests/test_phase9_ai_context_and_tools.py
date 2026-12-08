"""Automated regression tests for WeaveID role-aware AI context, tool connectivity, voice sync, and diagnostics."""

from __future__ import annotations

import io

from PIL import Image


def _reg_user(client, email: str, role: str, full_name: str) -> dict:
    res = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "full_name": full_name,
            "role": role,
            "preferred_language": "en",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _make_png_bytes(color: tuple[int, int, int] = (114, 47, 55)) -> bytes:
    im = Image.new("RGB", (96, 96), color)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def test_buyer_catalogue_w003_and_w001_context_switch(test_db_and_client):
    client, _sess, _settings = test_db_and_client
    buyer = _reg_user(client, "ctx_buyer@weaveid.in", "buyer", "Context Buyer")
    bh = _hdr(buyer["access_token"])

    # Ask about W003 (Adi woven skirt and blouse, Arunachal Pradesh)
    r1 = client.post(
        "/api/chat",
        headers=bh,
        json={
            "message": "Which state makes this?",
            "catalogue_id": "W003",
            "current_page": "buyer-catalogue-detail",
            "language": "en",
        },
    )
    assert r1.status_code == 200, r1.text
    d1 = r1.json()
    assert "catalogue_item" in d1["context_fields"]
    assert "current_page" in d1["context_fields"]
    assert "lookup_catalogue_item" in d1["tools_called"]
    assert "Arunachal Pradesh" in d1["reply"]
    assert "W003" in d1["reply"]
    assert '"directly_purchasable_as_selected_item": false' in d1["reply"]
    assert d1["correlation_id"].startswith("wid_")

    # Switch to W001 (Andhra Pradesh) with a fresh session (no bleed from W003)
    r2 = client.post(
        "/api/chat",
        headers=bh,
        json={
            "message": "What is the price of this?",
            "catalogue_id": "W001",
            "current_page": "buyer-catalogue-detail",
            "language": "en",
        },
    )
    assert r2.status_code == 200, r2.text
    d2 = r2.json()
    assert d2["session_id"] != d1["session_id"]
    assert "W001" in d2["reply"]
    assert "W003" not in d2["reply"]
    assert "Arunachal Pradesh" not in d2["reply"]
    assert "reference_price_inr" in d2["reply"]


def test_role_isolation_cost_privacy_and_tool_execution(test_db_and_client):
    client, _sess, _settings = test_db_and_client
    seller_a = _reg_user(client, "ctx_seller_a@weaveid.in", "artisan", "Weaver A")
    seller_b = _reg_user(client, "ctx_seller_b@weaveid.in", "artisan", "Weaver B")
    buyer = _reg_user(client, "ctx_buyer2@weaveid.in", "buyer", "Buyer Two")

    # Seller A creates a draft Sambalpuri Ikat Saree
    prod_res = client.post(
        "/api/products",
        headers=_hdr(seller_a["access_token"]),
        json={
            "name": "Handwoven Sambalpuri Ikat Saree",
            "clothing_category": "Saree",
            "fabric_material": "Silk",
            "textile_style": "Sambalpuri Ikat",
            "region": "Sambalpur, Odisha",
            "colour": "Maroon",
            "description": "Traditional woven border saree.",
            "manufacturing_claim": "handwoven",
            "production_cost_paise": 350000,
            "asking_price_paise": 620000,
            "minimum_acceptable_price_paise": 520000,
            "max_discount_pct": 10.0,
            "available_stock": 4,
            "production_time_days": 14,
            "catalogue_reference_id": "W003",
        },
    )
    assert prod_res.status_code == 201, prod_res.text
    pid = prod_res.json()["id"]

    # Unauthorized seller B & buyer cannot inspect draft product via AI chat
    assert (
        client.post(
            "/api/chat",
            headers=_hdr(seller_b["access_token"]),
            json={"message": "Inspect this product", "product_id": pid},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/chat",
            headers=_hdr(buyer["access_token"]),
            json={"message": "Inspect this product", "product_id": pid},
        ).status_code
        == 403
    )

    # Buyer cannot invoke seller-only AI tools
    assert (
        client.post(
            "/api/chat/tool-action",
            headers=_hdr(buyer["access_token"]),
            json={"action": "find_buyers", "product_id": pid},
        ).status_code
        == 403
    )

    # Seller runs Find Buyers tool-action on their product -> executes live matching engine
    match_tool = client.post(
        "/api/chat/tool-action",
        headers=_hdr(seller_a["access_token"]),
        json={"action": "find_buyers", "product_id": pid, "current_page": "seller-buyers"},
    )
    assert match_tool.status_code == 200, match_tool.text
    mt = match_tool.json()
    assert "generate_and_persist_matches" in mt["tools_called"]
    assert "buyer_matches" in mt["data"]

    # Seller runs Suggest Price -> returns safe INR band without leaking raw secret fields
    price_tool = client.post(
        "/api/chat/tool-action",
        headers=_hdr(seller_a["access_token"]),
        json={"action": "suggest_price", "product_id": pid},
    )
    assert price_tool.status_code == 200, price_tool.text
    pt = price_tool.json()
    assert "compute_price_guidance" in pt["tools_called"]
    assert "minimum_acceptable_price_paise" not in pt["answer"]
    assert "production_cost_paise" not in pt["answer"]

    # Seller checks earnings via tool-action
    earn_tool = client.post(
        "/api/chat/tool-action",
        headers=_hdr(seller_a["access_token"]),
        json={"action": "seller_earnings", "question": "How much money have I received?"},
    )
    assert earn_tool.status_code == 200, earn_tool.text
    et = earn_tool.json()
    assert "query_seller_earnings" in et["tools_called"]
    assert "seller_earnings" in et["data"]

    # Publish product and verify buyer chat omits all private cost/floor keys
    card = client.post(
        "/api/chat/voice-proposal",
        headers=_hdr(seller_a["access_token"]),
        json={
            "proposed_action": "publish_listing",
            "product_id": pid,
            "quantity": 4,
            "unit_price_paise": 620000,
            "spoken_transcript": "Publish my saree",
        },
    ).json()
    client.post(
        f"/api/approvals/{card['approval_id']}/approve",
        headers=_hdr(seller_a["access_token"]),
        json={"reason": "Approved"},
    )

    pub_chat = client.post(
        "/api/chat",
        headers=_hdr(buyer["access_token"]),
        json={"message": "Can I buy this saree and what is its price?", "product_id": pid, "current_page": "buyer-product-detail"},
    )
    assert pub_chat.status_code == 200, pub_chat.text
    rep = pub_chat.json()["reply"]
    assert "6200.0" in rep
    assert "production_cost" not in rep
    assert "minimum_acceptable_price" not in rep
    assert "max_discount_pct" not in rep


def test_voice_context_photo_context_and_non_secret_diagnostics(test_db_and_client):
    client, _sess, settings = test_db_and_client
    buyer = _reg_user(client, "ctx_voice_buyer@weaveid.in", "buyer", "Voice Context Buyer")
    bh = _hdr(buyer["access_token"])

    # Voice start receives catalogue context and returns sanitized voice_context_prompt
    vstart = client.post(
        "/api/voice/start",
        headers=bh,
        json={"language": "hi", "catalogue_id": "W003", "current_page": "buyer-catalogue-detail"},
    )
    assert vstart.status_code == 200, vstart.text
    vs = vstart.json()
    assert "W003" in vs["voice_context_prompt"]
    assert "Arunachal Pradesh" in vs["voice_context_prompt"]
    assert "catalogue_item" in vs["context_fields"]
    assert vs["context_sync_supported"] is True

    # Analyze uploaded photo carries active catalogue_id context
    img_res = client.post(
        "/api/chat/analyze-image",
        headers=bh,
        files={"file": ("adi_skirt.png", _make_png_bytes(), "image/png")},
        data={
            "question": "Does this match W003?",
            "language": "en",
            "catalogue_id": "W003",
            "current_page": "buyer-catalogue-detail",
        },
    )
    assert img_res.status_code == 200, img_res.text
    ir = img_res.json()
    assert "catalogue_item" in ir["context_fields"]
    assert "Voice Agent does not directly see uploaded photos" in ir["vision_note"]

    # Diagnostics endpoint exposes redacted telemetry only (no API key or JWT token)
    diag = client.get("/api/chat/diagnostics?limit=10", headers=bh)
    assert diag.status_code == 200, diag.text
    diag_text = diag.text
    assert settings.lyzr_api_key not in diag_text
    assert buyer["access_token"] not in diag_text
    assert len(diag.json()) >= 2
