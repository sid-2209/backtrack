"use client";

import { useState, useEffect, useRef, useMemo } from "react";
import { cn } from "@/lib/utils";
import {
  Upload,
  Search,
  Sparkles,
  Network,
  Eye,
  Clock,
  HelpCircle,
  MessageSquare,
  GitCompare,
  FileText,
  Image as ImageIcon,
  Highlighter,
  Download,
  ScanText,
  type LucideIcon,
} from "lucide-react";

// ============================================================================
// Types
// ============================================================================

export interface SlashCommand {
  id: string;
  name: string;
  description: string;
  icon: LucideIcon;
  category: "memory" | "query" | "analysis" | "utility";
  requiresMemory: boolean;
  aliases?: string[];
  example?: string;
}

export interface SelectedMemory {
  id: string;
  content: string;
  source?: string;
  thumbnailUrl?: string;
}

interface SlashCommandMenuProps {
  isOpen: boolean;
  onClose: () => void;
  onSelect: (command: SlashCommand) => void;
  filterText: string;
  position?: { top: number; left: number };
  selectedMemory?: SelectedMemory | null;
  className?: string;
}

// ============================================================================
// Command Definitions
// ============================================================================

export const SLASH_COMMANDS: SlashCommand[] = [
  // Memory Operations
  {
    id: "store",
    name: "store",
    description: "Upload and store a new visual memory",
    icon: Upload,
    category: "memory",
    requiresMemory: false,
    aliases: ["upload", "save"],
    example: "/store",
  },
  {
    id: "describe",
    name: "describe",
    description: "Get detailed VLM description of a memory",
    icon: FileText,
    category: "memory",
    requiresMemory: true,
    aliases: ["desc", "explain"],
    example: "/describe @latest",
  },
  
  // Query Operations
  {
    id: "query",
    name: "query",
    description: "Search memories with natural language",
    icon: Search,
    category: "query",
    requiresMemory: false,
    aliases: ["search", "find"],
    example: "/query people standing near a car",
  },
  {
    id: "spatial",
    name: "spatial",
    description: "Query spatial relationships between objects",
    icon: Sparkles,
    category: "query",
    requiresMemory: false,
    aliases: ["position", "location"],
    example: "/spatial left of desk",
  },
  
  // Analysis Operations
  {
    id: "graph",
    name: "graph",
    description: "Generate and display scene graph relationships",
    icon: Network,
    category: "analysis",
    requiresMemory: true,
    aliases: ["scene", "relationships"],
    example: "/graph @latest",
  },
  {
    id: "attention",
    name: "attention",
    description: "Show VLM attention heatmap and focus regions",
    icon: Eye,
    category: "analysis",
    requiresMemory: true,
    aliases: ["focus", "saliency"],
    example: "/attention @mem:abc123",
  },
  {
    id: "video",
    name: "video",
    description: "Extract and query key moments from videos",
    icon: Clock,
    category: "analysis",
    requiresMemory: false,
    aliases: ["moments", "keyframes"],
    example: "/video find the scene where...",
  },
  {
    id: "compare",
    name: "compare",
    description: "Compare two memories side by side",
    icon: GitCompare,
    category: "analysis",
    requiresMemory: true,
    aliases: ["diff", "vs"],
    example: "/compare @mem:id1 @mem:id2",
  },
  {
    id: "annotate",
    name: "annotate",
    description: "Extract and overlay coordinates for text/objects",
    icon: Highlighter,
    category: "analysis",
    requiresMemory: true,
    aliases: ["overlay", "highlight", "mark"],
    example: "/annotate @latest --find \"diabetes, health\"",
  },
  {
    id: "extract",
    name: "extract",
    description: "Extract text, objects, or coordinates from image",
    icon: ScanText,
    category: "analysis",
    requiresMemory: true,
    aliases: ["ocr", "detect", "locate"],
    example: "/extract @latest --text",
  },
  {
    id: "export",
    name: "export",
    description: "Export memory with annotations as image/JSON",
    icon: Download,
    category: "analysis",
    requiresMemory: true,
    aliases: ["download", "save-as"],
    example: "/export @latest --format png",
  },
  
  // Utility
  {
    id: "help",
    name: "help",
    description: "Show all available commands and usage",
    icon: HelpCircle,
    category: "utility",
    requiresMemory: false,
    aliases: ["commands", "?"],
    example: "/help",
  },
  {
    id: "chat",
    name: "chat",
    description: "Regular chat mode (default, no command needed)",
    icon: MessageSquare,
    category: "utility",
    requiresMemory: false,
    aliases: ["ask", "talk"],
    example: "/chat What objects are in this image?",
  },
];

// Category labels
const CATEGORY_LABELS: Record<string, string> = {
  memory: "Memory Operations",
  query: "Search & Query",
  analysis: "Analysis Tools",
  utility: "Utilities",
};

const CATEGORY_ORDER = ["memory", "query", "analysis", "utility"];

// ============================================================================
// Slash Command Menu Component - Minimalist Design
// ============================================================================

export function SlashCommandMenu({
  isOpen,
  onClose,
  onSelect,
  filterText,
  position,
  className,
}: SlashCommandMenuProps) {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const menuRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const itemRefs = useRef<Map<number, HTMLButtonElement>>(new Map());

  // Filter commands based on input
  const filteredCommands = useMemo(() => {
    const search = filterText.toLowerCase().replace("/", "");
    if (!search) return SLASH_COMMANDS;
    
    return SLASH_COMMANDS.filter((cmd) => {
      const matchesName = cmd.name.toLowerCase().includes(search);
      const matchesAliases = cmd.aliases?.some((a) => a.toLowerCase().includes(search));
      const matchesDescription = cmd.description.toLowerCase().includes(search);
      return matchesName || matchesAliases || matchesDescription;
    });
  }, [filterText]);

  // Group commands by category
  const groupedCommands = useMemo(() => {
    const groups: Record<string, SlashCommand[]> = {};
    
    for (const cmd of filteredCommands) {
      if (!groups[cmd.category]) {
        groups[cmd.category] = [];
      }
      groups[cmd.category].push(cmd);
    }
    
    return groups;
  }, [filteredCommands]);

  // Flat list for keyboard navigation
  const flatCommands = useMemo(() => {
    const result: SlashCommand[] = [];
    for (const cat of CATEGORY_ORDER) {
      if (groupedCommands[cat]) {
        result.push(...groupedCommands[cat]);
      }
    }
    return result;
  }, [groupedCommands]);

  // Reset selection when filter changes
  useEffect(() => {
    setSelectedIndex(0);
  }, [filterText]);

  // Scroll selected item into view
  useEffect(() => {
    const item = itemRefs.current.get(selectedIndex);
    if (item && listRef.current) {
      const container = listRef.current;
      const itemTop = item.offsetTop;
      const itemBottom = itemTop + item.offsetHeight;
      const containerTop = container.scrollTop;
      const containerBottom = containerTop + container.clientHeight;

      if (itemTop < containerTop) {
        container.scrollTop = itemTop - 8;
      } else if (itemBottom > containerBottom) {
        container.scrollTop = itemBottom - container.clientHeight + 8;
      }
    }
  }, [selectedIndex]);

  // Handle keyboard navigation
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      switch (e.key) {
        case "ArrowDown":
          e.preventDefault();
          setSelectedIndex((prev) => Math.min(prev + 1, flatCommands.length - 1));
          break;
        case "ArrowUp":
          e.preventDefault();
          setSelectedIndex((prev) => Math.max(prev - 1, 0));
          break;
        case "Enter":
          e.preventDefault();
          if (flatCommands[selectedIndex]) {
            onSelect(flatCommands[selectedIndex]);
          }
          break;
        case "Escape":
          e.preventDefault();
          onClose();
          break;
        case "Tab":
          e.preventDefault();
          if (flatCommands[selectedIndex]) {
            onSelect(flatCommands[selectedIndex]);
          }
          break;
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, selectedIndex, flatCommands, onSelect, onClose]);

  // Handle click outside
  useEffect(() => {
    if (!isOpen) return;

    const handleClickOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        onClose();
      }
    };

    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [isOpen, onClose]);

  if (!isOpen || flatCommands.length === 0) return null;

  let itemIndex = 0;

  return (
    <div
      ref={menuRef}
      className={cn(
        "absolute z-50 w-[280px] rounded-lg border border-border/50 bg-popover/95 backdrop-blur-xl shadow-2xl overflow-hidden",
        className
      )}
      style={position ? { bottom: position.top, left: position.left } : { bottom: "100%", left: 0, marginBottom: 8 }}
    >
      {/* Scrollable Commands List */}
      <div 
        ref={listRef}
        className="max-h-[240px] overflow-y-auto overscroll-contain py-1"
        style={{ scrollbarWidth: "thin", scrollbarColor: "rgba(255,255,255,0.1) transparent" }}
      >
        {CATEGORY_ORDER.map((category) => {
          const commands = groupedCommands[category];
          if (!commands || commands.length === 0) return null;

          return (
            <div key={category}>
              <div className="px-3 py-1.5 text-[10px] font-medium text-muted-foreground/60 uppercase tracking-widest">
                {CATEGORY_LABELS[category]}
              </div>
              {commands.map((cmd) => {
                const currentIndex = itemIndex++;
                const isSelected = currentIndex === selectedIndex;

                return (
                  <button
                    key={cmd.id}
                    ref={(el) => {
                      if (el) itemRefs.current.set(currentIndex, el);
                    }}
                    onClick={() => onSelect(cmd)}
                    onMouseEnter={() => setSelectedIndex(currentIndex)}
                    className={cn(
                      "w-full flex items-center justify-between px-3 py-2 text-left transition-colors",
                      isSelected 
                        ? "bg-accent/80" 
                        : "hover:bg-accent/40"
                    )}
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <span className={cn(
                        "text-[13px] font-medium",
                        isSelected ? "text-foreground" : "text-foreground/70"
                      )}>
                        /{cmd.name}
                      </span>
                      {cmd.requiresMemory && (
                        <span className="text-[9px] px-1 py-0.5 rounded bg-muted text-muted-foreground">
                          memory
                        </span>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
          );
        })}
      </div>

      {/* Minimal Footer */}
      <div className="px-3 py-1.5 border-t border-border/30 flex items-center justify-between text-[10px] text-muted-foreground/50">
        <span>↑↓ navigate</span>
        <span>↵ select</span>
      </div>
    </div>
  );
}

// ============================================================================
// Memory Picker Component - Minimalist Design
// ============================================================================

interface MemoryPickerProps {
  isOpen: boolean;
  onClose: () => void;
  onSelect: (memory: SelectedMemory) => void;
  memories: SelectedMemory[];
  command: SlashCommand | null;
  className?: string;
}

export function MemoryPicker({
  isOpen,
  onClose,
  onSelect,
  memories,
  command,
  className,
}: MemoryPickerProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedIndex, setSelectedIndex] = useState(0);
  const menuRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  // Filter memories
  const filteredMemories = useMemo(() => {
    if (!searchQuery) return memories;
    const search = searchQuery.toLowerCase();
    return memories.filter((m) =>
      m.content.toLowerCase().includes(search) ||
      m.source?.toLowerCase().includes(search)
    );
  }, [memories, searchQuery]);

  // Reset on open
  useEffect(() => {
    if (isOpen) {
      setSearchQuery("");
      setSelectedIndex(0);
    }
  }, [isOpen]);

  // Scroll selected item into view
  useEffect(() => {
    if (listRef.current && filteredMemories.length > 0) {
      const items = listRef.current.querySelectorAll("[data-memory-item]");
      const item = items[selectedIndex] as HTMLElement;
      if (item) {
        const container = listRef.current;
        const itemTop = item.offsetTop;
        const itemBottom = itemTop + item.offsetHeight;
        const containerTop = container.scrollTop;
        const containerBottom = containerTop + container.clientHeight;

        if (itemTop < containerTop) {
          container.scrollTop = itemTop - 8;
        } else if (itemBottom > containerBottom) {
          container.scrollTop = itemBottom - container.clientHeight + 8;
        }
      }
    }
  }, [selectedIndex, filteredMemories.length]);

  // Keyboard navigation
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      switch (e.key) {
        case "ArrowDown":
          e.preventDefault();
          setSelectedIndex((prev) => Math.min(prev + 1, filteredMemories.length - 1));
          break;
        case "ArrowUp":
          e.preventDefault();
          setSelectedIndex((prev) => Math.max(prev - 1, 0));
          break;
        case "Enter":
          e.preventDefault();
          if (filteredMemories[selectedIndex]) {
            onSelect(filteredMemories[selectedIndex]);
          }
          break;
        case "Escape":
          e.preventDefault();
          onClose();
          break;
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, selectedIndex, filteredMemories, onSelect, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        ref={menuRef}
        className={cn(
          "w-[360px] rounded-xl border border-border/50 bg-popover/95 backdrop-blur-xl shadow-2xl overflow-hidden",
          "animate-in fade-in-0 zoom-in-95 duration-150",
          className
        )}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Minimal Header */}
        <div className="px-4 py-3 border-b border-border/30">
          <h3 className="text-sm font-medium text-foreground">
            Select memory for <span className="text-primary font-mono">/{command?.name}</span>
          </h3>
        </div>

        {/* Search */}
        <div className="px-3 py-2 border-b border-border/30">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search..."
            className="w-full px-3 py-1.5 text-sm rounded-md bg-muted/50 border-0 focus:outline-none focus:ring-1 focus:ring-primary/50 placeholder:text-muted-foreground/50"
            autoFocus
          />
        </div>

        {/* Memory List */}
        <div 
          ref={listRef}
          className="max-h-[220px] overflow-y-auto overscroll-contain"
          style={{ scrollbarWidth: "thin", scrollbarColor: "rgba(255,255,255,0.1) transparent" }}
        >
          <div className="py-1">
            {filteredMemories.length === 0 ? (
              <div className="py-6 text-center text-xs text-muted-foreground/60">
                No memories found
              </div>
            ) : (
              filteredMemories.map((memory, index) => (
                <button
                  key={memory.id}
                  data-memory-item
                  onClick={() => onSelect(memory)}
                  onMouseEnter={() => setSelectedIndex(index)}
                  className={cn(
                    "w-full flex items-center gap-3 px-3 py-2 text-left transition-colors",
                    index === selectedIndex 
                      ? "bg-accent/80" 
                      : "hover:bg-accent/40"
                  )}
                >
                  {/* Thumbnail */}
                  <div className="w-8 h-8 rounded bg-muted flex-shrink-0 overflow-hidden">
                    {memory.thumbnailUrl ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={memory.thumbnailUrl}
                        alt=""
                        className="w-full h-full object-cover"
                      />
                    ) : (
                      <div className="w-full h-full flex items-center justify-center">
                        <ImageIcon className="h-3.5 w-3.5 text-muted-foreground/40" />
                      </div>
                    )}
                  </div>
                  
                  {/* Content */}
                  <div className="flex-1 min-w-0">
                    <p className={cn(
                      "text-[13px] truncate",
                      index === selectedIndex ? "text-foreground" : "text-foreground/70"
                    )}>
                      {memory.content}
                    </p>
                    <p className="text-[10px] text-muted-foreground/50 font-mono mt-0.5">
                      {memory.id.slice(0, 8)}...
                    </p>
                  </div>
                </button>
              ))
            )}
          </div>
        </div>

        {/* Minimal Footer */}
        <div className="px-4 py-2 border-t border-border/30 flex items-center justify-between">
          <span className="text-[10px] text-muted-foreground/50">
            {filteredMemories.length} {filteredMemories.length === 1 ? "memory" : "memories"}
          </span>
          <span className="text-[10px] text-muted-foreground/50">
            esc to cancel
          </span>
        </div>
      </div>
    </div>
  );
}

// ============================================================================
// Hook for Slash Command Detection
// ============================================================================

export function useSlashCommandDetection(inputValue: string) {
  const isSlashCommand = inputValue.startsWith("/");
  const commandText = isSlashCommand ? inputValue.slice(1).split(" ")[0] : "";
  const commandArgs = isSlashCommand ? inputValue.slice(1 + commandText.length).trim() : "";
  
  const matchedCommand = useMemo(() => {
    if (!commandText) return null;
    return SLASH_COMMANDS.find(
      (cmd) => cmd.name === commandText || cmd.aliases?.includes(commandText)
    );
  }, [commandText]);

  const showMenu = isSlashCommand && !matchedCommand;

  return {
    isSlashCommand,
    commandText,
    commandArgs,
    matchedCommand,
    showMenu,
  };
}

// ============================================================================
// Parse Memory References
// ============================================================================

export function parseMemoryReferences(text: string): {
  type: "id" | "latest" | "all" | null;
  id?: string;
} {
  // @mem:uuid pattern
  const memMatch = text.match(/@mem:([a-f0-9-]+)/i);
  if (memMatch) {
    return { type: "id", id: memMatch[1] };
  }
  
  // @latest pattern
  if (text.includes("@latest")) {
    return { type: "latest" };
  }
  
  // @all pattern
  if (text.includes("@all")) {
    return { type: "all" };
  }
  
  return { type: null };
}
