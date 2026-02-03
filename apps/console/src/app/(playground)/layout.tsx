"use client";

/**
 * Playground Layout
 * 
 * Separate layout for the playground that hides the main dashboard sidebar
 * and provides its own navigation (chats sidebar, memories panel).
 * Inspired by Mem0's playground design patterns.
 */

import { CommandPalette } from "@/components/layout/command-palette";
import { KeyboardShortcutsHelp, useGlobalKeyboardShortcuts } from "@/components/keyboard/keyboard-shortcuts";

export default function PlaygroundLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  // Enable global keyboard shortcuts
  useGlobalKeyboardShortcuts();

  return (
    <div className="min-h-screen bg-background">
      <CommandPalette />
      <KeyboardShortcutsHelp />
      {children}
    </div>
  );
}
