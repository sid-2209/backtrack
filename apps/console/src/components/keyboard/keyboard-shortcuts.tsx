"use client";

import * as React from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useKeyboardShortcutsStore, useCommandPaletteStore } from "@/lib/store";
import { X, Command, Keyboard } from "lucide-react";
import { useRouter } from "next/navigation";

export function KeyboardShortcutsHelp() {
  const { shortcuts, isHelpOpen, closeHelp } = useKeyboardShortcutsStore();

  // Close on escape
  React.useEffect(() => {
    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape" && isHelpOpen) {
        closeHelp();
      }
    }

    document.addEventListener("keydown", handleEscape);
    return () => document.removeEventListener("keydown", handleEscape);
  }, [isHelpOpen, closeHelp]);

  const groupedShortcuts = React.useMemo(() => {
    const groups: Record<string, typeof shortcuts> = {
      Navigation: shortcuts.filter((s) =>
        ["command-palette", "focus-search", "goto-memories"].includes(s.action)
      ),
      Actions: shortcuts.filter((s) =>
        ["new-memory", "select-all", "delete-selected"].includes(s.action)
      ),
      General: shortcuts.filter((s) =>
        ["escape", "show-shortcuts"].includes(s.action)
      ),
    };
    return groups;
  }, [shortcuts]);

  return (
    <AnimatePresence>
      {isHelpOpen && (
        <>
          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 bg-background/80 backdrop-blur-sm"
            onClick={closeHelp}
          />

          {/* Dialog */}
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.95 }}
            transition={{ duration: 0.15 }}
            className="fixed left-1/2 top-1/2 z-50 w-full max-w-lg -translate-x-1/2 -translate-y-1/2"
          >
            <div className="rounded-xl border bg-card shadow-lg">
              {/* Header */}
              <div className="flex items-center justify-between border-b px-6 py-4">
                <div className="flex items-center gap-3">
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10">
                    <Keyboard className="h-5 w-5 text-primary" />
                  </div>
                  <div>
                    <h2 className="font-semibold">Keyboard Shortcuts</h2>
                    <p className="text-sm text-muted-foreground">
                      Navigate faster with keyboard
                    </p>
                  </div>
                </div>
                <button
                  onClick={closeHelp}
                  className="rounded-md p-2 hover:bg-accent transition-colors"
                  aria-label="Close"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              {/* Shortcuts List */}
              <div className="max-h-[60vh] overflow-y-auto p-6">
                <div className="space-y-6">
                  {Object.entries(groupedShortcuts).map(([group, items]) => (
                    <div key={group}>
                      <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                        {group}
                      </h3>
                      <div className="space-y-2">
                        {items.map((shortcut) => (
                          <div
                            key={shortcut.action}
                            className="flex items-center justify-between py-1.5"
                          >
                            <span className="text-sm">{shortcut.description}</span>
                            <div className="flex items-center gap-1">
                              {shortcut.meta && (
                                <kbd className="inline-flex h-6 min-w-6 items-center justify-center rounded border bg-muted px-1.5 text-xs font-mono">
                                  <Command className="h-3 w-3" />
                                </kbd>
                              )}
                              {shortcut.shift && (
                                <kbd className="inline-flex h-6 min-w-6 items-center justify-center rounded border bg-muted px-1.5 text-xs font-mono">
                                  ⇧
                                </kbd>
                              )}
                              {shortcut.ctrl && (
                                <kbd className="inline-flex h-6 min-w-6 items-center justify-center rounded border bg-muted px-1.5 text-xs font-mono">
                                  Ctrl
                                </kbd>
                              )}
                              {shortcut.alt && (
                                <kbd className="inline-flex h-6 min-w-6 items-center justify-center rounded border bg-muted px-1.5 text-xs font-mono">
                                  Alt
                                </kbd>
                              )}
                              <kbd className="inline-flex h-6 min-w-6 items-center justify-center rounded border bg-muted px-1.5 text-xs font-mono">
                                {shortcut.key === "Escape"
                                  ? "Esc"
                                  : shortcut.key.toUpperCase()}
                              </kbd>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Footer */}
              <div className="border-t px-6 py-4">
                <p className="text-xs text-muted-foreground text-center">
                  Press <kbd className="rounded border px-1 py-0.5 text-[10px] font-mono">?</kbd> anytime to show this help
                </p>
              </div>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}

// Global keyboard shortcuts handler
export function useGlobalKeyboardShortcuts() {
  const router = useRouter();
  const { open: openCommandPalette } = useCommandPaletteStore();
  const { openHelp } = useKeyboardShortcutsStore();

  React.useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      // Don't trigger shortcuts when typing in inputs
      const target = event.target as HTMLElement;
      if (
        target.tagName === "INPUT" ||
        target.tagName === "TEXTAREA" ||
        target.isContentEditable
      ) {
        return;
      }

      // Command palette: ⌘K
      if ((event.metaKey || event.ctrlKey) && event.key === "k") {
        event.preventDefault();
        openCommandPalette();
        return;
      }

      // Show shortcuts help: Shift + ?
      if (event.shiftKey && event.key === "?") {
        event.preventDefault();
        openHelp();
        return;
      }

      // Focus search: /
      if (event.key === "/" && !event.metaKey && !event.ctrlKey) {
        event.preventDefault();
        const searchInput = document.querySelector<HTMLInputElement>(
          '[data-onboarding="search"] input, input[aria-label="Search memories"]'
        );
        if (searchInput) {
          searchInput.focus();
        }
        return;
      }

      // Go to memories: g then m
      if (event.key === "g") {
        // Set up listener for next key
        const handleNextKey = (e: KeyboardEvent) => {
          if (e.key === "m") {
            e.preventDefault();
            router.push("/memories");
          }
          document.removeEventListener("keydown", handleNextKey);
        };
        document.addEventListener("keydown", handleNextKey, { once: true });
        setTimeout(() => {
          document.removeEventListener("keydown", handleNextKey);
        }, 1000);
        return;
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [openCommandPalette, openHelp, router]);
}
