"use client";

import { useCallback, useEffect, useState, type ReactNode } from "react";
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

  return (
    <div className="flex min-h-screen bg-[#f2f5f9]">
      <Sidebar active={active} collapsed={collapsed} />
      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          searchValue={searchValue}
          onSearchChange={onSearchChange}
          searchPlaceholder={searchPlaceholder}
          onMenuClick={toggle}
          sidebarCollapsed={collapsed}
        />
        <main className={mainClassName}>{children}</main>
      </div>
    </div>
  );
}
