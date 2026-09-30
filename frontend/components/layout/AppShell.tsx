"use client";

import { useCallback, useEffect, useState, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import { Header } from "@/components/layout/Header";
import { Sidebar } from "@/components/layout/Sidebar";

const STORAGE_KEY = "lr-sidebar-collapsed";

export function AppShell({
  active,
  searchValue,
  onSearchChange,
  searchPlaceholder,
  mainClassName = "flex-1 p-6 lg:p-8",
  children,
}: {
  active?: string;
  searchValue?: string;
  onSearchChange?: (value: string) => void;
  searchPlaceholder?: string;
  mainClassName?: string;
  children: ReactNode;
}) {
  const [collapsed, setCollapsed] = useState(false);

  // Restore persisted preference after mount (avoids hydration mismatch).
  useEffect(() => {
    try {
      if (localStorage.getItem(STORAGE_KEY) === "1") setCollapsed(true);
    } catch {
      /* storage unavailable — stay expanded */
    }
  }, []);

  const toggle = useCallback(() => {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(STORAGE_KEY, next ? "1" : "0");
      } catch {
        /* ignore */
      }
      return next;
    });
  }, []);

  const [mobileOpen, setMobileOpen] = useState(false);

  // Header menu button: collapse sidebar on desktop, open the drawer on mobile.
  const handleMenuClick = useCallback(() => {
    if (typeof window !== "undefined" && window.matchMedia("(min-width: 1024px)").matches) {
      toggle();
    } else {
      setMobileOpen(true);
    }
  }, [toggle]);

  const closeMobile = useCallback(() => setMobileOpen(false), []);

  // Close the drawer on Escape and whenever navigation happens.
  const pathname = usePathname();
  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);
  useEffect(() => {
    if (!mobileOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobileOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [mobileOpen]);

  return (
    <div className="flex min-h-screen bg-[#f2f5f9]">
      <Sidebar active={active} collapsed={collapsed} />
      {/* Mobile drawer — the sidebar is hidden below lg, so this is the only nav on phones */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            type="button"
            aria-label="Close navigation menu"
            onClick={closeMobile}
            className="absolute inset-0 cursor-default bg-slate-900/60"
          />
          <div className="absolute inset-y-0 left-0 w-72 max-w-[85vw] overflow-y-auto bg-[#0d1f36] shadow-2xl">
            <Sidebar active={active} collapsed={false} forceVisible />
          </div>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          searchValue={searchValue}
          onSearchChange={onSearchChange}
          searchPlaceholder={searchPlaceholder}
          onMenuClick={handleMenuClick}
          sidebarCollapsed={collapsed}
        />
        <main className={mainClassName}>{children}</main>
      </div>
    </div>
  );
}
