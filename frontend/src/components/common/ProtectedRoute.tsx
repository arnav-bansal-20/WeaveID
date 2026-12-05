import React from "react";
import { Navigate, useLocation } from "react-router-dom";
import { getHomePathForRole, useAuth } from "../../contexts/AuthContext";

interface ProtectedRouteProps {
  allowedRoles: Array<"buyer" | "artisan" | "admin">;
  children: React.ReactNode;
}

export function ProtectedRoute({ allowedRoles, children }: ProtectedRouteProps) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F7F3EA]">
        <div className="rounded-xl border border-[#EDE2D4] bg-[#FFFCF6] px-6 py-4 text-[#722F37] font-medium">
          Verifying authenticated session...
        </div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  if (!allowedRoles.includes(user.role)) {
    return <Navigate to={getHomePathForRole(user.role)} replace />;
  }

  return <>{children}</>;
}
