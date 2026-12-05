export interface UserSummary {
  id: number;
  email: string;
  full_name: string;
  role: "artisan" | "buyer" | "admin";
  is_active: boolean;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserSummary;
}

export interface CatalogueItem {
  id: string;
  name: string;
  region: string;
  gender: string;
  collection: string;
  category: string;
  image_path: string;
  image_url: string;
  status: string;
  is_ai_generated: boolean;
  manufacturing_method: string;
  origin_verified: boolean;
  image_format: string;
  image_width: number;
  image_height: number;
  source_batch?: string;
  reference_price_paise: number;
  min_reference_price_paise: number;
  max_reference_price_paise: number;
  currency: string;
  pricing_source: string;
  pricing_status: string;
  fabric_material: string;
  textile_style: string;
  description: string;
}

export interface CatalogueMatchingArtisanProduct {
  id: number;
  name: string;
  asking_price_paise: number;
  available_stock: number;
  region: string;
  seller_name: string;
  image_url?: string | null;
}

export interface CatalogueDetailItem extends CatalogueItem {
  related_items: CatalogueItem[];
  matching_artisan_products: CatalogueMatchingArtisanProduct[];
}

export interface CatalogueListResponse {
  total: number;
  page: number;
  page_size: number;
  items: CatalogueItem[];
}

export interface ProductImage {
  id: number;
  image_url: string;
  content_type: string;
  file_size_bytes: number;
  width: number;
  height: number;
  is_primary: boolean;
}

export interface ProductItem {
  id: number;
  artisan_id: number;
  catalogue_reference_id: string | null;
  name: string;
  clothing_category: string;
  fabric_material: string;
  textile_style: string;
  region: string;
  colour: string;
  description: string;
  manufacturing_claim: string;
  manufacturing_verification_status: string;
  asking_price_paise: number;
  available_stock: number;
  production_time_days: number;
  listing_status: string;
  seller_name?: string;
  seller_location?: string;
  images: ProductImage[];
  // Owner-only fields (undefined for buyers)
  production_cost_paise?: number;
  minimum_acceptable_price_paise?: number;
  max_discount_pct?: string | number;
  minimum_permitted_price_paise?: number;
  reserved_stock?: number;
}

export interface OrderItemSummary {
  id: number;
  order_code: string;
  artisan_id: number;
  buyer_profile_id: number;
  product_id: number;
  order_item_id: number;
  quantity: number;
  agreed_unit_price_paise: number;
  total_value_paise: number;
  commission_rate_bps: number;
  commission_amount_paise: number;
  estimated_net_receipt_paise: number;
  approval_id: number | null;
  negotiation_id: number | null;
  offer_id: number | null;
  buyer_accepted: boolean;
  buyer_acceptance_type: string;
  status: string;
  is_simulated: boolean;
  created_at: string;
  updated_at: string;
  product_name?: string | null;
  product_image_url?: string | null;
  escrow_id?: number | null;
  escrow_status?: string | null;
  delivery_status?: string | null;
  verification_status?: string | null;
  registered_fingerprint_id?: number | null;
}

export interface ApprovalCard {
  approval_id: number;
  approval_type: string;
  requesting_user_id: number | null;
  approving_user_id: number;
  product_id: number | null;
  buyer_profile_id: number | null;
  negotiation_id: number | null;
  offer_id: number | null;
  proposed_quantity: number;
  proposed_unit_price_paise: number;
  proposed_total_value_paise: number;
  conditions: string;
  summary: string;
  status: string;
  record_version_hash: string;
  decision_reason: string;
  execution_result: string;
  created_at: string;
  expires_at: string | null;
  decided_at: string | null;
  executed_at: string | null;
}

export interface EscrowMilestone {
  id: number;
  escrow_account_id: number;
  order_id: number | null;
  milestone_name: string;
  milestone_type: string;
  sequence_order: number;
  percentage_allocation: number;
  amount_paise: number;
  required_evidence_type: string;
  evidence_submission_status: string;
  verification_status: string;
  approval_request_id: number | null;
  release_status: string;
  status: string;
  evidence_ref: string | null;
  decision_reason: string;
  submitted_at: string | null;
  approved_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface EscrowAccount {
  id: number;
  order_id: number;
  artisan_id: number | null;
  buyer_profile_id: number | null;
  total_order_amount_paise: number;
  commission_rate_bps: number;
  platform_commission_paise: number;
  artisan_entitlement_paise: number;
  total_funded_paise: number;
  total_held_paise: number;
  remaining_balance_paise: number;
  released_paise: number;
  total_released_artisan_paise: number;
  total_commission_released_paise: number;
  total_refunded_paise: number;
  currency: string;
  status: string;
  is_simulated: boolean;
  created_at: string;
  funded_at: string | null;
  completed_at: string | null;
  updated_at: string;
  milestones: EscrowMilestone[];
}

export interface VerificationResult {
  fingerprint_id: number;
  verification_id: number;
  verification_status?: string;
  outcome?: string;
  image_quality_status?: string;
  quality_status?: string;
  exact_duplicate: boolean;
  sift_match_count: number | null;
  orb_match_count: number | null;
  ransac_inlier_count: number | null;
  ransac_inlier_ratio?: number | null;
  spatial_coverage?: number | null;
  homography_valid?: boolean | null;
  dinov2_similarity: number | null;
  algorithms_used?: string[];
  decision_explanation: string;
  recommended_next_action: string;
  matching_visualization_url?: string | null;
  processing_time_ms?: number;
  created_at?: string;
}

const TOKEN_KEY = "weaveid_jwt";
export const API_BASE_URL = (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/+$/, "") || "";

export function apiUrl(path: string): string {
  if (!API_BASE_URL || path.startsWith("http")) return path;
  return `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(apiUrl(path), { ...init, headers });
  if (res.status === 401) {
    setStoredToken(null);
    window.dispatchEvent(new CustomEvent("weaveid:unauthorized"));
  }
  const text = await res.text();
  let data: unknown = {};
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
  }
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    if (typeof data === "object" && data !== null && "detail" in data) {
      const rawDetail = (data as { detail: unknown }).detail;
      if (typeof rawDetail === "string") {
        detail = rawDetail;
      } else if (typeof rawDetail === "object" && rawDetail !== null && "message" in rawDetail) {
        detail = String((rawDetail as { message: unknown }).message);
      } else {
        detail = JSON.stringify(rawDetail);
      }
    }
    throw new ApiError(res.status, detail);
  }
  return data as T;
}

export async function fetchAuthorizedBlobUrl(path: string): Promise<string> {
  const token = getStoredToken();
  const headers: Record<string, string> = {};
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(apiUrl(path), { headers });
  if (!res.ok) throw new ApiError(res.status, `Failed to load asset (${res.status})`);
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

export const authApi = {
  register: (payload: Record<string, unknown>) =>
    apiRequest<TokenResponse>("/api/auth/register", { method: "POST", body: JSON.stringify(payload) }),
  login: (payload: { email: string; password: string }) =>
    apiRequest<TokenResponse>("/api/auth/login", { method: "POST", body: JSON.stringify(payload) }),
  me: () => apiRequest<UserSummary>("/api/auth/me"),
};

export const catalogueApi = {
  list: (params: Record<string, string | number | undefined>) => {
    const usp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") usp.set(k, String(v));
    });
    return apiRequest<CatalogueListResponse>(`/api/catalogue?${usp.toString()}`);
  },
  get: (catalogueId: string) => apiRequest<CatalogueDetailItem>(`/api/catalogue/${encodeURIComponent(catalogueId)}`),
  regions: () => apiRequest<{ values: string[] }>("/api/catalogue/regions"),
  categories: () => apiRequest<{ values: string[] }>("/api/catalogue/categories"),
  collections: () => apiRequest<{ values: string[] }>("/api/catalogue/collections"),
};

export const productsApi = {
  list: (params: Record<string, string | number | boolean | undefined> = {}) => {
    const usp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") usp.set(k, String(v));
    });
    const q = usp.toString();
    return apiRequest<ProductItem[]>(`/api/products${q ? `?${q}` : ""}`);
  },
  get: (id: number) => apiRequest<ProductItem>(`/api/products/${id}`),
  create: (payload: Record<string, unknown>) =>
    apiRequest<ProductItem>("/api/products", { method: "POST", body: JSON.stringify(payload) }),
  update: (id: number, payload: Record<string, unknown>) =>
    apiRequest<ProductItem>(`/api/products/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  uploadImage: (id: number, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<{ id: number; image_url: string }>(`/api/products/${id}/images`, { method: "POST", body: fd });
  },
  remove: (id: number) =>
    apiRequest<{ id: number; listing_status: string; deleted: boolean }>(`/api/products/${id}`, { method: "DELETE" }),
};

export interface AiContextParams {
  current_page?: string | null;
  catalogue_id?: string | null;
  product_id?: number | null;
  negotiation_id?: number | null;
  order_id?: number | null;
  escrow_id?: number | null;
  fingerprint_id?: number | null;
  verification_id?: number | null;
}

export interface DiagnosticTraceEntry {
  correlation_id: string;
  timestamp: string;
  user_role: string;
  agent_id: string;
  channel: string;
  session_id: string | null;
  current_page: string | null;
  selected_product_id: number | null;
  selected_catalogue_id: string | null;
  selected_order_id: number | null;
  selected_escrow_id: number | null;
  selected_fingerprint_id: number | null;
  selected_verification_id: number | null;
  context_fields_included: string[];
  backend_tools_called: string[];
  lyzr_http_status: number | null;
  latency_ms: number | null;
  source_mode: string;
}

export const aiApi = {
  chat: (
    payload: AiContextParams & {
      message: string;
      session_id?: string | null;
      language?: string;
    },
  ) =>
    apiRequest<{
      session_id: string;
      agent_id: string;
      reply: string;
      http_status: number;
      latency_ms: number;
      context_label: string;
      context_fields: string[];
      tools_called: string[];
      correlation_id: string;
    }>("/api/chat", { method: "POST", body: JSON.stringify(payload) }),
  toolAction: (
    payload: AiContextParams & {
      action: string;
      question?: string;
      language?: string;
    },
  ) =>
    apiRequest<{
      action: string;
      answer: string;
      tools_called: string[];
      context_fields: string[];
      data: Record<string, unknown>;
      ai_used: boolean;
      correlation_id: string;
      disclaimer: string;
    }>("/api/chat/tool-action", { method: "POST", body: JSON.stringify(payload) }),
  diagnostics: (limit = 15) =>
    apiRequest<DiagnosticTraceEntry[]>(`/api/chat/diagnostics?limit=${limit}`),
  analyzeImage: (file: File, question: string, language: string, context?: AiContextParams) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("question", question);
    fd.append("language", language);
    if (context?.current_page) fd.append("current_page", context.current_page);
    if (context?.catalogue_id) fd.append("catalogue_id", context.catalogue_id);
    if (context?.product_id != null) fd.append("product_id", String(context.product_id));
    if (context?.order_id != null) fd.append("order_id", String(context.order_id));
    if (context?.escrow_id != null) fd.append("escrow_id", String(context.escrow_id));
    if (context?.fingerprint_id != null) fd.append("fingerprint_id", String(context.fingerprint_id));
    if (context?.verification_id != null) fd.append("verification_id", String(context.verification_id));
    return apiRequest<{
      session_id: string;
      reply: string;
      detected_properties: Record<string, unknown>;
      suggested_catalogue_items: Array<{ id: string; name: string; region: string; image_url: string }>;
      suggested_products: Array<{ id: number; name: string; textile_style: string; asking_price_paise: number; image_url: string | null }>;
      context_label?: string;
      context_fields?: string[];
      correlation_id?: string;
      vision_note: string;
    }>("/api/chat/analyze-image", { method: "POST", body: fd });
  },
  voiceProposal: (payload: Record<string, unknown>) =>
    apiRequest<ApprovalCard>("/api/chat/voice-proposal", { method: "POST", body: JSON.stringify(payload) }),
  voiceFinancialQuery: (payload: { order_id?: number | null; escrow_id?: number | null; question: string; language?: string }) =>
    apiRequest<{
      order_id: number | null;
      escrow_id: number | null;
      financial_summary: Record<string, unknown>;
      answer: string;
      ai_used: boolean;
      disclaimer: string;
    }>("/api/chat/voice-financial-query", { method: "POST", body: JSON.stringify(payload) }),
  sessions: () =>
    apiRequest<Array<{ session_key: string; channel: string; language: string; status: string; created_at: string }>>(
      "/api/chat/sessions",
    ),
  sessionMessages: (sessionId: string) =>
    apiRequest<Array<{ id: number; role: string; content: string; created_at: string }>>(
      `/api/chat/sessions/${encodeURIComponent(sessionId)}/messages`,
    ),
};

export const voiceApi = {
  start: (language: string, context?: AiContextParams) =>
    apiRequest<{
      session_key: string;
      room_name: string;
      livekit_url: string;
      token: string;
      agent_dispatched: boolean;
      max_duration_seconds: number;
      context_label: string;
      context_fields: string[];
      voice_context_prompt: string;
      context_sync_supported: boolean;
      correlation_id: string;
    }>("/api/voice/start", { method: "POST", body: JSON.stringify({ language, ...context }) }),
  end: (roomName: string) =>
    apiRequest<{ room_name: string; status: string; lyzr_status_code: number }>("/api/voice/end", {
      method: "POST",
      body: JSON.stringify({ room_name: roomName }),
    }),
};

export const fingerprintsApi = {
  list: () => apiRequest<Array<Record<string, unknown>>>("/api/fingerprints"),
  get: (id: number) => apiRequest<Record<string, unknown>>(`/api/fingerprints/${id}`),
  register: (fd: FormData) => apiRequest<Record<string, unknown>>("/api/fingerprints/register", { method: "POST", body: fd }),
  verify: (id: number, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<VerificationResult>(`/api/fingerprints/${id}/verify`, { method: "POST", body: fd });
  },
  history: (id: number) => apiRequest<VerificationResult[]>(`/api/fingerprints/${id}/history`),
};

export const buyersApi = {
  simulated: () => apiRequest<Array<Record<string, unknown>>>("/api/buyers/simulated"),
  me: () => apiRequest<Record<string, unknown>>("/api/buyers/me"),
  updateMe: (payload: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>("/api/buyers/me", { method: "PATCH", body: JSON.stringify(payload) }),
  requirements: () => apiRequest<Array<Record<string, unknown>>>("/api/buyers/requirements"),
  createRequirement: (payload: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>("/api/buyers/requirements", { method: "POST", body: JSON.stringify(payload) }),
  deleteRequirement: (id: number) => apiRequest<Record<string, unknown>>(`/api/buyers/requirements/${id}`, { method: "DELETE" }),
  transactions: () => apiRequest<Record<string, unknown>>("/api/buyers/me/transactions"),
};

export const artisansApi = {
  me: () => apiRequest<Record<string, unknown>>("/api/artisans/me"),
  updateMe: (payload: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>("/api/artisans/me", { method: "PATCH", body: JSON.stringify(payload) }),
  earnings: () => apiRequest<Record<string, unknown>>("/api/artisans/me/earnings"),
};

export const matchesApi = {
  run: (productId: number) => apiRequest<Array<Record<string, unknown>>>(`/api/products/${productId}/matches`, { method: "POST" }),
  list: (productId: number, includeIneligible = false) =>
    apiRequest<Array<Record<string, unknown>>>(`/api/products/${productId}/matches?include_ineligible=${includeIneligible}`),
};

export const pricingApi = {
  calculate: (payload: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>("/api/pricing/calculate", { method: "POST", body: JSON.stringify(payload) }),
};

export const negotiationsApi = {
  list: () => apiRequest<Array<Record<string, unknown>>>("/api/negotiations"),
  create: (payload: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>("/api/negotiations", { method: "POST", body: JSON.stringify(payload) }),
  offer: (id: number, payload: { offered_quantity: number; unit_price_paise: number; note?: string }) =>
    apiRequest<Record<string, unknown>>(`/api/negotiations/${id}/offers`, { method: "POST", body: JSON.stringify(payload) }),
  counter: (id: number, payload: { offered_quantity: number; unit_price_paise: number; note?: string }) =>
    apiRequest<Record<string, unknown>>(`/api/negotiations/${id}/counteroffer`, { method: "POST", body: JSON.stringify(payload) }),
  requestAcceptance: (id: number, note = "Artisan requests acceptance approval") =>
    apiRequest<ApprovalCard>(`/api/negotiations/${id}/request-acceptance`, { method: "POST", body: JSON.stringify({ note }) }),
  reject: (id: number, note = "Rejected") =>
    apiRequest<Record<string, unknown>>(`/api/negotiations/${id}/reject`, { method: "POST", body: JSON.stringify({ note }) }),
};

export const approvalsApi = {
  list: () => apiRequest<ApprovalCard[]>("/api/approvals"),
  approve: (id: number, reason: string, idempotencyKey?: string) =>
    apiRequest<ApprovalCard>(`/api/approvals/${id}/approve`, {
      method: "POST",
      body: JSON.stringify({ reason, idempotency_key: idempotencyKey || `app-${id}-${Date.now()}` }),
    }),
  reject: (id: number, reason: string) =>
    apiRequest<ApprovalCard>(`/api/approvals/${id}/reject`, { method: "POST", body: JSON.stringify({ reason }) }),
  requestChanges: (id: number, reason: string) =>
    apiRequest<ApprovalCard>(`/api/approvals/${id}/request-changes`, { method: "POST", body: JSON.stringify({ reason }) }),
};

export const ordersApi = {
  list: () => apiRequest<OrderItemSummary[]>("/api/orders"),
  get: (id: number) => apiRequest<OrderItemSummary>(`/api/orders/${id}`),
  create: (payload: Record<string, unknown>) =>
    apiRequest<OrderItemSummary>("/api/orders", { method: "POST", body: JSON.stringify(payload) }),
  acceptSimulated: (id: number, note = "Simulated buyer accepted") =>
    apiRequest<OrderItemSummary>(`/api/orders/${id}/accept-simulated`, { method: "POST", body: JSON.stringify({ note }) }),
  requestConfirmation: (id: number) =>
    apiRequest<ApprovalCard>(`/api/orders/${id}/request-confirmation`, { method: "POST" }),
  cancel: (id: number, reason: string) =>
    apiRequest<OrderItemSummary>(`/api/orders/${id}/cancel`, { method: "POST", body: JSON.stringify({ reason }) }),
  dispatch: (id: number, payload: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`/api/orders/${id}/dispatch`, { method: "POST", body: JSON.stringify(payload) }),
  delivery: (id: number) => apiRequest<Record<string, unknown>>(`/api/orders/${id}/delivery`),
  confirmReceipt: (id: number) => apiRequest<Record<string, unknown>>(`/api/orders/${id}/delivery/confirm-receipt`, { method: "POST" }),
  verifyDelivery: (id: number, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<Record<string, unknown>>(`/api/orders/${id}/delivery/verify`, { method: "POST", body: fd });
  },
  acceptDelivery: (id: number, manualApproved = false, manualNote = "") =>
    apiRequest<Record<string, unknown>>(`/api/orders/${id}/delivery/accept`, {
      method: "POST",
      body: JSON.stringify({ manual_review_approved: manualApproved, manual_review_note: manualNote }),
    }),
};

export const escrowApi = {
  createForOrder: (orderId: number) =>
    apiRequest<EscrowAccount>(`/api/orders/${orderId}/escrow`, { method: "POST", body: JSON.stringify({}) }),
  getForOrder: (orderId: number) => apiRequest<EscrowAccount>(`/api/orders/${orderId}/escrow`),
  list: () => apiRequest<EscrowAccount[]>("/api/escrow"),
  get: (id: number) => apiRequest<EscrowAccount>(`/api/escrow/${id}`),
  fund: (id: number, expectedAmountPaise: number, idempotencyKey: string) =>
    apiRequest<EscrowAccount>(`/api/escrow/${id}/fund`, {
      method: "POST",
      body: JSON.stringify({ expected_amount_paise: expectedAmountPaise, buyer_confirmed: true, idempotency_key: idempotencyKey }),
    }),
  uploadEvidence: (escrowId: number, milestoneId: number, fd: FormData) =>
    apiRequest<Record<string, unknown>>(`/api/escrow/${escrowId}/milestones/${milestoneId}/evidence`, { method: "POST", body: fd }),
  submitMilestone: (escrowId: number, milestoneId: number, note: string) =>
    apiRequest<EscrowMilestone>(`/api/escrow/${escrowId}/milestones/${milestoneId}/submit`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),
  reviewMilestone: (escrowId: number, milestoneId: number, approved: boolean, comments: string) =>
    apiRequest<EscrowMilestone>(`/api/escrow/${escrowId}/milestones/${milestoneId}/review`, {
      method: "POST",
      body: JSON.stringify({ approved, comments }),
    }),
  requestMilestoneApproval: (escrowId: number, milestoneId: number) =>
    apiRequest<ApprovalCard>(`/api/escrow/${escrowId}/milestones/${milestoneId}/request-approval`, {
      method: "POST",
      body: JSON.stringify({}),
    }),
  releaseMilestone: (escrowId: number, milestoneId: number, idempotencyKey: string) =>
    apiRequest<EscrowAccount>(`/api/escrow/${escrowId}/milestones/${milestoneId}/release`, {
      method: "POST",
      body: JSON.stringify({ idempotency_key: idempotencyKey }),
    }),
  ledger: (id: number) => apiRequest<Array<Record<string, unknown>>>(`/api/escrow/${id}/ledger`),
  reconciliation: (id: number) => apiRequest<Record<string, unknown>>(`/api/escrow/${id}/reconciliation`),
  integrity: (id: number) => apiRequest<Record<string, unknown>>(`/api/escrow/${id}/integrity`),
};

export const disputesApi = {
  list: () => apiRequest<Array<Record<string, unknown>>>("/api/disputes"),
  createForOrder: (orderId: number, reason: string, description: string) =>
    apiRequest<Record<string, unknown>>(`/api/orders/${orderId}/disputes`, {
      method: "POST",
      body: JSON.stringify({ reason, description }),
    }),
  uploadEvidence: (disputeId: number, description: string, file?: File | null) => {
    const fd = new FormData();
    fd.append("description", description);
    if (file) fd.append("file", file);
    return apiRequest<Record<string, unknown>>(`/api/disputes/${disputeId}/evidence`, { method: "POST", body: fd });
  },
};

export const notificationsApi = {
  list: () => apiRequest<Array<Record<string, unknown>>>("/api/notifications"),
  markRead: (id: number) => apiRequest<Record<string, unknown>>(`/api/notifications/${id}/read`, { method: "POST" }),
};
