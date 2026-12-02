import React from 'react';
import { Link } from 'react-router-dom';
import { Heart, ShieldCheck, ArrowRight } from 'lucide-react';
import { useApp } from '../context/AppContext';

export default function ProductCard({ product, showArtisan = false }) {
  const { favorites, toggleFavorite } = useApp();
  const isFav = favorites.includes(product.id);

  return (
    <article className="group bg-white rounded-2xl border border-[#B58A45]/20 shadow-sm hover:shadow-md transition-all duration-200 overflow-hidden flex flex-col">
      {/* Image */}
      <div className="relative aspect-[4/3] overflow-hidden bg-[#EDE6D4]">
        <img
          src={product.image}
          alt={product.name}
          className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"
        />

        {/* Top badges */}
        <div className="absolute top-3 left-3 right-3 flex items-start justify-between gap-2">
          {product.verified ? (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#234638]/90 text-[#F7F3E9] text-xs font-medium backdrop-blur-sm">
              <ShieldCheck className="w-3.5 h-3.5 text-[#B58A45]" />
              Verified Handloom
            </span>
          ) : (
            <span className="inline-flex items-center px-2.5 py-1 rounded-full bg-[#A85D42]/90 text-white text-xs font-medium">
              Pending Fingerprint
            </span>
          )}

          <button
            type="button"
            onClick={() => toggleFavorite(product.id)}
            aria-label={isFav ? 'Remove from favourites' : 'Add to favourites'}
            className="p-2 rounded-full bg-white/90 text-[#292923] hover:text-[#A85D42] shadow-sm transition-colors"
          >
            <Heart
              className={`w-4 h-4 ${isFav ? 'fill-[#A85D42] text-[#A85D42]' : ''}`}
            />
          </button>
        </div>

        {/* Handwoven tag */}
        <span className="absolute bottom-3 left-3 px-2.5 py-0.5 rounded-md bg-[#F7F3E9]/95 text-[#234638] text-[11px] font-semibold uppercase tracking-wider border border-[#B58A45]/30">
          {product.craft}
        </span>
      </div>

      {/* Body */}
      <div className="p-5 flex-1 flex flex-col justify-between">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-[#A85D42]">
            {product.state} {product.tradition ? `· ${product.tradition}` : ''}
          </p>
          <h3 className="font-serif text-xl font-semibold text-[#292923] mt-1">
            {product.name}
          </h3>
          {showArtisan && (
            <p className="text-xs text-[#5C5B52] mt-1">
              Artisan: <span className="font-medium text-[#234638]">{product.artisanName}</span>
            </p>
          )}
        </div>

        <div className="mt-4 pt-4 border-t border-[#EDE6D4] flex items-center justify-between">
          <div>
            <span className="text-lg font-semibold text-[#234638]">
              ₹{product.price.toLocaleString('en-IN')}
            </span>
            <span className="block text-[10px] text-[#5C5B52]">
              Sample data · Direct trade
            </span>
          </div>

          <Link
            to={`/product/${product.id}`}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#F7F3E9] hover:bg-[#234638] text-[#234638] hover:text-white text-xs font-semibold border border-[#234638]/20 transition-colors"
          >
            View Product
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      </div>
    </article>
  );
}
