"use client";

import * as React from "react";
import { useUserStore, useThemeStore, useCommandPaletteStore } from "@/lib/store";
import { cn } from "@/lib/utils";
import { useSidebarStore } from "@/lib/store";
import {
  Search,
  Bell,
  Sun,
  Moon,
  User,
  LogOut,
  Settings,
  ChevronDown,
} from "lucide-react";

export function Header() {
  const { user } = useUserStore();
  const { theme, setTheme } = useThemeStore();
  const { isCollapsed } = useSidebarStore();
  const { open: openCommandPalette } = useCommandPaletteStore();
  const [showUserMenu, setShowUserMenu] = React.useState(false);

  const toggleTheme = () => {
    setTheme(theme === "dark" ? "light" : "dark");
  };

  return (
    <header
      className={cn(
        "fixed top-0 right-0 z-20 h-11 border-b border-border/40 bg-background/95 backdrop-blur-sm transition-all duration-200",
        isCollapsed ? "left-11" : "left-48"
      )}
    >
      <div className="flex h-full items-center justify-between px-4">
        {/* Left: Breadcrumb or Page title */}
        <div className="flex items-center gap-4">
          {/* Could add breadcrumbs here */}
        </div>

        {/* Right: Actions */}
        <div className="flex items-center gap-2">
          {/* Search */}
          <button
            onClick={openCommandPalette}
            className="flex h-8 w-8 items-center justify-center rounded-md hover:bg-accent transition-colors"
            title="Search (⌘K)"
          >
            <Search className="h-4 w-4 text-muted-foreground" />
          </button>

          {/* Notifications */}
          <button
            className="relative flex h-8 w-8 items-center justify-center rounded-md hover:bg-accent transition-colors"
            title="Notifications"
          >
            <Bell className="h-4 w-4 text-muted-foreground" />
            <span className="absolute right-1 top-1 h-2 w-2 rounded-full bg-destructive" />
          </button>

          {/* Theme Toggle */}
          <button
            onClick={toggleTheme}
            className="flex h-8 w-8 items-center justify-center rounded-md hover:bg-accent transition-colors"
            title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
          >
            {theme === "dark" ? (
              <Sun className="h-4 w-4 text-muted-foreground" />
            ) : (
              <Moon className="h-4 w-4 text-muted-foreground" />
            )}
          </button>

          {/* User Menu */}
          <div className="relative ml-2">
            <button
              onClick={() => setShowUserMenu(!showUserMenu)}
              className="flex items-center gap-2 rounded-md px-2 py-1.5 hover:bg-accent transition-colors"
            >
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-primary text-primary-foreground text-xs font-medium">
                {user?.name?.charAt(0) || "U"}
              </div>
              <ChevronDown className="h-4 w-4 text-muted-foreground" />
            </button>

            {showUserMenu && (
              <>
                <div
                  className="fixed inset-0 z-10"
                  onClick={() => setShowUserMenu(false)}
                />
                <div className="absolute right-0 top-full z-20 mt-1 w-48 rounded-lg border border-border bg-popover py-1 shadow-lg">
                  <div className="px-3 py-2 border-b border-border">
                    <p className="text-sm font-medium">{user?.name || "User"}</p>
                    <p className="text-xs text-muted-foreground">{user?.email || "user@example.com"}</p>
                  </div>
                  <button className="flex w-full items-center gap-2 px-3 py-2 text-sm hover:bg-accent transition-colors">
                    <User className="h-4 w-4" />
                    Profile
                  </button>
                  <button className="flex w-full items-center gap-2 px-3 py-2 text-sm hover:bg-accent transition-colors">
                    <Settings className="h-4 w-4" />
                    Settings
                  </button>
                  <div className="my-1 h-px bg-border" />
                  <button className="flex w-full items-center gap-2 px-3 py-2 text-sm text-destructive hover:bg-accent transition-colors">
                    <LogOut className="h-4 w-4" />
                    Sign out
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
