import { useEffect, useMemo, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Pause, Play, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { type CatalogueItem } from "../../api/client";
import { formatINR } from "../../i18n/translations";

interface HeroSlideshowProps {
  items: CatalogueItem[];
}

const SLIDE_INTERVAL_MS = 2000;

export function HeroSlideshow({ items }: HeroSlideshowProps) {
  const slides = useMemo(() => {
    if (!items.length) return [];
    const chosen: CatalogueItem[] = [];
    const usedIds = new Set<string>();
    const addOne = (item: CatalogueItem | undefined) => {
      if (item && !usedIds.has(item.id)) {
        chosen.push(item);
        usedIds.add(item.id);
      }
    };

    // Guarantee coverage of all 5 batches (batch_01-batch_05)
    for (const batch of ["batch_01", "batch_02", "batch_03", "batch_04", "batch_05"]) {
      addOne(
        items.find(
          (i) => (i.source_batch || "").toLowerCase().includes(batch) && !usedIds.has(i.id),
        ),
      );
    }

    // Guarantee representation of all required clothing themes:
    // everyday_sarees, signature_sarees, menswear/kurtas, regional (state + UT), and festive
    const requiredCollections = [
      "everyday_sarees",
      "signature_sarees",
      "everyday_menswear",
      "signature_kurtas",
      "regional_state",
      "regional_union_territory",
      "festive",
      "everyday_womenswear",
    ];
    for (const col of requiredCollections) {
      addOne(items.find((i) => i.collection === col && !usedIds.has(i.id)));
    }

    for (const it of items) {
      if (chosen.length >= 12) break;
      addOne(it);
    }
    return chosen;
  }, [items]);

  const [index, setIndex] = useState(0);
  const [pausedByUser, setPausedByUser] = useState(false);
  const [hoverOrFocusPaused, setHoverOrFocusPaused] = useState(false);
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(false);
  const touchStartX = useRef<number | null>(null);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setPrefersReducedMotion(mq.matches);
    const onChange = (e: MediaQueryListEvent) => setPrefersReducedMotion(e.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  const effectivePaused = pausedByUser || hoverOrFocusPaused || prefersReducedMotion || slides.length <= 1;

  useEffect(() => {
    if (effectivePaused) return;
    const timer = window.setInterval(() => {
      setIndex((prev) => (prev + 1) % slides.length);
    }, SLIDE_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [effectivePaused, slides.length]);

  // Preload next slide image cleanly
  useEffect(() => {
    if (slides.length < 2) return;
    const nextItem = slides[(index + 1) % slides.length];
    const preload = new Image();
    preload.src = nextItem.image_url;
  }, [index, slides]);

  if (!slides.length) {
    return (
      <div className="rounded-3xl border border-[#EDE2D4] bg-[#FFFCF6] p-10 text-center text-[#722F37]">
        Loading Indian heritage collections...
      </div>
    );
  }

  const current = slides[index % slides.length];

  const handleManualStep = (delta: number) => {
    // Stop autoplay when user interacts manually with slide controls
    setPausedByUser(true);
    setIndex((prev) => (prev + delta + slides.length) % slides.length);
  };

  const formatCollection = (col: string) =>
    col
      .replace(/_/g, " ")
      .replace(/\b\w/g, (c) => c.toUpperCase());

  return (
    <section
      aria-roledescription="carousel"
      aria-label="Featured Indian Clothing Collections Slideshow"
      onMouseMove={() => setHoverOrFocusPaused(true)}
      onMouseLeave={() => setHoverOrFocusPaused(false)}
      onFocusCapture={() => setHoverOrFocusPaused(true)}
      onBlurCapture={() => setHoverOrFocusPaused(false)}
      onTouchStart={(e) => {
        touchStartX.current = e.touches[0]?.clientX ?? null;
      }}
      onTouchEnd={(e) => {
        if (touchStartX.current === null) return;
        const endX = e.changedTouches[0]?.clientX ?? touchStartX.current;
        const diff = endX - touchStartX.current;
        if (Math.abs(diff) > 35) {
          handleManualStep(diff < 0 ? 1 : -1);
        }
        touchStartX.current = null;
      }}
      className="relative overflow-hidden rounded-3xl border border-[#B68B45]/45 bg-[#FFFCF6] shadow-md"
    >
      <div className="grid grid-cols-1 md:grid-cols-12 items-center min-h-[340px]">
        <div className="md:col-span-6 p-6 sm:p-10 flex flex-col justify-center space-y-4">
          <div className="inline-flex w-fit items-center gap-1.5 rounded-full border border-[#B68B45]/50 bg-[#F7F3EA] px-3 py-1 text-xs font-semibold text-[#722F37]">
            <Sparkles className="h-3.5 w-3.5 text-[#B68B45]" />
            {formatCollection(current.collection)} • {current.region}
          </div>

          <h2
            data-testid="hero-slide-title"
            className="font-heritage text-3xl sm:text-4xl font-bold text-[#26231F] leading-tight transition-opacity duration-300"
          >
            {current.name}
          </h2>

          <p className="text-sm text-[#26231F]/80">
            Curated style across 28 States &amp; 8 Union Territories • Indicative Price:{" "}
            <strong className="text-[#722F37]">
              {current.min_reference_price_paise > 0 && current.max_reference_price_paise > current.min_reference_price_paise
                ? `${formatINR(current.min_reference_price_paise)} – ${formatINR(current.max_reference_price_paise)}`
                : formatINR(current.reference_price_paise)}
            </strong>{" "}
            ({current.pricing_status === "REFERENCE_MARKET_RATE" ? "Market Reference" : "Simulated Price"}).
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link
              to={`/buyer/catalogue/${current.id}`}
              className="inline-flex items-center rounded-xl bg-[#722F37] px-5 py-2.5 text-sm font-semibold text-[#FFFCF6] hover:bg-[#5A2229]"
            >
              View Style Details
            </Link>
            <Link
              to={`/buyer/catalogue?collection=${encodeURIComponent(current.collection)}`}
              className="inline-flex items-center rounded-xl border border-[#722F37]/40 bg-[#F7F3EA] px-4 py-2.5 text-sm font-semibold text-[#722F37] hover:bg-[#EDE2D4]"
            >
              Explore {formatCollection(current.collection)}
            </Link>
          </div>
        </div>

        <Link
          to={`/buyer/catalogue/${current.id}`}
          className="md:col-span-6 relative h-72 sm:h-80 md:h-[380px] bg-[#EDE2D4] block"
        >
          <img
            key={current.id}
            src={current.image_url}
            alt={current.name}
            className="h-full w-full object-contain p-3 transition-opacity duration-300"
          />
          <span className="absolute bottom-3 right-3 rounded-lg bg-[#26231F]/80 px-2.5 py-1 text-[11px] text-[#F7F3EA]">
            Reference Style • {current.id}
          </span>
        </Link>
      </div>

      {/* Controls Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#EDE2D4] bg-[#F7F3EA]/90 px-4 py-2.5">
        <div className="flex items-center gap-2">
          <button
            type="button"
            aria-label="Previous slide"
            onClick={() => handleManualStep(-1)}
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[#B68B45]/50 bg-[#FFFCF6] text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer"
          >
            <ChevronLeft className="h-5 w-5" />
          </button>
          <button
            type="button"
            aria-label={pausedByUser ? "Resume slideshow" : "Pause slideshow"}
            onClick={() => setPausedByUser((p) => !p)}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#B68B45]/50 bg-[#FFFCF6] px-3 text-xs font-semibold text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer"
          >
            {pausedByUser ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
            {pausedByUser ? "Resume" : "Pause"}
          </button>
          <button
            type="button"
            aria-label="Next slide"
            onClick={() => handleManualStep(1)}
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[#B68B45]/50 bg-[#FFFCF6] text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer"
          >
            <ChevronRight className="h-5 w-5" />
          </button>
        </div>

        <div className="flex items-center gap-1.5" role="tablist" aria-label="Slide pagination">
          {slides.map((s, idx) => (
            <button
              key={s.id}
              type="button"
              role="tab"
              aria-selected={idx === index}
              aria-label={`Slide ${idx + 1}: ${s.name}`}
              onClick={() => {
                setPausedByUser(true);
                setIndex(idx);
              }}
              className={`h-2.5 rounded-full transition-all cursor-pointer ${
                idx === index ? "w-6 bg-[#722F37]" : "w-2.5 bg-[#B68B45]/45 hover:bg-[#B68B45]"
              }`}
            />
          ))}
        </div>
      </div>
    </section>
  );
}
