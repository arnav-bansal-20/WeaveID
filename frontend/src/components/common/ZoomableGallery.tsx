import { useState } from "react";
import { Maximize2, Minimize2, X, ZoomIn } from "lucide-react";

export interface GalleryImage {
  id: string | number;
  url: string;
  alt: string;
}

export function ZoomableGallery({ images, badgeText }: { images: GalleryImage[]; badgeText?: string }) {
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [zoomed, setZoomed] = useState(false);
  const [lightboxOpen, setLightboxOpen] = useState(false);
  const [origin, setOrigin] = useState({ x: 50, y: 50 });

  const current = images[selectedIdx] ?? images[0];

  if (!current) {
    return (
      <div className="h-80 rounded-2xl bg-[#EDE2D4] flex items-center justify-center text-sm text-[#722F37]">
        Product photograph unavailable
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div
        onMouseMove={(e) => {
          if (!zoomed) return;
          const rect = e.currentTarget.getBoundingClientRect();
          const x = Math.max(0, Math.min(100, ((e.clientX - rect.left) / rect.width) * 100));
          const y = Math.max(0, Math.min(100, ((e.clientY - rect.top) / rect.height) * 100));
          setOrigin({ x, y });
        }}
        onClick={() => setZoomed((z) => !z)}
        className="relative h-80 sm:h-[420px] rounded-2xl bg-[#EDE2D4] overflow-hidden cursor-zoom-in border border-[#B68B45]/30"
      >
        <img
          src={current.url}
          alt={current.alt}
          style={
            zoomed
              ? { transform: "scale(1.85)", transformOrigin: `${origin.x}% ${origin.y}%` }
              : undefined
          }
          className="h-full w-full object-contain p-2 transition-transform duration-200"
        />

        {badgeText && (
          <span className="absolute top-3 left-3 rounded-lg bg-[#FFFCF6]/90 border border-[#B68B45]/40 px-2.5 py-1 text-[11px] font-semibold text-[#722F37]">
            {badgeText}
          </span>
        )}

        <div className="absolute bottom-3 right-3 flex items-center gap-1.5">
          <button
            type="button"
            aria-label={zoomed ? "Reset zoom" : "Zoom image"}
            onClick={(e) => {
              e.stopPropagation();
              setZoomed((z) => !z);
            }}
            className="inline-flex items-center gap-1 rounded-lg bg-[#26231F]/80 px-2.5 py-1.5 text-xs font-semibold text-[#F7F3EA] hover:bg-[#722F37] cursor-pointer"
          >
            {zoomed ? <Minimize2 className="h-3.5 w-3.5" /> : <ZoomIn className="h-3.5 w-3.5" />}
            {zoomed ? "Reset Zoom" : "Zoom"}
          </button>
          <button
            type="button"
            aria-label="Open full-screen image preview"
            onClick={(e) => {
              e.stopPropagation();
              setLightboxOpen(true);
            }}
            className="inline-flex items-center gap-1 rounded-lg bg-[#26231F]/80 px-2.5 py-1.5 text-xs font-semibold text-[#F7F3EA] hover:bg-[#722F37] cursor-pointer"
          >
            <Maximize2 className="h-3.5 w-3.5" /> Expand
          </button>
        </div>
      </div>

      {images.length > 1 && (
        <div className="flex gap-2.5 overflow-x-auto pb-1">
          {images.map((im, idx) => (
            <button
              key={String(im.id)}
              type="button"
              onClick={() => {
                setSelectedIdx(idx);
                setZoomed(false);
              }}
              className={`h-16 w-16 shrink-0 rounded-xl overflow-hidden border-2 cursor-pointer ${
                idx === selectedIdx ? "border-[#722F37]" : "border-[#EDE2D4] opacity-80 hover:opacity-100"
              }`}
            >
              <img src={im.url} alt={im.alt} className="h-full w-full object-cover bg-[#EDE2D4]" />
            </button>
          ))}
        </div>
      )}

      {lightboxOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Expanded garment preview"
          onClick={() => setLightboxOpen(false)}
          className="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-4"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="relative max-w-4xl w-full rounded-3xl bg-[#FFFCF6] p-4 space-y-3"
          >
            <div className="flex items-center justify-between">
              <span className="font-heritage text-xl font-bold text-[#722F37]">{current.alt}</span>
              <button
                type="button"
                aria-label="Close expanded preview"
                onClick={() => setLightboxOpen(false)}
                className="rounded-lg border border-[#EDE2D4] p-1.5 text-[#722F37] cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <img
              src={current.url}
              alt={current.alt}
              className="max-h-[75vh] w-full rounded-2xl object-contain bg-[#EDE2D4]"
            />
          </div>
        </div>
      )}
    </div>
  );
}
