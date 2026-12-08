import { useState } from "react";
import { Handshake, ShoppingBag, ShoppingCart, Sparkles } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { ordersApi, type ProductItem } from "../../api/client";
import { useCart } from "../../contexts/CartContext";
import { formatINR } from "../../i18n/translations";

interface SellerProductCardProps {
  product: ProductItem;
}

export function SellerProductCard({ product }: SellerProductCardProps) {
  const { addItem } = useCart();
  const navigate = useNavigate();
  const [addedMsg, setAddedMsg] = useState(false);
  const [buying, setBuying] = useState(false);
  const [buyErr, setBuyErr] = useState<string | null>(null);

  const handleBuyNow = async () => {
    if (buying || product.available_stock <= 0) return;
    setBuying(true);
    setBuyErr(null);
    try {
      const ord = await ordersApi.create({
        product_id: product.id,
        quantity: 1,
        unit_price_paise: product.asking_price_paise,
      });
      navigate(`/buyer/orders/${ord.id}`);
    } catch (e) {
      setBuyErr(e instanceof Error ? e.message : "Could not initiate order");
    } finally {
      setBuying(false);
    }
  };

  return (
    <article
      data-testid={`seller-product-card-${product.id}`}
      className="group rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] overflow-hidden hover:border-[#722F37]/60 hover:shadow-sm transition-all flex flex-col"
    >
      <Link to={`/buyer/products/${product.id}`} className="block h-56 bg-[#EDE2D4] overflow-hidden relative">
        {product.images[0] ? (
          <img
            src={product.images[0].image_url}
            alt={product.name}
            loading="lazy"
            decoding="async"
            className="h-full w-full object-cover group-hover:scale-[1.03] transition-transform"
          />
        ) : (
          <div className="h-full flex items-center justify-center text-xs text-[#722F37]/80">
            Artisan Photograph #{product.id}
          </div>
        )}
        <span className="absolute top-2.5 right-2.5 rounded-full bg-[#FFFCF6]/95 border border-[#B68B45]/45 px-2.5 py-0.5 text-[10px] font-bold text-[#722F37]">
          Live Artisan Listing
        </span>
      </Link>

      <div className="p-4 flex-1 flex flex-col justify-between space-y-3">
        <div className="space-y-1">
          <div className="flex justify-between items-start gap-2">
            <Link
              to={`/buyer/products/${product.id}`}
              className="font-heritage text-xl font-bold text-[#26231F] hover:text-[#722F37] leading-snug"
            >
              {product.name}
            </Link>
            <div className="font-bold text-[#722F37] shrink-0">{formatINR(product.asking_price_paise)}</div>
          </div>

          <div className="text-xs text-[#26231F]/75">
            {product.clothing_category} • {product.fabric_material} • {product.region}
          </div>

          <div className="text-xs text-[#722F37] font-medium">
            Seller: {product.seller_name || "WeaveID Artisan"}
            {product.seller_location ? ` (${product.seller_location})` : ""}
          </div>

          <div className="flex items-center justify-between text-xs pt-0.5">
            <span className="rounded-full bg-[#F7F3EA] border border-[#EDE2D4] px-2.5 py-0.5 font-semibold text-[#26231F]">
              Available Stock: {product.available_stock}
            </span>
            <span className="text-[10px] text-emerald-800 font-semibold">Actual Seller Price</span>
          </div>
        </div>

        {buyErr && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-2.5 py-1 text-[11px] text-red-800">
            {buyErr}
          </div>
        )}

        <div className="pt-2 border-t border-[#EDE2D4]/80 grid grid-cols-2 gap-2 text-xs font-semibold">
          <Link
            to={`/buyer/products/${product.id}`}
            className="inline-flex items-center justify-center rounded-xl border border-[#722F37]/35 bg-[#F7F3EA] py-2 px-2 text-[#722F37] hover:bg-[#EDE2D4]"
          >
            View Details
          </Link>

          <button
            type="button"
            disabled={product.available_stock <= 0}
            onClick={() => {
              addItem(product, 1);
              setAddedMsg(true);
              window.setTimeout(() => setAddedMsg(false), 1800);
            }}
            className="inline-flex items-center justify-center gap-1 rounded-xl border border-[#722F37] bg-[#FFFCF6] py-2 px-2 text-[#722F37] hover:bg-[#EDE2D4] disabled:opacity-45 cursor-pointer"
          >
            <ShoppingCart className="h-3.5 w-3.5" />
            {addedMsg ? "Added!" : "Add to Cart"}
          </button>

          <button
            type="button"
            disabled={buying || product.available_stock <= 0}
            onClick={() => void handleBuyNow()}
            className="inline-flex items-center justify-center gap-1 rounded-xl bg-[#722F37] py-2 px-2 text-[#FFFCF6] hover:bg-[#5A2229] disabled:opacity-45 cursor-pointer"
          >
            <ShoppingBag className="h-3.5 w-3.5" />
            {buying ? "Creating..." : "Buy Now"}
          </button>

          <Link
            to={`/buyer/products/${product.id}?action=negotiate`}
            className="inline-flex items-center justify-center gap-1 rounded-xl border border-[#B68B45]/60 bg-[#EDE2D4]/65 py-2 px-2 text-[#26231F] hover:bg-[#EDE2D4]"
          >
            <Handshake className="h-3.5 w-3.5 text-[#722F37]" /> Negotiate Price
          </Link>

          <Link
            to={`/buyer/products/${product.id}#ai-assistant`}
            className="col-span-2 inline-flex items-center justify-center gap-1.5 rounded-xl border border-[#722F37]/25 bg-[#F7F3EA]/80 py-1.5 px-2 text-[#722F37] hover:bg-[#EDE2D4]"
          >
            <Sparkles className="h-3.5 w-3.5" /> Ask AI About This Product
          </Link>
        </div>
      </div>
    </article>
  );
}
