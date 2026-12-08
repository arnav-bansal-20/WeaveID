import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "./components/common/ProtectedRoute";
import { AuthProvider } from "./contexts/AuthContext";
import { CartProvider } from "./contexts/CartContext";
import { LanguageProvider } from "./contexts/LanguageContext";
import { BuyerLayout } from "./layouts/BuyerLayout";
import { SellerLayout } from "./layouts/SellerLayout";
import { BuyerCatalogueDetailPage } from "./pages/buyer/BuyerCatalogueDetailPage";
import { BuyerCataloguePage } from "./pages/buyer/BuyerCataloguePage";
import { BuyerHomePage } from "./pages/buyer/BuyerHomePage";
import {
  BuyerAssistantPage,
  BuyerCartPage,
  BuyerDisputesPage,
  BuyerEscrowPage,
  BuyerNegotiationsPage,
  BuyerOrderDetailPage,
  BuyerOrdersPage,
  BuyerProfilePage,
  BuyerRequirementsPage,
} from "./pages/buyer/BuyerMarketplacePages";
import { BuyerProductDetailPage } from "./pages/buyer/BuyerProductDetailPage";
import { LoginPage, RegisterPage } from "./pages/common/AuthPages";
import { LandingPage } from "./pages/common/LandingPage";
import { VerificationCentrePage } from "./pages/common/VerificationCentrePage";
import { SellerHomePage } from "./pages/seller/SellerHomePage";
import { SellerVoiceProductPage } from "./pages/seller/SellerVoiceProductPage";
import {
  SellerApprovalsPage,
  SellerAssistantPage,
  SellerBuyersPage,
  SellerEscrowPage,
  SellerMoneyPage,
  SellerNegotiationsPage,
  SellerOrdersPage,
  SellerProductsPage,
  SellerProfilePage,
} from "./pages/seller/SellerWorkspacePages";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <LanguageProvider>
        <AuthProvider>
          <CartProvider>
            <BrowserRouter>
              <Routes>
                {/* Common Routes */}
                <Route path="/" element={<LandingPage />} />
                <Route path="/login" element={<LoginPage />} />
                <Route path="/register" element={<RegisterPage />} />
                <Route
                  path="/verify"
                  element={
                    <ProtectedRoute allowedRoles={["buyer", "artisan", "admin"]}>
                      <VerificationCentrePage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/verify/history"
                  element={
                    <ProtectedRoute allowedRoles={["buyer", "artisan", "admin"]}>
                      <VerificationCentrePage historyOnly />
                    </ProtectedRoute>
                  }
                />

                {/* Protected Buyer Marketplace Portal */}
                <Route
                  path="/buyer"
                  element={
                    <ProtectedRoute allowedRoles={["buyer", "admin"]}>
                      <BuyerLayout />
                    </ProtectedRoute>
                  }
                >
                  <Route index element={<BuyerHomePage />} />
                  <Route path="catalogue" element={<BuyerCataloguePage />} />
                  <Route path="catalogue/:catalogueId" element={<BuyerCatalogueDetailPage />} />
                  <Route path="products/:id" element={<BuyerProductDetailPage />} />
                  <Route path="assistant" element={<BuyerAssistantPage />} />
                  <Route path="cart" element={<BuyerCartPage />} />
                  <Route path="requirements" element={<BuyerRequirementsPage />} />
                  <Route path="negotiations" element={<BuyerNegotiationsPage />} />
                  <Route path="orders" element={<BuyerOrdersPage />} />
                  <Route path="orders/:id" element={<BuyerOrderDetailPage />} />
                  <Route path="escrow/:id" element={<BuyerEscrowPage />} />
                  <Route path="disputes" element={<BuyerDisputesPage />} />
                  <Route path="profile" element={<BuyerProfilePage />} />
                </Route>

                {/* Protected Rural-Friendly Seller (Artisan) Portal */}
                <Route
                  path="/seller"
                  element={
                    <ProtectedRoute allowedRoles={["artisan", "admin"]}>
                      <SellerLayout />
                    </ProtectedRoute>
                  }
                >
                  <Route index element={<SellerHomePage />} />
                  <Route path="assistant" element={<SellerAssistantPage />} />
                  <Route path="products" element={<SellerProductsPage />} />
                  <Route path="products/new" element={<SellerVoiceProductPage />} />
                  <Route path="buyers" element={<SellerBuyersPage />} />
                  <Route path="negotiations" element={<SellerNegotiationsPage />} />
                  <Route path="orders" element={<SellerOrdersPage />} />
                  <Route path="approvals" element={<SellerApprovalsPage />} />
                  <Route path="money" element={<SellerMoneyPage />} />
                  <Route path="escrow/:id" element={<SellerEscrowPage />} />
                  <Route path="profile" element={<SellerProfilePage />} />
                </Route>

                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </BrowserRouter>
          </CartProvider>
        </AuthProvider>
      </LanguageProvider>
    </QueryClientProvider>
  );
}

export default App;
