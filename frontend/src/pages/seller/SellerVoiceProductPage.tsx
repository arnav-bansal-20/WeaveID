import React, { useState } from "react";
import { ArrowLeft, CheckCircle2, Edit3, Sparkles } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { aiApi, approvalsApi, pricingApi, productsApi } from "../../api/client";
import { AiAssistantWidget } from "../../components/common/AiAssistantWidget";
import { ImageUploadControl } from "../../components/common/ImageUploadControl";
import { useLanguage } from "../../contexts/LanguageContext";
import { formatINR } from "../../i18n/translations";

interface ProductSlots {
  name: string;
  clothing_category: string;
  fabric_material: string;
  textile_style: string;
  available_stock: string;
  colour: string;
  production_cost_inr: string;
  asking_price_inr: string;
  minimum_acceptable_price_inr: string;
  max_discount_pct: string;
  production_time_days: string;
  region: string;
  manufacturing_claim: string;
  description: string;
}

const QUESTIONS: Array<{ key: keyof ProductSlots; prompt: string; placeholder: string; type?: string }> = [
  { key: "name", prompt: "1. What is the name of the garment you want to sell?", placeholder: "e.g. Sambalpuri Ikat Cotton Saree" },
  { key: "clothing_category", prompt: "2. What category is it? (Saree, Kurta, Stole, Shirt)", placeholder: "e.g. Saree" },
  { key: "fabric_material", prompt: "3. Which fabric material is used?", placeholder: "e.g. Pure Cotton, Mulberry Silk" },
  { key: "textile_style", prompt: "4. What is the weaving style or pattern?", placeholder: "e.g. Sambalpuri Ikat, Banarasi, Kanjeevaram" },
  { key: "available_stock", prompt: "5. How many pieces are ready or available?", placeholder: "e.g. 10", type: "number" },
  { key: "colour", prompt: "6. What are the main colours?", placeholder: "e.g. Maroon & Ivory" },
  { key: "production_cost_inr", prompt: "7. What is your production cost per piece (INR)? (Kept strictly private)", placeholder: "e.g. 2200", type: "number" },
  { key: "asking_price_inr", prompt: "8. What selling price per piece (INR) would you like to ask?", placeholder: "e.g. 3500", type: "number" },
  { key: "minimum_acceptable_price_inr", prompt: "9. What is the lowest price (INR) you will ever accept?", placeholder: "e.g. 3000", type: "number" },
  { key: "max_discount_pct", prompt: "10. Maximum discount percentage allowed (0–50%)?", placeholder: "e.g. 10", type: "number" },
  { key: "production_time_days", prompt: "11. How many days to prepare / weave an order?", placeholder: "e.g. 14", type: "number" },
  { key: "region", prompt: "12. Which state or cluster region is this from?", placeholder: "e.g. Sambalpur, Odisha" },
  { key: "manufacturing_claim", prompt: "13. Manufacturing method claim? (unverified / handwoven / powerloom)", placeholder: "e.g. unverified" },
];

export function SellerVoiceProductPage() {
  const { language, languageName } = useLanguage();
  const navigate = useNavigate();

  const [step, setStep] = useState(0);
  const [answerInput, setAnswerInput] = useState("");
  const [slots, setSlots] = useState<ProductSlots>({
    name: "",
    clothing_category: "Saree",
    fabric_material: "",
    textile_style: "",
    available_stock: "1",
    colour: "",
    production_cost_inr: "",
    asking_price_inr: "",
    minimum_acceptable_price_inr: "",
    max_discount_pct: "10",
    production_time_days: "10",
    region: "",
    manufacturing_claim: "unverified",
    description: "",
  });

  const [photos, setPhotos] = useState<File[]>([]);
  const [photoPreviewUrl, setPhotoPreviewUrl] = useState<string | null>(null);
  const [pricingPreview, setPricingPreview] = useState<Record<string, unknown> | null>(null);
  const [createdProductId, setCreatedProductId] = useState<number | null>(null);
  const [publishCardId, setPublishCardId] = useState<number | null>(null);
  const [showListingPreview, setShowListingPreview] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const currentQ = QUESTIONS[step] ?? QUESTIONS[QUESTIONS.length - 1];

  const saveAnswerAndAdvance = (e: React.FormEvent) => {
    e.preventDefault();
    const val = answerInput.trim();
    if (!val && !slots[currentQ.key]) return;
    if (val) {
      setSlots((prev) => ({ ...prev, [currentQ.key]: val }));
    }
    setAnswerInput("");
    if (step < QUESTIONS.length - 1) setStep((s) => s + 1);
  };

  const askAiForPriceAndDescription = async () => {
    setBusy(true);
    setMsg(null);
    try {
      const costP = Math.round(Number(slots.production_cost_inr || 1500) * 100);
      const askP = Math.round(Number(slots.asking_price_inr || 2500) * 100);
      const floorP = Math.round(Number(slots.minimum_acceptable_price_inr || 2100) * 100);
      const pCalc = await pricingApi.calculate({
        unit_price_paise: askP,
        quantity: Number(slots.available_stock || 1),
        production_cost_paise: costP,
        asking_price_paise: askP,
        minimum_acceptable_price_paise: floorP,
        max_discount_pct: slots.max_discount_pct || "10.00",
      });
      setPricingPreview(pCalc);

      const chat = await aiApi.chat({
        message:
          `Write a short, honest 2-sentence buyer description in ${languageName} for "${slots.name}" (${slots.fabric_material}, ${slots.textile_style}, ${slots.region}). ` +
          `Do NOT claim verified handloom origin if claim is "${slots.manufacturing_claim}".`,
        language,
      });
      setSlots((prev) => ({ ...prev, description: chat.reply }));
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Could not calculate AI suggestion");
    } finally {
      setBusy(false);
    }
  };

  const ensureDraftSaved = async (): Promise<{ productId: number; approvalId: number } | null> => {
    if (createdProductId && publishCardId) {
      return { productId: createdProductId, approvalId: publishCardId };
    }
    const created = await productsApi.create({
      name: slots.name || "Artisan Textile Listing",
      clothing_category: slots.clothing_category || "Saree",
      fabric_material: slots.fabric_material || "Cotton",
      textile_style: slots.textile_style || "Handloom",
      region: slots.region || "India",
      colour: slots.colour,
      description: slots.description || `${slots.textile_style || "Handloom"} ${slots.fabric_material || "Cotton"} garment`,
      manufacturing_claim: slots.manufacturing_claim || "unverified",
      production_cost_paise: Math.round(Number(slots.production_cost_inr || 1000) * 100),
      asking_price_paise: Math.round(Number(slots.asking_price_inr || 2000) * 100),
      minimum_acceptable_price_paise: Math.round(Number(slots.minimum_acceptable_price_inr || 1800) * 100),
      max_discount_pct: String(slots.max_discount_pct || "10.00"),
      available_stock: Number(slots.available_stock || 1),
      production_time_days: Number(slots.production_time_days || 10),
    });
    for (const file of photos) {
      await productsApi.uploadImage(created.id, file);
    }
    setCreatedProductId(created.id);
    const appCard = await aiApi.voiceProposal({
      proposed_action: "publish_listing",
      product_id: created.id,
      quantity: Number(slots.available_stock || 1),
      unit_price_paise: Math.round(Number(slots.asking_price_inr || 2000) * 100),
      spoken_transcript: `Voice-assisted listing ${created.name}`,
    });
    setPublishCardId(appCard.approval_id);
    return { productId: created.id, approvalId: appCard.approval_id };
  };

  const handleSaveDraftOnly = async () => {
    setBusy(true);
    setMsg(null);
    try {
      const saved = await ensureDraftSaved();
      if (saved) {
        setShowListingPreview(true);
        setMsg(`Draft #${saved.productId} saved with ${photos.length} photo(s). Buyers cannot see drafts until you click Publish Product.`);
      }
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Failed to save draft");
    } finally {
      setBusy(false);
    }
  };

  const handleApprovePublish = async () => {
    setBusy(true);
    setMsg(null);
    try {
      const saved = await ensureDraftSaved();
      if (!saved) return;
      await approvalsApi.approve(saved.approvalId, "Artisan confirmed product listing publication");
      navigate("/seller/products");
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Failed to publish listing");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <Link to="/seller" className="inline-flex items-center gap-1 rounded-xl border border-[#EDE2D4] bg-[#FFFCF6] px-3 py-1.5 text-sm font-semibold text-[#722F37]">
          <ArrowLeft className="h-4 w-4" /> Home
        </Link>
        <h1 className="font-heritage text-3xl font-bold text-[#722F37]">
          Sell a Product — Voice-First Guided Registration
        </h1>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Step-by-Step Conversational Slot Collector */}
        <div className="lg:col-span-7 space-y-5">
          <div className="rounded-3xl border-2 border-[#B68B45]/45 bg-[#FFFCF6] p-6 space-y-4">
            <div className="text-xs font-bold uppercase tracking-wider text-[#B68B45]">
              Question {step + 1} of {QUESTIONS.length}
            </div>
            <h2 className="font-heritage text-2xl font-bold text-[#26231F]">{currentQ.prompt}</h2>
            <p className="text-xs text-[#26231F]/70">
              Type your answer below or speak into the Voice Assistant on the right—voice transcripts fill this automatically. You can tap any saved detail below to correct it anytime.
            </p>

            <form onSubmit={saveAnswerAndAdvance} className="flex flex-wrap gap-2">
              <input
                type={currentQ.type || "text"}
                value={answerInput || slots[currentQ.key]}
                onChange={(e) => setAnswerInput(e.target.value)}
                placeholder={currentQ.placeholder}
                className="min-h-12 flex-1 rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-4 py-2.5 text-base focus:border-[#722F37] focus:outline-none"
              />
              <button type="submit" className="min-h-12 rounded-xl bg-[#722F37] px-5 text-sm font-semibold text-[#FFFCF6] cursor-pointer">
                Next Step
              </button>
            </form>

            {/* Quick Step Dots to jump/correct */}
            <div className="flex flex-wrap gap-1.5 pt-2">
              {QUESTIONS.map((q, idx) => (
                <button
                  key={q.key}
                  type="button"
                  onClick={() => {
                    setAnswerInput("");
                    setStep(idx);
                  }}
                  className={`rounded-lg px-2.5 py-1 text-xs font-semibold cursor-pointer ${
                    idx === step
                      ? "bg-[#722F37] text-white"
                      : slots[q.key]
                        ? "bg-emerald-100 text-emerald-900"
                        : "bg-[#F7F3EA] text-[#26231F]/70"
                  }`}
                >
                  {idx + 1}
                </button>
              ))}
            </div>
          </div>

          {/* Photograph Upload */}
          <ImageUploadControl
            label="Real Product Photographs (No Catalogue Substitutions)"
            helperText="Take or upload clear photos of your woven cloth (camera or gallery)."
            multiple
            buttonSize="large"
            onFilesSelected={(files) => {
              setPhotos(files);
              if (files[0]) {
                setPhotoPreviewUrl(URL.createObjectURL(files[0]));
              } else {
                setPhotoPreviewUrl(null);
              }
            }}
          />

          {/* Simple Visual Summary Card */}
          <div className="rounded-3xl border border-[#EDE2D4] bg-[#FFFCF6] p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-heritage text-xl font-bold text-[#722F37]">Visual Summary (Tap to Edit)</h3>
              <button
                type="button"
                disabled={busy}
                onClick={() => void askAiForPriceAndDescription()}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#B68B45]/50 bg-[#F7F3EA] px-3 py-1.5 text-xs font-semibold text-[#722F37] cursor-pointer"
              >
                <Sparkles className="h-3.5 w-3.5" /> Check Pricing &amp; Draft Description
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs">
              {QUESTIONS.map((q, idx) => (
                <button
                  key={q.key}
                  type="button"
                  onClick={() => {
                    setAnswerInput("");
                    setStep(idx);
                  }}
                  className="text-left rounded-xl bg-[#F7F3EA] p-2.5 hover:bg-[#EDE2D4] cursor-pointer"
                >
                  <div className="text-[10px] font-bold uppercase text-[#722F37] flex items-center justify-between">
                    {q.key.replace(/_/g, " ")} <Edit3 className="h-3 w-3" />
                  </div>
                  <div className="font-semibold truncate mt-0.5">{slots[q.key] || "Not set"}</div>
                </button>
              ))}
            </div>

            {pricingPreview && (
              <div className="rounded-xl border border-[#B68B45]/40 bg-[#EDE2D4]/50 p-3 text-xs space-y-1">
                <div>
                  <strong>Min Permitted Price:</strong> {formatINR(Number(pricingPreview.minimum_permitted_unit_price_paise))} •{" "}
                  <strong>Estimated Profit:</strong> {formatINR(Number(pricingPreview.estimated_artisan_profit_paise))}
                </div>
                {slots.description && <div className="italic">AI Description: {slots.description}</div>}
              </div>
            )}

            {/* Simple Listing Preview Card + Explicit Controls */}
            <div className="rounded-2xl border border-[#B68B45]/50 bg-[#F7F3EA] p-4 space-y-3">
              <div className="flex items-center justify-between">
                <div className="font-heritage text-lg font-bold text-[#722F37]">Listing Preview</div>
                <button
                  type="button"
                  onClick={() => setShowListingPreview((v) => !v)}
                  className="text-xs font-semibold text-[#722F37] underline cursor-pointer"
                >
                  {showListingPreview ? "Hide Preview" : "Preview Before Publishing"}
                </button>
              </div>
              <div className="flex gap-3 items-start">
                {photoPreviewUrl ? (
                  <img src={photoPreviewUrl} alt="Uploaded preview" className="h-20 w-20 rounded-xl object-cover border border-[#EDE2D4] shrink-0" />
                ) : (
                  <div className="h-20 w-20 rounded-xl bg-[#EDE2D4] flex items-center justify-center text-[11px] text-[#722F37] shrink-0 text-center px-1">
                    No photo yet
                  </div>
                )}
                <div className="text-xs space-y-1 flex-1 min-w-0">
                  <div className="font-heritage text-base font-bold text-[#26231F] truncate">
                    {slots.name || "Untitled Artisan Cloth"}
                  </div>
                  <div className="text-[#26231F]/80 line-clamp-2">
                    {slots.description || `${slots.textile_style || "Handloom"} ${slots.fabric_material || ""} (${slots.region || "India"})`}
                  </div>
                  <div className="font-semibold text-[#722F37]">
                    Selling Price: INR {slots.asking_price_inr || "0"} · Stock: {slots.available_stock || "0"}
                  </div>
                </div>
              </div>
            </div>

            {msg && <div className="rounded-xl bg-[#EDE2D4] px-3.5 py-2.5 text-xs font-semibold text-[#722F37]">{msg}</div>}

            <div className="flex flex-wrap gap-2.5 pt-2">
              <button
                type="button"
                disabled={busy || !slots.name || !slots.fabric_material || !slots.asking_price_inr}
                onClick={() => void handleApprovePublish()}
                className="inline-flex min-h-12 items-center gap-2 rounded-xl bg-emerald-800 px-5 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-50 cursor-pointer"
              >
                <CheckCircle2 className="h-5 w-5" /> Publish Product
              </button>

              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setShowListingPreview(false);
                  setStep(0);
                  setAnswerInput("");
                }}
                className="min-h-12 rounded-xl border border-[#B68B45]/60 bg-[#FFFCF6] px-4 text-sm font-semibold text-[#26231F] hover:bg-[#EDE2D4] cursor-pointer"
              >
                Edit
              </button>

              <button
                type="button"
                disabled={busy || !slots.name || !slots.fabric_material || !slots.asking_price_inr}
                onClick={() => void handleSaveDraftOnly()}
                className="min-h-12 rounded-xl bg-[#722F37] px-5 text-sm font-semibold text-[#FFFCF6] hover:bg-[#5A2229] disabled:opacity-50 cursor-pointer"
              >
                {busy ? "Saving..." : "Save Draft"}
              </button>

              <button
                type="button"
                disabled={busy}
                onClick={() => navigate("/seller/products")}
                className="min-h-12 rounded-xl border border-red-300 bg-red-50 px-4 text-sm font-semibold text-red-900 hover:bg-red-100 cursor-pointer"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>

        <div className="lg:col-span-5">
          <AiAssistantWidget
            productId={createdProductId}
            currentPage="seller-product-create"
            initialPrompt={`Please guide me simply in ${languageName} on this step: "${currentQ.prompt}"`}
            contextSummaryLabel={
              createdProductId
                ? `Draft Listing #${createdProductId} — ${slots.name || "New Product"}`
                : `Step ${step + 1}/${QUESTIONS.length} — ${currentQ.key.replace(/_/g, " ")}`
            }
            onVoiceTranscript={(txt) => {
              const cleaned = txt.trim();
              if (!cleaned) return;
              setAnswerInput(cleaned);
              setSlots((prev) => ({ ...prev, [currentQ.key]: cleaned }));
            }}
          />
        </div>
      </div>
    </div>
  );
}
