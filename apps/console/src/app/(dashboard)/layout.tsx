"use client";

import { Sidebar } from "@/components/layout/sidebar";
import { Header } from "@/components/layout/header";
import { CommandPalette } from "@/components/layout/command-palette";
import { OnboardingTour } from "@/components/onboarding/onboarding-tour";
import { KeyboardShortcutsHelp, useGlobalKeyboardShortcuts } from "@/components/keyboard/keyboard-shortcuts";
import { useSidebarStore } from "@/lib/store";
import { cn } from "@/lib/utils";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { isCollapsed } = useSidebarStore();

  // Enable global keyboard shortcuts
  useGlobalKeyboardShortcuts();

  return (
    <div className="min-h-screen bg-background">
      <Sidebar />
      <Header />
      <CommandPalette />
      <OnboardingTour />
      <KeyboardShortcutsHelp />

      <main
        className={cn(
          "pt-11 min-h-screen transition-all duration-200",
          isCollapsed ? "pl-11" : "pl-48"
        )}
      >
        <div className="p-5">{children}</div>
      </main>
    </div>
  );
}
