"""Tests for DB-backed pricing across all 123 catalogue items and detail endpoints."""

from __future__ import annotations


def test_all_123_catalogue_items_have_db_pricing_and_details(test_db_and_client):
    client, _SessionLocal, _settings = test_db_and_client

    res = client.get("/api/catalogue?page=1&page_size=200")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 123
    items = data["items"]
    assert len(items) == 123

    ref_count = 0
    sim_count = 0
    for item in items:
        assert item["currency"] == "INR"
        assert item["min_reference_price_paise"] > 0
        assert item["reference_price_paise"] >= item["min_reference_price_paise"]
        assert item["max_reference_price_paise"] >= item["reference_price_paise"]
        assert item["pricing_source"]
        assert item["pricing_status"] in ("REFERENCE_MARKET_RATE", "SIMULATED_DEMO_PRICE")
        assert item["fabric_material"]
        assert item["textile_style"]
        assert item["description"]
        if item["pricing_status"] == "REFERENCE_MARKET_RATE":
            ref_count += 1
        else:
            sim_count += 1

    # Both verified KB entries and honestly-labelled simulated entries exist
    assert ref_count >= 15
    assert sim_count >= 50

    # Specific check: Sambalpuri Ikat (W037) backed by KB guide; Patola (W013) honestly SIMULATED_DEMO_PRICE
    w037 = client.get("/api/catalogue/W037").json()
    assert w037["pricing_status"] == "REFERENCE_MARKET_RATE"
    assert w037["reference_price_paise"] == 395000
    assert "itokri" in w037["pricing_source"].lower()
    assert len(w037["related_items"]) > 0

    w013 = client.get("/api/catalogue/W013").json()
    assert w013["pricing_status"] == "SIMULATED_DEMO_PRICE"
    assert "simulated" in w013["pricing_source"].lower()
