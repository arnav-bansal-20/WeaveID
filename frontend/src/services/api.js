/**
 * WeaveID API Service Layer
 *
 * No backend server is currently running in this repository.
 * When VITE_API_URL is configured, requests target the real backend.
 * Otherwise, every function returns clearly labelled demonstration/simulated
 * responses and never pretends a real AI or image-matching operation ran.
 */

const API_BASE = import.meta.env?.VITE_API_URL || '';

export const isBackendConfigured = Boolean(API_BASE);

/**
 * Simulate or execute Fabric Fingerprint verification.
 * Supports three exact outcomes: 'VERIFIED' | 'NEEDS_REVIEW' | 'NO_MATCH'.
 */
export async function verifyFabricFingerprint({ file, registeredFabricId, demoOutcome }) {
  if (API_BASE) {
    const formData = new FormData();
    if (file) formData.append('image', file);
    formData.append('registered_fabric_id', registeredFabricId);

    const res = await fetch(`${API_BASE}/api/fingerprint/verify`, {
      method: 'POST',
      body: formData,
    });
    if (!res.ok) {
      throw new Error(`Verification request failed (${res.status})`);
    }
    const data = await res.json();
    return { ...data, isSimulated: false };
  }

  // Clearly labelled demonstration fallback when backend is unavailable
  await new Promise((resolve) => setTimeout(resolve, 1600));

  const outcome = demoOutcome || 'VERIFIED';

  if (outcome === 'VERIFIED') {
    return {
      isSimulated: true,
      status: 'VERIFIED',
      similarityScore: 96.4,
      geometricInliers: 142,
      registeredFabricId,
      explanation:
        'Macro warp-weft intersections and zari thread spacing match the registered loom signature with high geometric consensus.',
    };
  }

  if (outcome === 'NEEDS_REVIEW') {
    return {
      isSimulated: true,
      status: 'NEEDS_REVIEW',
      similarityScore: 68.2,
      geometricInliers: 39,
      registeredFabricId,
      explanation:
        'Partial thread-pattern alignment detected, but lighting glare or fabric fold reduced keypoint confidence. Recommended for guild expert review.',
    };
  }

  return {
    isSimulated: true,
    status: 'NO_MATCH',
    similarityScore: 21.5,
    geometricInliers: 6,
    registeredFabricId,
    explanation:
      'Uploaded weave structure does not match the registered handloom fingerprint. Possible power-loom uniform grid or different textile.',
  };
}

/**
 * Generate a structured listing preview from artisan text/voice input.
 */
export async function generateArtisanListing({ promptText, imageUrl }) {
  if (API_BASE) {
    const res = await fetch(`${API_BASE}/api/agent/listing-draft`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prompt: promptText, image_url: imageUrl }),
    });
    if (!res.ok) {
      throw new Error(`Agent listing request failed (${res.status})`);
    }
    const data = await res.json();
    return { ...data, isSimulated: false };
  }

  await new Promise((resolve) => setTimeout(resolve, 900));

  const lower = (promptText || '').toLowerCase();
  const isPochampally = lower.includes('pochampally') || lower.includes('ikat');
  const isGadwal = lower.includes('gadwal') || lower.includes('cotton');

  if (isPochampally) {
    return {
      isSimulated: true,
      listing: {
        product: 'Pochampally Ikat Saree',
        material: 'Pure Mulberry Silk & Cotton',
        work: 'Double Ikat Geometric Weave',
        craft: 'Handwoven',
        region: 'Pochampally, Telangana',
        description:
          'Handwoven double-ikat saree with traditional geometric motifs dyed prior to weaving on a pit loom.',
      },
      pricing: {
        suggestedSellingPrice: 12800,
        referenceMarketRange: '₹11,500 – ₹15,200',
        priceSource: 'Demo Dataset (Flipkart Ethnic Reference + Guild Baseline)',
        estimatedMakerShare: 11264,
        platformCommission: '12% (₹1,536)',
        priceFloor: 10800,
        isSampleData: true,
      },
    };
  }

  if (isGadwal) {
    return {
      isSimulated: true,
      listing: {
        product: 'Gadwal Cotton Saree',
        material: 'Unbleached Cotton & Silk Border',
        work: 'Kuttu Zari Temple Border',
        craft: 'Handwoven',
        region: 'Gadwal, Telangana',
        description:
          'Lightweight handwoven cotton body joined seamlessly with a rich silk and zari border using the traditional kuttu technique.',
      },
      pricing: {
        suggestedSellingPrice: 8400,
        referenceMarketRange: '₹7,800 – ₹10,500',
        priceSource: 'Demo Dataset (Flipkart Ethnic Reference + Guild Baseline)',
        estimatedMakerShare: 7392,
        platformCommission: '12% (₹1,008)',
        priceFloor: 7200,
        isSampleData: true,
      },
    };
  }

  // Default Kanchipuram Silk Saree response matching Prompt 3 example
  return {
    isSimulated: true,
    listing: {
      product: 'Kanchipuram Silk Saree',
      material: 'Silk',
      work: 'Gold Zari',
      craft: 'Handwoven',
      region: 'Kanchipuram, Tamil Nadu',
      description:
        'A traditional handwoven silk saree featuring intricate gold zari detailing.',
    },
    pricing: {
      suggestedSellingPrice: 24500,
      referenceMarketRange: '₹22,000 – ₹29,500',
      priceSource: 'Demo Dataset (Flipkart Ethnic Reference + Guild Baseline)',
      estimatedMakerShare: 21560,
      platformCommission: '12% (₹2,940)',
      priceFloor: 21000,
      isSampleData: true,
    },
  };
}

/**
 * Evaluate a buyer's bulk/discount negotiation against artisan price floor.
 */
export async function submitBuyerNegotiation({
  product,
  quantity,
  requestedDiscountPercent,
}) {
  if (API_BASE) {
    const res = await fetch(`${API_BASE}/api/agent/negotiate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        product_id: product.id,
        quantity,
        requested_discount_percent: requestedDiscountPercent,
      }),
    });
    if (!res.ok) {
      throw new Error(`Negotiation request failed (${res.status})`);
    }
    const data = await res.json();
    return { ...data, isSimulated: false };
  }

  await new Promise((resolve) => setTimeout(resolve, 750));

  const unitPrice = product.price;
  const originalTotal = unitPrice * quantity;
  const maxAllowedDiscount = product.maxDiscountPercent ?? 5;
  const artisanFloorPerUnit = product.priceFloor ?? Math.round(unitPrice * 0.9);
  const artisanMinTotal = artisanFloorPerUnit * quantity;

  const appliedDiscount = Math.min(requestedDiscountPercent, maxAllowedDiscount);
  const proposedUnitPrice = Math.max(
    artisanFloorPerUnit,
    Math.round(unitPrice * (1 - appliedDiscount / 100))
  );
  const finalProposedAmount = proposedUnitPrice * quantity;

  const needsCounter = requestedDiscountPercent > maxAllowedDiscount;

  return {
    isSimulated: true,
    originalPrice: originalTotal,
    unitPrice,
    quantity,
    requestedDiscountPercent,
    counterofferDiscountPercent: appliedDiscount,
    artisanMinimumPrice: artisanMinTotal,
    finalProposedAmount,
    message: needsCounter
      ? `I can offer a ${appliedDiscount}% discount while maintaining the artisan's minimum acceptable price.`
      : `Your requested ${appliedDiscount}% discount is within the artisan's approved range and has been queued for artisan confirmation.`,
    requiresArtisanApproval: true,
  };
}
