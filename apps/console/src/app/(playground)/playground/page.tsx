"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Slider } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  Send,
  Image as ImageIcon,
  Plus,
  ChevronLeft,
  MoreHorizontal,
  Pencil,
  Trash2,
  MessageSquare,
  Settings,
  Upload,
  Search,
  Sparkles,
  Clock,
  Network,
  Eye,
  Sun,
  Moon,
  Bell,
  User,
  LogOut,
  ChevronDown,
  RotateCcw,
  HelpCircle,
  RefreshCw,
  GripVertical,
} from "lucide-react";
import { cn } from "@/lib/utils";
import Link from "next/link";
import { useUserStore, useThemeStore, useCommandPaletteStore } from "@/lib/store";

// Types
interface Attachment {
  type: "image" | "video";
  url: string;
  name: string;
}

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  attachments?: Attachment[];
  timestamp: Date;
}

interface Chat {
  id: string;
  name: string;
  messages: Message[];
  createdAt: Date;
}

interface Memory {
  id: string;
  content: string;
  source: string;
  timestamp: Date;
  type: "visual" | "semantic" | "spatial" | "temporal";
}

// Feature actions with inline examples (per research doc Section 6.3)
const featureActions = [
  { id: "upload", icon: Upload, label: "Store", example: "Save this image as visual memory" },
  { id: "search", icon: Search, label: "Query", example: "Find memories with people" },
  { id: "spatial", icon: Sparkles, label: "Spatial", example: "What's to the left of the desk?" },
  { id: "graph", icon: Network, label: "Graph", example: "Show scene relationships" },
  { id: "attention", icon: Eye, label: "Attention", example: "What is the VLM focusing on?" },
  { id: "video", icon: Clock, label: "Video", example: "Extract key moments" },
];

// Default settings
const defaultSettings = {
  embedding: { objectConfidence: 0.3, maxObjects: 50, useFp16: true },
  sceneGraph: { minConfidence: 0.3, extractText: true },
  query: { defaultLimit: 20, scoreThreshold: 0.3, vectorWeight: 0.6, graphWeight: 0.4 },
  attention: { saliencyTopK: 5, heatmapResolution: 384 },
  video: { keyframeInterval: 2.0, maxKeyframes: 500, sceneThreshold: 30.0 },
  display: { showTimestamps: true, showConfidenceScores: true },
};

// Settings tooltips for developer clarity (per research doc Section 5)
const settingsTooltips = {
  query: {
    defaultLimit: "Maximum number of results returned per query. Higher values provide more comprehensive results but may impact performance. Maps to query-service default_limit parameter.",
    scoreThreshold: "Minimum similarity score (0-1) for results to be included. Lower values return more results with potentially less relevance. Maps to score_threshold in query-service.",
    vectorWeight: "Weight given to vector similarity search (0-1). Higher values prioritize semantic similarity over graph relationships. Combined with graphWeight should equal 1.0.",
    graphWeight: "Weight given to scene graph traversal (0-1). Higher values prioritize structural relationships between objects. Combined with vectorWeight should equal 1.0.",
  },
  embedding: {
    objectConfidence: "YOLO detection confidence threshold (0-1). Objects below this confidence are filtered out. Lower values detect more objects but may include false positives. Maps to object_confidence in embedding-service.",
    maxObjects: "Maximum objects to detect per image. Limits computational overhead for complex scenes. Maps to max_objects in embedding-service (default: 50).",
  },
  sceneGraph: {
    minConfidence: "Minimum confidence for scene graph relationships. Lower values create more connections but may include spurious relationships. Maps to min_confidence in scene-graph-service.",
    extractText: "Enable OCR text extraction from images. When enabled, detected text becomes searchable and is added to the scene graph. Maps to extract_text in scene-graph-service.",
  },
  attention: {
    saliencyTopK: "Number of top salient regions to track (1-20). Higher values capture more areas of interest but increase processing time. Maps to saliency_top_k in attention-service.",
    heatmapResolution: "Resolution of attention heatmap visualization in pixels. Higher values provide finer detail. Options: 256, 384, 512. Maps to heatmap_resolution in attention-service.",
  },
  video: {
    keyframeInterval: "Minimum time (seconds) between extracted keyframes. Lower values capture more detail but increase storage. Maps to min_keyframe_interval_sec in video-service.",
    maxKeyframes: "Maximum keyframes to extract per video. Limits storage and processing for long videos. Maps to max_keyframes_per_video in video-service.",
    sceneThreshold: "Scene change detection sensitivity (0-100). Lower values detect more scene changes. Maps to scene_threshold in video-service.",
  },
  display: {
    showTimestamps: "Display timestamps on messages and memories for temporal context.",
    showConfidenceScores: "Show confidence scores on query results to help evaluate result quality.",
  },
};

// Reusable Setting Item Component with Tooltip - Compact Design
interface SettingItemProps {
  label: string;
  tooltip: string;
  value: React.ReactNode;
  children: React.ReactNode;
}

function SettingItem({ label, tooltip, value, children }: SettingItemProps) {
  return (
    <div>
      <div className="flex justify-between items-center text-xs mb-1.5">
        <div className="flex items-center gap-1">
          <span className="text-muted-foreground">{label}</span>
          <Tooltip>
            <TooltipTrigger asChild>
              <button className="text-muted-foreground/50 hover:text-muted-foreground transition-colors">
                <HelpCircle className="h-3 w-3" />
              </button>
            </TooltipTrigger>
            <TooltipContent side="right" className="max-w-[240px] text-[10px] leading-relaxed">
              {tooltip}
            </TooltipContent>
          </Tooltip>
        </div>
        <span className="font-mono text-[10px] text-muted-foreground">{value}</span>
      </div>
      {children}
    </div>
  );
}

// Reusable Setting Toggle Component with Tooltip - Compact Design
interface SettingToggleProps {
  label: string;
  tooltip: string;
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
}

function SettingToggle({ label, tooltip, checked, onCheckedChange }: SettingToggleProps) {
  return (
    <div className="flex items-center justify-between">
      <div className="flex items-center gap-1">
        <span className="text-xs text-muted-foreground">{label}</span>
        <Tooltip>
          <TooltipTrigger asChild>
            <button className="text-muted-foreground/50 hover:text-muted-foreground transition-colors">
              <HelpCircle className="h-3 w-3" />
            </button>
          </TooltipTrigger>
          <TooltipContent side="right" className="max-w-[240px] text-[10px] leading-relaxed">
            {tooltip}
          </TooltipContent>
        </Tooltip>
      </div>
      <Switch checked={checked} onCheckedChange={onCheckedChange} className="scale-90" />
    </div>
  );
}

export default function PlaygroundPage() {
  // State
  const [chats, setChats] = useState<Chat[]>([
    {
      id: "1",
      name: "New conversation",
      messages: [],
      createdAt: new Date(),
    },
  ]);
  const [activeChatId, setActiveChatId] = useState("1");
  const [inputValue, setInputValue] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [sidebarTab, setSidebarTab] = useState<"chats" | "settings">("chats");
  const [memories] = useState<Memory[]>([
    {
      id: "1",
      content: "Person detected near front door",
      source: "security_cam_01",
      timestamp: new Date(Date.now() - 3600000),
      type: "visual",
    },
    {
      id: "2",
      content: "Car parked in driveway",
      source: "security_cam_02",
      timestamp: new Date(Date.now() - 7200000),
      type: "spatial",
    },
  ]);

  // Settings state (per research doc Section 5)
  const [settings, setSettings] = useState(defaultSettings);

  // Store hooks
  const { user, logout } = useUserStore();
  const { theme, setTheme } = useThemeStore();
  const { open: openCommandPalette } = useCommandPaletteStore();
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  
  // Resizable right sidebar state
  const [rightSidebarWidth, setRightSidebarWidth] = useState(256);
  const [isResizing, setIsResizing] = useState(false);
  const resizeRef = useRef<HTMLDivElement>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const activeChat = chats.find((c) => c.id === activeChatId);

  // Handle resize of right sidebar
  useEffect(() => {
    const handleMouseMove = (e: MouseEvent) => {
      if (!isResizing) return;
      const newWidth = window.innerWidth - e.clientX;
      // Clamp between 200px and 400px
      setRightSidebarWidth(Math.max(200, Math.min(400, newWidth)));
    };

    const handleMouseUp = () => {
      setIsResizing(false);
      document.body.style.cursor = "";
      document.body.style.userSelect = "";
    };

    if (isResizing) {
      document.body.style.cursor = "col-resize";
      document.body.style.userSelect = "none";
      window.addEventListener("mousemove", handleMouseMove);
      window.addEventListener("mouseup", handleMouseUp);
    }

    return () => {
      window.removeEventListener("mousemove", handleMouseMove);
      window.removeEventListener("mouseup", handleMouseUp);
    };
  }, [isResizing]);

  // Load settings from localStorage on mount
  useEffect(() => {
    const savedSettings = localStorage.getItem("backtrack_playground_settings");
    if (savedSettings) {
      try {
        const parsed = JSON.parse(savedSettings);
        setSettings((prev) => ({ ...prev, ...parsed }));
      } catch (e) {
        console.error("Failed to parse saved settings:", e);
      }
    }
  }, []);

  // Persist settings to localStorage when they change
  useEffect(() => {
    localStorage.setItem("backtrack_playground_settings", JSON.stringify(settings));
  }, [settings]);

  // Scroll to bottom when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [activeChat?.messages]);

  // Keyboard shortcuts (per research doc Section 8.2)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Cmd/Ctrl + N: New chat
      if ((e.metaKey || e.ctrlKey) && e.key === "n") {
        e.preventDefault();
        createNewChat();
      }
      // Cmd/Ctrl + ,: Toggle settings
      if ((e.metaKey || e.ctrlKey) && e.key === ",") {
        e.preventDefault();
        setSidebarTab((prev) => (prev === "settings" ? "chats" : "settings"));
      }
      // /: Focus input (when not already focused on input)
      if (e.key === "/" && document.activeElement?.tagName !== "INPUT") {
        e.preventDefault();
        const input = document.querySelector('input[placeholder*="visual memories"]') as HTMLInputElement;
        input?.focus();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  // Create new chat
  const createNewChat = useCallback(() => {
    const newChat: Chat = {
      id: Date.now().toString(),
      name: "New conversation",
      messages: [],
      createdAt: new Date(),
    };
    setChats((prev) => [newChat, ...prev]);
    setActiveChatId(newChat.id);
  }, []);

  // Delete chat
  const deleteChat = (chatId: string) => {
    setChats((prev) => prev.filter((c) => c.id !== chatId));
    if (activeChatId === chatId && chats.length > 1) {
      const remaining = chats.filter((c) => c.id !== chatId);
      setActiveChatId(remaining[0]?.id || "");
    }
  };

  // Rename chat
  const renameChat = (chatId: string, newName: string) => {
    setChats((prev) =>
      prev.map((c) => (c.id === chatId ? { ...c, name: newName } : c))
    );
  };

  // Send message
  const sendMessage = useCallback(async () => {
    if (!inputValue.trim() || isLoading || !activeChat) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      role: "user",
      content: inputValue,
      timestamp: new Date(),
    };

    setChats((prev) =>
      prev.map((c) =>
        c.id === activeChatId
          ? {
              ...c,
              messages: [...c.messages, userMessage],
              name:
                c.messages.length === 0
                  ? inputValue.slice(0, 30) + (inputValue.length > 30 ? "..." : "")
                  : c.name,
            }
          : c
      )
    );

    setInputValue("");
    setIsLoading(true);

    setTimeout(() => {
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content:
          "I've analyzed your request. Based on the visual memories I have access to, I can help you explore the scene graph, find specific objects, or understand spatial relationships between elements in your video data.",
        timestamp: new Date(),
      };

      setChats((prev) =>
        prev.map((c) =>
          c.id === activeChatId
            ? { ...c, messages: [...c.messages, assistantMessage] }
            : c
        )
      );
      setIsLoading(false);
    }, 1500);
  }, [inputValue, isLoading, activeChat, activeChatId]);

  // Handle feature action
  const handleFeatureAction = (actionId: string, example: string) => {
    if (actionId === "upload") {
      fileInputRef.current?.click();
    } else {
      setInputValue(example);
    }
  };

  // Format relative time
  const formatRelativeTime = (date: Date) => {
    const now = new Date();
    const diff = now.getTime() - date.getTime();
    const minutes = Math.floor(diff / 60000);
    const hours = Math.floor(diff / 3600000);
    const days = Math.floor(diff / 86400000);
    if (minutes < 1) return "Just now";
    if (minutes < 60) return `${minutes}m ago`;
    if (hours < 24) return `${hours}h ago`;
    return `${days}d ago`;
  };

  // Toggle theme (simple light/dark toggle)
  const toggleTheme = () => {
    const effectiveTheme = getEffectiveTheme();
    setTheme(effectiveTheme === "dark" ? "light" : "dark");
  };

  // Get the effective theme for display
  const getEffectiveTheme = useCallback(() => {
    if (theme === "system") {
      if (typeof window !== "undefined") {
        return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
      }
      return "dark";
    }
    return theme;
  }, [theme]);

  // Handle sign out
  const handleSignOut = () => {
    logout();
    setShowUserMenu(false);
    // In a real app, redirect to login page
    // router.push('/login');
  };

  // Reset settings
  const resetSettings = () => {
    setSettings(defaultSettings);
  };

  return (
    <div className="flex flex-col h-screen bg-background">
      {/* Main Header */}
      <header className="h-11 border-b border-border/40 bg-background/95 backdrop-blur-sm flex items-center justify-between px-4 flex-shrink-0">
        <div />
        <div className="flex items-center gap-2">
          <button
            onClick={openCommandPalette}
            className="flex h-8 w-8 items-center justify-center rounded-md hover:bg-accent transition-colors"
            title="Search (⌘K)"
          >
            <Search className="h-4 w-4 text-muted-foreground" />
          </button>
          <div className="relative">
            <button
              onClick={() => setShowNotifications(!showNotifications)}
              className="relative flex h-8 w-8 items-center justify-center rounded-md hover:bg-accent transition-colors"
              title="Notifications"
            >
              <Bell className="h-4 w-4 text-muted-foreground" />
              <span className="absolute right-1 top-1 h-2 w-2 rounded-full bg-destructive" />
            </button>
            {showNotifications && (
              <>
                <div className="fixed inset-0 z-40" onClick={() => setShowNotifications(false)} />
                <div className="absolute right-0 top-full z-50 mt-1 w-72 rounded-lg border border-border bg-popover py-1 shadow-lg">
                  <div className="px-3 py-2 border-b border-border flex items-center justify-between">
                    <p className="text-sm font-medium">Notifications</p>
                    <button className="text-xs text-muted-foreground hover:text-foreground">Mark all read</button>
                  </div>
                  <div className="max-h-64 overflow-y-auto">
                    <div className="px-3 py-2 hover:bg-accent transition-colors cursor-pointer">
                      <p className="text-sm">New memory stored from security_cam_01</p>
                      <p className="text-xs text-muted-foreground">2 minutes ago</p>
                    </div>
                    <div className="px-3 py-2 hover:bg-accent transition-colors cursor-pointer">
                      <p className="text-sm">Video processing complete</p>
                      <p className="text-xs text-muted-foreground">1 hour ago</p>
                    </div>
                    <div className="px-3 py-2 hover:bg-accent transition-colors cursor-pointer">
                      <p className="text-sm">Scene graph updated with 15 new relationships</p>
                      <p className="text-xs text-muted-foreground">3 hours ago</p>
                    </div>
                  </div>
                  <div className="px-3 py-2 border-t border-border">
                    <Link href="/notifications" className="text-xs text-primary hover:underline">View all notifications</Link>
                  </div>
                </div>
              </>
            )}
          </div>
          <button
            onClick={toggleTheme}
            className="flex h-8 w-8 items-center justify-center rounded-md hover:bg-accent transition-colors"
            title={`Switch to ${getEffectiveTheme() === "dark" ? "light" : "dark"} mode`}
          >
            {getEffectiveTheme() === "dark" ? (
              <Sun className="h-4 w-4 text-muted-foreground" />
            ) : (
              <Moon className="h-4 w-4 text-muted-foreground" />
            )}
          </button>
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
                <div className="fixed inset-0 z-40" onClick={() => setShowUserMenu(false)} />
                <div className="absolute right-0 top-full z-50 mt-1 w-48 rounded-lg border border-border bg-popover py-1 shadow-lg">
                  <div className="px-3 py-2 border-b border-border">
                    <p className="text-sm font-medium">{user?.name || "User"}</p>
                    <p className="text-xs text-muted-foreground">{user?.email || "user@example.com"}</p>
                  </div>
                  <button 
                    onClick={() => setShowUserMenu(false)}
                    className="flex w-full items-center gap-2 px-3 py-2 text-sm hover:bg-accent transition-colors"
                  >
                    <User className="h-4 w-4" />
                    Profile
                  </button>
                  <Link 
                    href="/settings/api-keys" 
                    onClick={() => setShowUserMenu(false)}
                    className="flex w-full items-center gap-2 px-3 py-2 text-sm hover:bg-accent transition-colors"
                  >
                    <Settings className="h-4 w-4" />
                    Settings
                  </Link>
                  <div className="my-1 h-px bg-border" />
                  <button 
                    onClick={handleSignOut}
                    className="flex w-full items-center gap-2 px-3 py-2 text-sm text-destructive hover:bg-accent transition-colors"
                  >
                    <LogOut className="h-4 w-4" />
                    Sign out
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left Sidebar - Sleek Design */}
        <div className="w-60 border-r bg-muted/20 flex flex-col">
          <div className="px-3 py-2.5 border-b">
            <Link
              href="/dashboard"
              className="inline-flex items-center text-xs text-muted-foreground hover:text-foreground transition-colors"
            >
              <ChevronLeft className="h-3.5 w-3.5 mr-0.5" />
              Back to Dashboard
            </Link>
          </div>

          {/* Tab Toggle */}
          <div className="px-2 py-1.5 border-b">
            <div className="flex bg-muted rounded p-0.5">
              <button
                onClick={() => setSidebarTab("chats")}
                className={cn(
                  "flex-1 flex items-center justify-center gap-1.5 px-2 py-1 text-xs font-medium rounded transition-colors",
                  sidebarTab === "chats"
                    ? "bg-background text-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                <MessageSquare className="h-3.5 w-3.5" />
                Chats
              </button>
              <button
                onClick={() => setSidebarTab("settings")}
                className={cn(
                  "flex-1 flex items-center justify-center gap-1.5 px-2 py-1 text-xs font-medium rounded transition-colors",
                  sidebarTab === "settings"
                    ? "bg-background text-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                <Settings className="h-3.5 w-3.5" />
                Settings
              </button>
            </div>
          </div>

          <ScrollArea className="flex-1">
            {sidebarTab === "chats" ? (
              <div className="p-1.5">
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button onClick={createNewChat} variant="outline" size="sm" className="w-full justify-between gap-2 mb-1.5 h-8 text-xs">
                      <span className="flex items-center gap-1.5">
                        <Plus className="h-3.5 w-3.5" />
                        New Chat
                      </span>
                      <kbd className="text-[9px] text-muted-foreground font-mono bg-muted px-1 py-0.5 rounded">⌘N</kbd>
                    </Button>
                  </TooltipTrigger>
                  <TooltipContent side="right">Create new chat (⌘N)</TooltipContent>
                </Tooltip>
                <div className="space-y-0.5">
                  {chats.map((chat) => (
                    <div
                      key={chat.id}
                      className={cn(
                        "group flex items-center gap-2 px-2 py-1.5 rounded cursor-pointer transition-colors",
                        chat.id === activeChatId ? "bg-accent text-accent-foreground" : "hover:bg-muted"
                      )}
                      onClick={() => setActiveChatId(chat.id)}
                    >
                      <div className="flex-1 min-w-0">
                        <span className="text-xs font-medium truncate block">{chat.name}</span>
                        <span className="text-[10px] text-muted-foreground">{formatRelativeTime(chat.createdAt)}</span>
                      </div>
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <button
                            className="opacity-0 group-hover:opacity-100 p-0.5 rounded hover:bg-background/50 transition-opacity"
                            onClick={(e) => e.stopPropagation()}
                          >
                            <MoreHorizontal className="h-3.5 w-3.5" />
                          </button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          <DropdownMenuItem
                            onClick={(e) => {
                              e.stopPropagation();
                              const newName = prompt("Enter new name:", chat.name);
                              if (newName) renameChat(chat.id, newName);
                            }}
                          >
                            <Pencil className="h-4 w-4 mr-2" />
                            Rename
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            onClick={(e) => {
                              e.stopPropagation();
                              deleteChat(chat.id);
                            }}
                            className="text-destructive"
                          >
                            <Trash2 className="h-4 w-4 mr-2" />
                            Delete
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="p-2.5 space-y-4">
                {/* Query Settings */}
                <div className="space-y-2.5">
                  <h3 className="text-[10px] font-medium uppercase text-muted-foreground tracking-wider">Query</h3>
                  <div className="space-y-2">
                    <SettingItem
                      label="Results limit"
                      tooltip={settingsTooltips.query.defaultLimit}
                      value={settings.query.defaultLimit}
                    >
                      <Slider
                        value={[settings.query.defaultLimit]}
                        onValueChange={([v]) => setSettings((s) => ({ ...s, query: { ...s.query, defaultLimit: v } }))}
                        min={1}
                        max={100}
                        step={1}
                        className="h-4"
                      />
                    </SettingItem>
                    <SettingItem
                      label="Min confidence"
                      tooltip={settingsTooltips.query.scoreThreshold}
                      value={settings.query.scoreThreshold.toFixed(1)}
                    >
                      <Slider
                        value={[settings.query.scoreThreshold]}
                        onValueChange={([v]) => setSettings((s) => ({ ...s, query: { ...s.query, scoreThreshold: v } }))}
                        min={0}
                        max={1}
                        step={0.1}
                      />
                    </SettingItem>
                    <SettingItem
                      label="Vector weight"
                      tooltip={settingsTooltips.query.vectorWeight}
                      value={settings.query.vectorWeight.toFixed(1)}
                    >
                      <Slider
                        value={[settings.query.vectorWeight]}
                        onValueChange={([v]) => setSettings((s) => ({ ...s, query: { ...s.query, vectorWeight: v } }))}
                        min={0}
                        max={1}
                        step={0.1}
                      />
                    </SettingItem>
                    <SettingItem
                      label="Graph weight"
                      tooltip={settingsTooltips.query.graphWeight}
                      value={settings.query.graphWeight.toFixed(1)}
                    >
                      <Slider
                        value={[settings.query.graphWeight]}
                        onValueChange={([v]) => setSettings((s) => ({ ...s, query: { ...s.query, graphWeight: v } }))}
                        min={0}
                        max={1}
                        step={0.1}
                      />
                    </SettingItem>
                  </div>
                </div>

                {/* Embedding Settings */}
                <div className="space-y-2.5">
                  <h3 className="text-[10px] font-medium uppercase text-muted-foreground tracking-wider">Embedding</h3>
                  <div className="space-y-2">
                    <SettingItem
                      label="Object threshold"
                      tooltip={settingsTooltips.embedding.objectConfidence}
                      value={settings.embedding.objectConfidence.toFixed(1)}
                    >
                      <Slider
                        value={[settings.embedding.objectConfidence]}
                        onValueChange={([v]) => setSettings((s) => ({ ...s, embedding: { ...s.embedding, objectConfidence: v } }))}
                        min={0}
                        max={1}
                        step={0.1}
                        className="h-4"
                      />
                    </SettingItem>
                    <SettingItem
                      label="Max objects"
                      tooltip={settingsTooltips.embedding.maxObjects}
                      value={settings.embedding.maxObjects}
                    >
                      <Slider
                        value={[settings.embedding.maxObjects]}
                        onValueChange={([v]) => setSettings((s) => ({ ...s, embedding: { ...s.embedding, maxObjects: v } }))}
                        min={10}
                        max={100}
                        step={10}
                        className="h-4"
                      />
                    </SettingItem>
                  </div>
                </div>

                {/* Scene Graph Settings */}
                <div className="space-y-2.5">
                  <h3 className="text-[10px] font-medium uppercase text-muted-foreground tracking-wider">Scene Graph</h3>
                  <div className="space-y-2">
                    <SettingItem
                      label="Min confidence"
                      tooltip={settingsTooltips.sceneGraph.minConfidence}
                      value={settings.sceneGraph.minConfidence.toFixed(1)}
                    >
                      <Slider
                        value={[settings.sceneGraph.minConfidence]}
                        onValueChange={([v]) => setSettings((s) => ({ ...s, sceneGraph: { ...s.sceneGraph, minConfidence: v } }))}
                        min={0}
                        max={1}
                        step={0.1}
                        className="h-4"
                      />
                    </SettingItem>
                    <SettingToggle
                      label="Extract text (OCR)"
                      tooltip={settingsTooltips.sceneGraph.extractText}
                      checked={settings.sceneGraph.extractText}
                      onCheckedChange={(v) => setSettings((s) => ({ ...s, sceneGraph: { ...s.sceneGraph, extractText: v } }))}
                    />
                  </div>
                </div>

                {/* Attention Settings */}
                <div className="space-y-2.5">
                  <h3 className="text-[10px] font-medium uppercase text-muted-foreground tracking-wider">Attention</h3>
                  <div className="space-y-2">
                    <SettingItem
                      label="Top K regions"
                      tooltip={settingsTooltips.attention.saliencyTopK}
                      value={settings.attention.saliencyTopK}
                    >
                      <Slider
                        value={[settings.attention.saliencyTopK]}
                        onValueChange={([v]) => setSettings((s) => ({ ...s, attention: { ...s.attention, saliencyTopK: v } }))}
                        min={1}
                        max={20}
                        step={1}
                        className="h-4"
                      />
                    </SettingItem>
                    <SettingItem
                      label="Heatmap resolution"
                      tooltip={settingsTooltips.attention.heatmapResolution}
                      value={`${settings.attention.heatmapResolution}px`}
                    >
                      <div className="flex gap-0.5">
                        {[256, 384, 512].map((res) => (
                          <button
                            key={res}
                            onClick={() => setSettings((s) => ({ ...s, attention: { ...s.attention, heatmapResolution: res } }))}
                            className={cn(
                              "flex-1 px-1.5 py-0.5 text-[10px] rounded transition-colors",
                              settings.attention.heatmapResolution === res
                                ? "bg-primary text-primary-foreground"
                                : "bg-muted hover:bg-muted/80 text-muted-foreground"
                            )}
                          >
                            {res}
                          </button>
                        ))}
                      </div>
                    </SettingItem>
                  </div>
                </div>

                {/* Video Settings */}
                <div className="space-y-2.5">
                  <h3 className="text-[10px] font-medium uppercase text-muted-foreground tracking-wider">Video</h3>
                  <div className="space-y-2">
                    <SettingItem
                      label="Keyframe interval"
                      tooltip={settingsTooltips.video.keyframeInterval}
                      value={`${settings.video.keyframeInterval.toFixed(1)}s`}
                    >
                      <Slider
                        value={[settings.video.keyframeInterval]}
                        onValueChange={([v]) => setSettings((s) => ({ ...s, video: { ...s.video, keyframeInterval: v } }))}
                        min={0.5}
                        max={30}
                        step={0.5}
                        className="h-4"
                      />
                    </SettingItem>
                    <SettingItem
                      label="Max keyframes"
                      tooltip={settingsTooltips.video.maxKeyframes}
                      value={settings.video.maxKeyframes}
                    >
                      <Slider
                        value={[settings.video.maxKeyframes]}
                        onValueChange={([v]) => setSettings((s) => ({ ...s, video: { ...s.video, maxKeyframes: v } }))}
                        min={10}
                        max={1000}
                        step={10}
                        className="h-4"
                      />
                    </SettingItem>
                    <SettingItem
                      label="Scene threshold"
                      tooltip={settingsTooltips.video.sceneThreshold}
                      value={settings.video.sceneThreshold.toFixed(0)}
                    >
                      <Slider
                        value={[settings.video.sceneThreshold]}
                        onValueChange={([v]) => setSettings((s) => ({ ...s, video: { ...s.video, sceneThreshold: v } }))}
                        min={0}
                        max={100}
                        step={5}
                        className="h-4"
                      />
                    </SettingItem>
                  </div>
                </div>

                {/* Display Settings */}
                <div className="space-y-2.5">
                  <h3 className="text-[10px] font-medium uppercase text-muted-foreground tracking-wider">Display</h3>
                  <div className="space-y-2">
                    <SettingToggle
                      label="Show timestamps"
                      tooltip={settingsTooltips.display.showTimestamps}
                      checked={settings.display.showTimestamps}
                      onCheckedChange={(v) => setSettings((s) => ({ ...s, display: { ...s.display, showTimestamps: v } }))}
                    />
                    <SettingToggle
                      label="Show confidence scores"
                      tooltip={settingsTooltips.display.showConfidenceScores}
                      checked={settings.display.showConfidenceScores}
                      onCheckedChange={(v) => setSettings((s) => ({ ...s, display: { ...s.display, showConfidenceScores: v } }))}
                    />
                  </div>
                </div>

                {/* Reset Button */}
                <Button variant="outline" size="sm" className="w-full h-7 text-xs" onClick={resetSettings}>
                  <RotateCcw className="h-3 w-3 mr-1.5" />
                  Reset to Defaults
                </Button>
              </div>
            )}
          </ScrollArea>
        </div>

        {/* Main Chat Area */}
        <div className="flex-1 flex flex-col">
          <ScrollArea className="flex-1">
            <div className="max-w-3xl mx-auto px-4 py-8">
              {activeChat?.messages.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-full py-20">
                  <h1 className="text-2xl font-semibold mb-2">Playground</h1>
                  <p className="text-muted-foreground text-center mb-8 max-w-md">
                    Query your visual memories, explore scene graphs, and analyze spatial relationships.
                  </p>
                  {/* Feature Actions - Monotone List with Examples */}
                  <div className="w-full max-w-md space-y-1">
                    {featureActions.map((action) => (
                      <button
                        key={action.id}
                        onClick={() => handleFeatureAction(action.id, action.example)}
                        className="w-full flex items-center gap-3 px-4 py-3 text-left rounded-md hover:bg-muted/50 transition-colors group"
                      >
                        <action.icon className="h-4 w-4 text-muted-foreground" />
                        <span className="text-sm text-muted-foreground group-hover:text-foreground">{action.label}</span>
                        <span className="text-sm text-muted-foreground/60 ml-auto truncate max-w-[200px]">&ldquo;{action.example}&rdquo;</span>
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="space-y-6">
                  {activeChat?.messages.map((message) => (
                    <div
                      key={message.id}
                      className={cn("flex gap-4", message.role === "user" ? "justify-end" : "justify-start")}
                    >
                      <div
                        className={cn(
                          "max-w-[80%] rounded-lg px-4 py-3",
                          message.role === "user" ? "bg-primary text-primary-foreground" : "bg-muted"
                        )}
                      >
                        <p className="text-sm whitespace-pre-wrap">{message.content}</p>
                      </div>
                    </div>
                  ))}
                  {isLoading && (
                    <div className="flex gap-4 justify-start">
                      <div className="bg-muted rounded-lg px-4 py-3">
                        <div className="flex gap-1">
                          <div className="w-2 h-2 bg-foreground/30 rounded-full animate-bounce" />
                          <div className="w-2 h-2 bg-foreground/30 rounded-full animate-bounce [animation-delay:0.1s]" />
                          <div className="w-2 h-2 bg-foreground/30 rounded-full animate-bounce [animation-delay:0.2s]" />
                        </div>
                      </div>
                    </div>
                  )}
                  <div ref={messagesEndRef} />
                </div>
              )}
            </div>
          </ScrollArea>

          {/* Input Area - Seamless */}
          <div className="p-4 border-t border-border/40">
            <div className="max-w-3xl mx-auto">
              <div className="flex items-end gap-2">
                <input type="file" ref={fileInputRef} className="hidden" accept="image/*,video/*" multiple />
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="flex-shrink-0 text-muted-foreground hover:text-foreground"
                      onClick={() => fileInputRef.current?.click()}
                    >
                      <ImageIcon className="h-5 w-5" />
                    </Button>
                  </TooltipTrigger>
                  <TooltipContent side="top">Upload image or video</TooltipContent>
                </Tooltip>
                <div className="flex-1 relative">
                  <Input
                    value={inputValue}
                    onChange={(e) => setInputValue(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !e.shiftKey) {
                        e.preventDefault();
                        sendMessage();
                      }
                    }}
                    placeholder="Ask about your visual memories..."
                    className="flex-1 border-0 bg-transparent focus-visible:ring-0 focus-visible:ring-offset-0 text-base pr-8"
                  />
                  {!inputValue && (
                    <kbd className="absolute right-2 top-1/2 -translate-y-1/2 pointer-events-none text-[10px] text-muted-foreground/50 font-mono bg-muted px-1.5 py-0.5 rounded">
                      /
                    </kbd>
                  )}
                </div>
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button onClick={sendMessage} disabled={!inputValue.trim() || isLoading} size="icon" className="flex-shrink-0">
                      <Send className="h-4 w-4" />
                    </Button>
                  </TooltipTrigger>
                  <TooltipContent side="top">Send message (Enter)</TooltipContent>
                </Tooltip>
              </div>
            </div>
          </div>
        </div>

        {/* Right Sidebar - Memories (Resizable) */}
        <div 
          className="border-l bg-muted/20 flex flex-col relative"
          style={{ width: rightSidebarWidth }}
        >
          {/* Resize Handle */}
          <div
            ref={resizeRef}
            onMouseDown={() => setIsResizing(true)}
            className={cn(
              "absolute left-0 top-0 bottom-0 w-1 cursor-col-resize hover:bg-primary/50 transition-colors z-10",
              isResizing && "bg-primary/50"
            )}
          />
          <div className="px-2.5 py-2 border-b flex items-center justify-between">
            <h2 className="text-xs font-medium text-muted-foreground">Recent Memories</h2>
            <Tooltip>
              <TooltipTrigger asChild>
                <button className="p-0.5 rounded hover:bg-accent transition-colors text-muted-foreground hover:text-foreground">
                  <RefreshCw className="h-3 w-3" />
                </button>
              </TooltipTrigger>
              <TooltipContent side="left">Refresh memories</TooltipContent>
            </Tooltip>
          </div>
          <ScrollArea className="flex-1">
            <div className="p-2 space-y-1.5">
              {memories.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-6 text-center">
                  <div className="w-10 h-10 rounded-full bg-muted flex items-center justify-center mb-2">
                    <Eye className="h-5 w-5 text-muted-foreground" />
                  </div>
                  <p className="text-xs text-muted-foreground mb-0.5">No memories saved yet</p>
                  <p className="text-[10px] text-muted-foreground/60">Upload images or videos to create visual memories</p>
                </div>
              ) : (
                memories.map((memory) => (
                  <div
                    key={memory.id}
                    className="p-2 rounded-md bg-background border hover:border-primary/50 transition-colors cursor-pointer group"
                  >
                    <div className="flex items-start justify-between gap-1.5 mb-1">
                      <p className="text-xs flex-1 leading-relaxed">{memory.content}</p>
                      <span
                        className={cn(
                          "px-1 py-0.5 text-[8px] font-medium rounded uppercase tracking-wide flex-shrink-0",
                          memory.type === "visual" && "bg-blue-500/10 text-blue-500",
                          memory.type === "spatial" && "bg-emerald-500/10 text-emerald-500",
                          memory.type === "semantic" && "bg-purple-500/10 text-purple-500",
                          memory.type === "temporal" && "bg-amber-500/10 text-amber-500"
                        )}
                      >
                        {memory.type}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[10px] text-muted-foreground">
                      <span className="truncate max-w-[100px]">{memory.source}</span>
                      <span>{formatRelativeTime(memory.timestamp)}</span>
                    </div>
                  </div>
                ))
              )}
            </div>
          </ScrollArea>
        </div>
      </div>
    </div>
  );
}
