"use client";

import * as React from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useSearchHistoryStore } from "@/lib/store";
import { formatRelativeTime } from "@/lib/utils";
import { History, X, Search } from "lucide-react";

interface SearchHistoryDropdownProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectSearch: (query: string) => void;
  anchorRef: React.RefObject<HTMLElement>;
}

export function SearchHistoryDropdown({
  isOpen,
  onClose,
  onSelectSearch,
  anchorRef,
}: SearchHistoryDropdownProps) {
  const { history, removeSearch, clearHistory } = useSearchHistoryStore();
  const dropdownRef = React.useRef<HTMLDivElement>(null);

  // Close on click outside
  React.useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(event.target as Node) &&
        anchorRef.current &&
        !anchorRef.current.contains(event.target as Node)
      ) {
        onClose();
      }
    }

    if (isOpen) {
      document.addEventListener("mousedown", handleClickOutside);
      return () => document.removeEventListener("mousedown", handleClickOutside);
    }
  }, [isOpen, onClose, anchorRef]);

  // Close on escape
  React.useEffect(() => {
    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onClose();
      }
    }

    if (isOpen) {
      document.addEventListener("keydown", handleEscape);
      return () => document.removeEventListener("keydown", handleEscape);
    }
  }, [isOpen, onClose]);

  if (history.length === 0) {
    return null;
  }

  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          ref={dropdownRef}
          initial={{ opacity: 0, y: -8, scale: 0.96 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: -8, scale: 0.96 }}
          transition={{ duration: 0.15 }}
          className="absolute left-0 right-0 top-full z-50 mt-1 overflow-hidden rounded-lg border bg-popover shadow-lg"
        >
          {/* Header */}
          <div className="flex items-center justify-between border-b px-3 py-2">
            <div className="flex items-center gap-2 text-sm font-medium text-muted-foreground">
              <History className="h-4 w-4" />
              Recent Searches
            </div>
            <button
              onClick={(e) => {
                e.stopPropagation();
                clearHistory();
                onClose();
              }}
              className="text-xs text-muted-foreground hover:text-foreground transition-colors"
            >
              Clear all
            </button>
          </div>

          {/* Search Items */}
          <div className="max-h-64 overflow-y-auto py-1">
            {history.map((item) => (
              <div
                key={item.id}
                className="group flex items-center gap-2 px-3 py-2 hover:bg-accent cursor-pointer transition-colors"
                onClick={() => {
                  onSelectSearch(item.query);
                  onClose();
                }}
              >
                <Search className="h-4 w-4 shrink-0 text-muted-foreground" />
                <div className="flex-1 min-w-0">
                  <p className="truncate text-sm">{item.query}</p>
                  <p className="text-xs text-muted-foreground">
                    {formatRelativeTime(new Date(item.timestamp))}
                    {item.resultCount !== undefined && (
                      <span> · {item.resultCount} results</span>
                    )}
                  </p>
                </div>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    removeSearch(item.id);
                  }}
                  className="opacity-0 group-hover:opacity-100 p-1 rounded hover:bg-destructive/10 hover:text-destructive transition-all"
                  aria-label="Remove search"
                >
                  <X className="h-3 w-3" />
                </button>
              </div>
            ))}
          </div>

          {/* Keyboard Hint */}
          <div className="border-t px-3 py-2 text-xs text-muted-foreground">
            Press <kbd className="rounded border px-1 py-0.5 text-[10px] font-mono">↑</kbd>{" "}
            <kbd className="rounded border px-1 py-0.5 text-[10px] font-mono">↓</kbd> to navigate,{" "}
            <kbd className="rounded border px-1 py-0.5 text-[10px] font-mono">Enter</kbd> to select
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

// Hook for search history integration
export function useSearchWithHistory() {
  const { history, addSearch } = useSearchHistoryStore();
  const [showHistory, setShowHistory] = React.useState(false);

  const recordSearch = React.useCallback(
    (query: string, resultCount?: number) => {
      if (query.trim()) {
        addSearch(query.trim(), resultCount);
      }
    },
    [addSearch]
  );

  return {
    history,
    showHistory,
    setShowHistory,
    recordSearch,
  };
}
