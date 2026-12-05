import { useRef, useState } from "react";
import { Camera, ImagePlus, Trash2, UploadCloud } from "lucide-react";

interface ImageUploadControlProps {
  label?: string;
  helperText?: string;
  preserveFingerprintQuality?: boolean;
  multiple?: boolean;
  onFilesSelected: (files: File[]) => void;
  buttonSize?: "normal" | "large";
}

async function maybeCompressForRuralUpload(file: File): Promise<File> {
  if (!file.type.startsWith("image/") || file.size < 900_000) return file;
  return await new Promise((resolve) => {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      URL.revokeObjectURL(url);
      const maxDim = 1400;
      let { width, height } = img;
      if (width <= maxDim && height <= maxDim) {
        resolve(file);
        return;
      }
      const scale = Math.min(maxDim / width, maxDim / height);
      width = Math.round(width * scale);
      height = Math.round(height * scale);
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext("2d");
      if (!ctx) {
        resolve(file);
        return;
      }
      ctx.drawImage(img, 0, 0, width, height);
      canvas.toBlob(
        (blob) => {
          if (!blob) {
            resolve(file);
            return;
          }
          resolve(new File([blob], file.name.replace(/\.\w+$/, ".jpg"), { type: "image/jpeg" }));
        },
        "image/jpeg",
        0.86,
      );
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      resolve(file);
    };
    img.src = url;
  });
}

export function ImageUploadControl({
  label = "Upload Photograph",
  helperText = "Use camera, phone gallery, or drag and drop.",
  preserveFingerprintQuality = false,
  multiple = false,
  onFilesSelected,
  buttonSize = "normal",
}: ImageUploadControlProps) {
  const cameraRef = useRef<HTMLInputElement>(null);
  const galleryRef = useRef<HTMLInputElement>(null);
  const [previews, setPreviews] = useState<Array<{ file: File; url: string }>>([]);
  const [dragOver, setDragOver] = useState(false);

  const handleFiles = async (list: FileList | null) => {
    if (!list || list.length === 0) return;
    const raw = Array.from(list);
    const processed = preserveFingerprintQuality
      ? raw
      : await Promise.all(raw.map((f) => maybeCompressForRuralUpload(f)));
    const mapped = processed.map((f) => ({ file: f, url: URL.createObjectURL(f) }));
    const next = multiple ? [...previews, ...mapped] : mapped;
    if (!multiple) {
      previews.forEach((p) => URL.revokeObjectURL(p.url));
    }
    setPreviews(next);
    onFilesSelected(next.map((n) => n.file));
  };

  const removeAt = (idx: number) => {
    const removed = previews[idx];
    if (removed) URL.revokeObjectURL(removed.url);
    const next = previews.filter((_, i) => i !== idx);
    setPreviews(next);
    onFilesSelected(next.map((n) => n.file));
  };

  const btnCls =
    buttonSize === "large"
      ? "min-h-14 px-5 py-3 text-base font-semibold"
      : "min-h-11 px-4 py-2 text-sm font-semibold";

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDragOver(true);
      }}
      onDragLeave={() => setDragOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragOver(false);
        void handleFiles(e.dataTransfer.files);
      }}
      className={`rounded-2xl border-2 border-dashed p-4 transition-colors ${
        dragOver ? "border-[#722F37] bg-[#EDE2D4]/70" : "border-[#B68B45]/50 bg-[#FFFCF6]"
      }`}
    >
      <div className="font-semibold text-[#26231F]">{label}</div>
      <p className="mt-1 text-xs text-[#26231F]/75">
        {helperText}{" "}
        {preserveFingerprintQuality && (
          <span className="font-medium text-[#722F37]">Full original image quality preserved for fabric verification.</span>
        )}
      </p>

      <div className="mt-3 flex flex-wrap gap-2.5">
        <button
          type="button"
          onClick={() => cameraRef.current?.click()}
          className={`inline-flex items-center gap-2 rounded-xl bg-[#722F37] text-[#FFFCF6] hover:bg-[#5A2229] cursor-pointer ${btnCls}`}
        >
          <Camera className="h-5 w-5" />
          Camera Capture
        </button>
        <button
          type="button"
          onClick={() => galleryRef.current?.click()}
          className={`inline-flex items-center gap-2 rounded-xl border border-[#722F37]/40 bg-[#F7F3EA] text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer ${btnCls}`}
        >
          <ImagePlus className="h-5 w-5" />
          Choose from Gallery
        </button>
        <span className="inline-flex items-center gap-1.5 text-xs text-[#26231F]/65 px-2">
          <UploadCloud className="h-4 w-4 text-[#B68B45]" /> Or drop image here
        </span>
      </div>

      <input
        ref={cameraRef}
        type="file"
        accept="image/*"
        capture="environment"
        className="hidden"
        onChange={(e) => void handleFiles(e.target.files)}
      />
      <input
        ref={galleryRef}
        type="file"
        accept="image/*"
        multiple={multiple}
        className="hidden"
        onChange={(e) => void handleFiles(e.target.files)}
      />

      {previews.length > 0 && (
        <div className="mt-4 grid grid-cols-2 sm:grid-cols-3 gap-3">
          {previews.map((p, idx) => (
            <div key={p.url} className="relative rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] p-2">
              <img src={p.url} alt={p.file.name} className="h-28 w-full rounded-lg object-cover" />
              <div className="mt-1.5 flex items-center justify-between gap-1 text-xs">
                <span className="truncate text-[#26231F]">{p.file.name}</span>
                <button
                  type="button"
                  aria-label={`Remove ${p.file.name}`}
                  onClick={() => removeAt(idx)}
                  className="rounded p-1 text-red-700 hover:bg-red-50 cursor-pointer"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
