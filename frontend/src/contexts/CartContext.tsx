import React, { createContext, useContext, useState } from "react";
import { type ProductItem } from "../api/client";

export interface CartEntry {
  product: ProductItem;
  quantity: number;
}

interface CartContextValue {
  items: CartEntry[];
  addItem: (product: ProductItem, qty?: number) => void;
  updateQty: (productId: number, qty: number) => void;
  removeItem: (productId: number) => void;
  clearCart: () => void;
  totalCount: number;
  totalPaise: number;
}

const CartContext = createContext<CartContextValue | undefined>(undefined);
const CART_KEY = "weaveid_cart_v1";

export function CartProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<CartEntry[]>(() => {
    try {
      const raw = localStorage.getItem(CART_KEY);
      return raw ? (JSON.parse(raw) as CartEntry[]) : [];
    } catch {
      return [];
    }
  });

  const persist = (next: CartEntry[]) => {
    setItems(next);
    localStorage.setItem(CART_KEY, JSON.stringify(next));
  };

  const addItem = (product: ProductItem, qty = 1) => {
    const safeQty = Math.max(1, Math.min(qty, Math.max(1, product.available_stock)));
    const existing = items.find((i) => i.product.id === product.id);
    if (existing) {
      persist(
        items.map((i) =>
          i.product.id === product.id
            ? { ...i, product, quantity: Math.min(i.quantity + safeQty, Math.max(1, product.available_stock)) }
            : i,
        ),
      );
    } else {
      persist([...items, { product, quantity: safeQty }]);
    }
  };

  const updateQty = (productId: number, qty: number) => {
    if (qty <= 0) {
      removeItem(productId);
      return;
    }
    persist(
      items.map((i) =>
        i.product.id === productId ? { ...i, quantity: Math.min(qty, Math.max(1, i.product.available_stock)) } : i,
      ),
    );
  };

  const removeItem = (productId: number) => {
    persist(items.filter((i) => i.product.id !== productId));
  };

  const clearCart = () => persist([]);

  const totalCount = items.reduce((s, i) => s + i.quantity, 0);
  const totalPaise = items.reduce((s, i) => s + i.quantity * i.product.asking_price_paise, 0);

  return (
    <CartContext.Provider value={{ items, addItem, updateQty, removeItem, clearCart, totalCount, totalPaise }}>
      {children}
    </CartContext.Provider>
  );
}

export function useCart() {
  const ctx = useContext(CartContext);
  if (!ctx) throw new Error("useCart must be used within CartProvider");
  return ctx;
}
