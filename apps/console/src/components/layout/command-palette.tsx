"use client";

import * as React from "react";
import { useCommandPaletteStore } from "@/lib/store";
import { useRouter } from "next/navigation";
import {
  Search,
  LayoutDashboard,
  Brain,
  Network,
  Video,
  Key,
  Shield,
  BarChart3,
  Settings,
  Plus,
  FileText,
} from "lucide-react";

interface CommandItem {
  id: string;
  title: string;
  icon: React.ElementType;
  action: () => void;
  category: string;
  keywords?: string[];
}

export function CommandPalette() {
  const { isOpen, close } = useCommandPaletteStore();
  const router = useRouter();
  const [search, setSearch] = React.useState("");
  const [selectedIndex, setSelectedIndex] = React.useState(0);
  const inputRef = React.useRef<HTMLInputElement>(null);

  const commands: CommandItem[] = React.useMemo(() => [
    // Navigation
    { id: "dashboard", title: "Go to Dashboard", icon: LayoutDashboard, action: () => router.push("/dashboard"), category: "Navigation" },
    { id: "memories", title: "Browse Memories", icon: Brain, action: () => router.push("/memories"), category: "Navigation" },
    { id: "scene-graphs", title: "View Scene Graphs", icon: Network, action: () => router.push("/scene-graphs"), category: "Navigation" },
    { id: "videos", title: "Video Timeline", icon: Video, action: () => router.push("/memories?type=video" as "/memories"), category: "Navigation" },
    { id: "analytics", title: "View Analytics", icon: BarChart3, action: () => router.push("/analytics"), category: "Navigation" },
    { id: "api-keys", title: "Manage API Keys", icon: Key, action: () => router.push("/settings/api-keys"), category: "Navigation" },
    { id: "compliance", title: "Compliance Center", icon: Shield, action: () => router.push("/settings/compliance"), category: "Navigation" },
    { id: "settings", title: "Settings", icon: Settings, action: () => router.push("/settings"), category: "Navigation" },
    // Actions
    { id: "new-memory", title: "Upload New Memory", icon: Plus, action: () => router.push("/memories/upload"), category: "Actions", keywords: ["upload", "add", "import"] },
    { id: "export", title: "Export Data", icon: FileText, action: () => router.push("/settings/export"), category: "Actions", keywords: ["download", "backup"] },
  ], [router]);

  const filteredCommands = React.useMemo(() => {
    if (!search) return commands;
    
    const query = search.toLowerCase();
    return commands.filter((cmd) => {
      const titleMatch = cmd.title.toLowerCase().includes(query);
      const keywordsMatch = cmd.keywords?.some(k => k.includes(query));
      return titleMatch || keywordsMatch;
    });
  }, [commands, search]);

  const groupedCommands = React.useMemo(() => {
    const groups: Record<string, CommandItem[]> = {};
    filteredCommands.forEach((cmd) => {
      if (!groups[cmd.category]) {
        groups[cmd.category] = [];
      }
      groups[cmd.category].push(cmd);
    });
    return groups;
  }, [filteredCommands]);

  React.useEffect(() => {
    if (isOpen) {
      inputRef.current?.focus();
      setSearch("");
      setSelectedIndex(0);
    }
  }, [isOpen]);

  React.useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        useCommandPaletteStore.getState().toggle();
      }

      if (!isOpen) return;

      if (e.key === "Escape") {
        close();
      } else if (e.key === "ArrowDown") {
        e.preventDefault();
        setSelectedIndex((i) => Math.min(i + 1, filteredCommands.length - 1));
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        setSelectedIndex((i) => Math.max(i - 1, 0));
      } else if (e.key === "Enter") {
        e.preventDefault();
        const cmd = filteredCommands[selectedIndex];
        if (cmd) {
          cmd.action();
          close();
        }
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, close, filteredCommands, selectedIndex]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-[20vh]">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-background/80 backdrop-blur-sm"
        onClick={close}
      />

      {/* Command Palette */}
      <div className="relative w-full max-w-lg rounded-xl border border-border bg-popover shadow-2xl overflow-hidden animate-slide-in-from-top">
        {/* Search Input */}
        <div className="flex items-center border-b border-border px-4">
          <Search className="h-4 w-4 text-muted-foreground shrink-0" />
          <input
            ref={inputRef}
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setSelectedIndex(0);
            }}
            placeholder="Search commands..."
            className="flex-1 bg-transparent px-3 py-4 text-sm outline-none placeholder:text-muted-foreground"
          />
          <kbd className="hidden sm:inline-flex h-5 items-center gap-1 rounded border border-border bg-muted px-1.5 text-[10px] font-mono text-muted-foreground">
            ESC
          </kbd>
        </div>

        {/* Results */}
        <div className="max-h-[300px] overflow-y-auto scrollbar-subtle p-2">
          {filteredCommands.length === 0 ? (
            <div className="py-6 text-center text-sm text-muted-foreground">
              No commands found.
            </div>
          ) : (
            Object.entries(groupedCommands).map(([category, items]) => (
              <div key={category} className="mb-2">
                <div className="px-2 py-1.5 text-xs font-medium text-muted-foreground">
                  {category}
                </div>
                {items.map((cmd) => {
                  const globalIndex = filteredCommands.indexOf(cmd);
                  return (
                    <button
                      key={cmd.id}
                      onClick={() => {
                        cmd.action();
                        close();
                      }}
                      onMouseEnter={() => setSelectedIndex(globalIndex)}
                      className={`flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
                        selectedIndex === globalIndex
                          ? "bg-accent text-accent-foreground"
                          : "text-foreground hover:bg-accent/50"
                      }`}
                    >
                      <cmd.icon className="h-4 w-4 shrink-0 text-muted-foreground" />
                      <span>{cmd.title}</span>
                    </button>
                  );
                })}
              </div>
            ))
          )}
        </div>

        {/* Footer */}
        <div className="border-t border-border px-4 py-2 flex items-center justify-between text-[11px] text-muted-foreground">
          <div className="flex items-center gap-4">
            <span className="flex items-center gap-1">
              <kbd className="px-1 py-0.5 rounded bg-muted text-[10px]">↑</kbd>
              <kbd className="px-1 py-0.5 rounded bg-muted text-[10px]">↓</kbd>
              <span>to navigate</span>
            </span>
            <span className="flex items-center gap-1">
              <kbd className="px-1 py-0.5 rounded bg-muted text-[10px]">↵</kbd>
              <span>to select</span>
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
