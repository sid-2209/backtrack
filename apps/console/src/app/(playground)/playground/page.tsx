"use client";

import { useState, useRef, useEffect, useCallback, useMemo } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Slider } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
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
  AlertCircle,
  Loader2,
  Wifi,
  WifiOff,
  Info,
} from "lucide-react";
import { cn } from "@/lib/utils";
import Link from "next/link";
import { useUserStore, useThemeStore, useCommandPaletteStore } from "@/lib/store";
import { playgroundAPI, fileToBase64, MemoryResult as ApiMemoryResult } from "@/lib/playground-api";
import { vlmChat, VLM_MODELS, buildBacktrackSystemPrompt, buildMessagesWithMemoryImages, formatUserMessage, type VLMChatMessage, type BacktrackMemoryContext } from "@/lib/vlm-chat";
import { MemoryDetailModal } from "@/components/memory-detail-modal";
import { SlashCommandMenu, MemoryPicker, useSlashCommandDetection, SLASH_COMMANDS, type SlashCommand, type SelectedMemory } from "@/components/slash-command-menu";
import { CommandExecutor } from "@/lib/command-executor";
import { ChatMessage, ChatLoadingIndicator } from "@/components/chat-message";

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
  /** Image URL context - for assistant messages, this is the image they're analyzing */
  imageContext?: string;
  /** Pre-computed OCR annotations (from OCR service - precise bounding boxes) */
  ocrAnnotations?: Array<{
    id: string;
    label: string;
    x1: number;
    y1: number;
    x2: number;
    y2: number;
    color: string;
    confidence?: number;
  }>;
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
  score?: number;
  thumbnailUrl?: string;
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
  // NOTE: Lower scoreThreshold to 0.01 - SigLIP cross-modal similarities are typically low (0.05-0.15)
  query: { defaultLimit: 20, scoreThreshold: 0.01, vectorWeight: 0.6, graphWeight: 0.4 },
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
  const [memories, setMemories] = useState<Memory[]>([]);
  const [isLoadingMemories, setIsLoadingMemories] = useState(false);
  const [connectionStatus, setConnectionStatus] = useState<"connected" | "disconnected" | "checking">("checking");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  
  // Memory modal state
  const [selectedMemoryId, setSelectedMemoryId] = useState<string | null>(null);
  const [isMemoryModalOpen, setIsMemoryModalOpen] = useState(false);
  
  // Slash command state
  const [showSlashMenu, setShowSlashMenu] = useState(false);
  const [showMemoryPicker, setShowMemoryPicker] = useState(false);
  const [pendingCommand, setPendingCommand] = useState<SlashCommand | null>(null);
  const [selectedMemoryForCommand, setSelectedMemoryForCommand] = useState<SelectedMemory | null>(null);
  
  // Image context state - tracks the current image being discussed (for annotation overlay)
  const [currentImageContext, setCurrentImageContext] = useState<string | null>(null);
  
  // VLM state - API key loaded from environment variable only
  const [vlmApiKey, setVlmApiKey] = useState<string>(process.env.NEXT_PUBLIC_FIREWORKS_API_KEY || "");
  const [selectedVlmModel, setSelectedVlmModel] = useState<string>(VLM_MODELS.QWEN3_VL_235B);
  const [useVlm, setUseVlm] = useState(true);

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
  const inputRef = useRef<HTMLInputElement>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const activeChat = chats.find((c) => c.id === activeChatId);

  // Slash command detection
  const { isSlashCommand, commandArgs, matchedCommand, showMenu: shouldShowSlashMenu } = 
    useSlashCommandDetection(inputValue);
  
  // Memories for command context
  const memoriesForCommands: SelectedMemory[] = useMemo(() => 
    memories.map((m) => ({
      id: m.id,
      content: m.content,
      source: m.source,
      thumbnailUrl: m.thumbnailUrl,
    })),
    [memories]
  );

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

  // Show/hide slash command menu based on input
  useEffect(() => {
    setShowSlashMenu(shouldShowSlashMenu);
  }, [shouldShowSlashMenu]);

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

  // Check backend connection on mount
  useEffect(() => {
    const checkConnection = async () => {
      setConnectionStatus("checking");
      try {
        await playgroundAPI.checkHealth();
        setConnectionStatus("connected");
        setErrorMessage(null);
      } catch (error) {
        console.error("Backend connection failed:", error);
        setConnectionStatus("disconnected");
        setErrorMessage("Unable to connect to Backtrack backend. Some features may be unavailable.");
      }
    };
    
    checkConnection();
    // Re-check every 30 seconds
    const interval = setInterval(checkConnection, 30000);
    return () => clearInterval(interval);
  }, []);

  // Load memories from backend on mount and when connection established
  useEffect(() => {
    const loadMemories = async () => {
      if (connectionStatus !== "connected") return;
      
      setIsLoadingMemories(true);
      try {
        const response = await playgroundAPI.queryText({
          query: "*", // Get all recent memories
          limit: 20,
          scoreThreshold: 0,
        });
        
        const loadedMemories: Memory[] = response.results.map((m: ApiMemoryResult) => ({
          id: m.memory_id,
          content: m.content || "Visual memory",
          source: (m.metadata?.source as string) || "unknown",
          timestamp: new Date(m.created_at || Date.now()),
          type: inferMemoryType(m),
          score: m.score,
          thumbnailUrl: m.thumbnail_url,
        }));
        
        setMemories(loadedMemories);
      } catch (error) {
        console.error("Failed to load memories:", error);
        // Don't show error for empty results
      } finally {
        setIsLoadingMemories(false);
      }
    };

    loadMemories();
  }, [connectionStatus]);

  // Helper to infer memory type from API result
  const inferMemoryType = (m: ApiMemoryResult): "visual" | "semantic" | "spatial" | "temporal" => {
    if (m.scene_graph && m.scene_graph.metadata?.total_relationships && m.scene_graph.metadata.total_relationships > 0) {
      return "spatial";
    }
    if (m.metadata?.type === "video" || m.metadata?.type === "frame") {
      return "temporal";
    }
    return "visual";
  };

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

  // Open memory detail modal
  const openMemoryDetail = (memoryId: string) => {
    setSelectedMemoryId(memoryId);
    setIsMemoryModalOpen(true);
  };

  // Close memory detail modal
  const closeMemoryDetail = () => {
    setIsMemoryModalOpen(false);
    setSelectedMemoryId(null);
  };

  // Handle memory delete from modal
  const handleMemoryDelete = (memoryId: string) => {
    setMemories((prev) => prev.filter((m) => m.id !== memoryId));
  };

  // Handle memory update from modal
  const handleMemoryUpdate = (memoryId: string, updates: { content?: string }) => {
    if (updates.content) {
      setMemories((prev) =>
        prev.map((m) =>
          m.id === memoryId ? { ...m, content: updates.content! } : m
        )
      );
    }
  };

  // Handle slash command selection from menu
  const handleSlashCommandSelect = useCallback((command: SlashCommand) => {
    setShowSlashMenu(false);
    
    if (command.requiresMemory && memoriesForCommands.length > 0 && !selectedMemoryForCommand) {
      // Open memory picker for commands that need a memory
      setPendingCommand(command);
      setShowMemoryPicker(true);
      setInputValue(`/${command.name} `);
    } else {
      // Set the command in input
      setInputValue(`/${command.name} `);
      inputRef.current?.focus();
    }
  }, [memoriesForCommands, selectedMemoryForCommand]);

  // Handle memory selection for command
  const handleMemorySelectForCommand = useCallback((memory: SelectedMemory) => {
    setShowMemoryPicker(false);
    setSelectedMemoryForCommand(memory);
    
    if (pendingCommand) {
      setInputValue(`/${pendingCommand.name} @mem:${memory.id} `);
      setPendingCommand(null);
    }
    
    inputRef.current?.focus();
  }, [pendingCommand]);

  // Execute slash command
  const executeSlashCommand = useCallback(async (command: SlashCommand, args: string) => {
    if (!activeChat) return;

    setIsLoading(true);
    setErrorMessage(null);

    // Add user message showing the command
    const userMessage: Message = {
      id: Date.now().toString(),
      role: "user",
      content: `/${command.name} ${args}`.trim(),
      timestamp: new Date(),
    };

    setChats((prev) =>
      prev.map((c) =>
        c.id === activeChatId
          ? {
              ...c,
              messages: [...c.messages, userMessage],
              name: c.messages.length === 0 ? `/${command.name}` : c.name,
            }
          : c
      )
    );

    try {
      const result = await CommandExecutor.execute({
        command,
        args,
        memoryId: selectedMemoryForCommand?.id,
        memories: memoriesForCommands.map((m) => ({
          id: m.id,
          content: m.content,
          source: m.source,
          thumbnailUrl: m.thumbnailUrl,
        })),
        selectedMemory: selectedMemoryForCommand ? {
          id: selectedMemoryForCommand.id,
          content: selectedMemoryForCommand.content,
        } : null,
        vlmApiKey,
        vlmModel: selectedVlmModel,
        settings: {
          query: {
            defaultLimit: settings.query.defaultLimit,
            scoreThreshold: settings.query.scoreThreshold,
          },
          sceneGraph: {
            minConfidence: settings.sceneGraph.minConfidence,
          },
        },
      });

      // Handle special result types
      if (result.type === "upload") {
        fileInputRef.current?.click();
        setInputValue("");
        setSelectedMemoryForCommand(null);
        setIsLoading(false);
        return;
      }

      if (result.needsMemorySelection && result.command) {
        setPendingCommand(result.command);
        setShowMemoryPicker(true);
        setIsLoading(false);
        return;
      }

      // Update memories if returned
      if (result.memories && result.memories.length > 0) {
        setMemories(result.memories.map((m) => ({
          id: m.id,
          content: m.content,
          source: m.source || "command_result",
          timestamp: new Date(),
          type: m.type || "visual",
          thumbnailUrl: m.thumbnailUrl,
        })));
      }

      // Extract image context from command result data (for annotation commands)
      const resultData = result.data as { 
        imageBase64?: string; 
        memoryId?: string; 
        action?: string;
        ocrAnnotations?: Array<{
          id: string;
          label: string;
          x1: number;
          y1: number;
          x2: number;
          y2: number;
          color: string;
          confidence?: number;
        }>;
      } | undefined;
      let imageContext: string | undefined;
      
      if (resultData?.imageBase64) {
        // Command returned image data directly
        imageContext = resultData.imageBase64;
        // Also update the global image context for future messages
        setCurrentImageContext(resultData.imageBase64);
      } else if (resultData?.memoryId) {
        // Command referenced a memory - use current context or fetch
        imageContext = currentImageContext || undefined;
      }

      // Add assistant response
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: result.content,
        timestamp: new Date(),
        imageContext, // Include image context for annotation overlay
        ocrAnnotations: resultData?.ocrAnnotations, // Include OCR annotations (precise bounding boxes)
      };

      setChats((prev) =>
        prev.map((c) =>
          c.id === activeChatId
            ? { ...c, messages: [...c.messages, assistantMessage] }
            : c
        )
      );
    } catch (error) {
      console.error("Command execution failed:", error);
      const errorMsg = error instanceof Error ? error.message : "Command failed";
      setErrorMessage(errorMsg);

      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: `❌ Command failed: ${errorMsg}`,
        timestamp: new Date(),
      };

      setChats((prev) =>
        prev.map((c) =>
          c.id === activeChatId
            ? { ...c, messages: [...c.messages, assistantMessage] }
            : c
        )
      );
    } finally {
      setIsLoading(false);
      setInputValue("");
      setSelectedMemoryForCommand(null);
    }
  }, [activeChat, activeChatId, selectedMemoryForCommand, memoriesForCommands, vlmApiKey, selectedVlmModel, settings, currentImageContext]);

  // Send message (handles both regular messages and slash commands)
  const sendMessage = useCallback(async () => {
    if (!inputValue.trim() || isLoading || !activeChat) return;

    // Check if this is a slash command
    if (isSlashCommand && matchedCommand) {
      await executeSlashCommand(matchedCommand, commandArgs);
      return;
    }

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
    setErrorMessage(null);

    try {
      // Query memories based on user input
      let queryResponse;
      let relevantMemories: Memory[] = [];
      
      try {
        queryResponse = await playgroundAPI.queryText({
          query: inputValue,
          limit: settings.query.defaultLimit,
          scoreThreshold: settings.query.scoreThreshold,
          includeSceneGraph: true,
        });

        // Update memories sidebar with relevant results
        if (queryResponse.results.length > 0) {
          relevantMemories = queryResponse.results.map((m: ApiMemoryResult) => ({
            id: m.memory_id,
            content: m.content || "Visual memory",
            source: (m.metadata?.source as string) || "query_result",
            timestamp: new Date(m.created_at || Date.now()),
            type: inferMemoryType(m),
            score: m.score,
            thumbnailUrl: m.thumbnail_url,
          }));
          setMemories(relevantMemories);
        }
      } catch (queryError) {
        console.warn("Memory query failed, continuing with VLM only:", queryError);
      }

      // Use VLM for intelligent response
      if (useVlm && vlmApiKey) {
        // Set the API key
        vlmChat.setApiKey(vlmApiKey);

        // Build memory context for VLM
        const memoryContext: BacktrackMemoryContext[] = relevantMemories.map((m) => ({
          id: m.id,
          content: m.content,
          type: m.type,
          score: m.score,
        }));

        // ENTERPRISE FEATURE: Fetch actual images for VLM analysis
        // This ensures the VLM can actually see the retrieved memories
        const memoryImages: Array<{ id: string; dataUri: string; content: string }> = [];
        
        // Fetch images for top 3 relevant memories (to keep context manageable)
        const topMemories = relevantMemories.slice(0, 3);
        for (const memory of topMemories) {
          try {
            const imageData = await playgroundAPI.getMemoryImageBase64(memory.id, "384");
            memoryImages.push({
              id: memory.id,
              dataUri: imageData.data_uri,
              content: memory.content,
            });
          } catch (imgErr) {
            console.warn(`Failed to fetch image for memory ${memory.id}:`, imgErr);
          }
        }

        // Build VLM messages with actual images
        const conversationHistory = activeChat.messages.slice(-6).map((msg) => ({
          role: msg.role as "user" | "assistant",
          content: msg.content,
        }));

        let vlmMessages: VLMChatMessage[];
        
        if (memoryImages.length > 0) {
          // Use enterprise method with actual images
          vlmMessages = buildMessagesWithMemoryImages(
            buildBacktrackSystemPrompt(memoryContext),
            conversationHistory,
            inputValue,
            memoryImages
          );
        } else {
          // Fallback to text-only
          vlmMessages = [
            {
              role: "system",
              content: buildBacktrackSystemPrompt(memoryContext),
            },
            ...conversationHistory,
            formatUserMessage(inputValue),
          ];
        }

        // Call VLM
        const vlmResponse = await vlmChat.chat(vlmMessages, {
          model: selectedVlmModel,
          maxTokens: 2048,
          temperature: 0.7,
        });

        const vlmContent = vlmResponse.choices[0]?.message?.content || "No response generated.";

        // Add memory context info if available
        let responseContent = vlmContent;
        if (relevantMemories.length > 0 && !responseContent.includes("memor")) {
          responseContent += `\n\n---\n📚 *${relevantMemories.length} related memories found. See the right sidebar for details.*`;
        }

        const assistantMessage: Message = {
          id: (Date.now() + 1).toString(),
          role: "assistant",
          content: responseContent,
          timestamp: new Date(),
        };

        setChats((prev) =>
          prev.map((c) =>
            c.id === activeChatId
              ? { ...c, messages: [...c.messages, assistantMessage] }
              : c
          )
        );
      } else {
        // Fallback: Use simple query-based response (no VLM)
        let responseContent = "";
        
        if (queryResponse && queryResponse.results.length > 0) {
          responseContent = `Found ${queryResponse.results.length} relevant memories matching your query.\n\n`;
          
          const topResults = queryResponse.results.slice(0, 3);
          topResults.forEach((result: ApiMemoryResult, index: number) => {
            responseContent += `**${index + 1}. ${result.content || "Visual memory"}**\n`;
            responseContent += `   - Relevance: ${((result.score || 0) * 100).toFixed(1)}%\n`;
            if (result.scene_graph?.metadata?.total_objects) {
              responseContent += `   - Objects detected: ${result.scene_graph.metadata.total_objects}\n`;
            }
            if (result.scene_graph?.metadata?.primary_objects) {
              responseContent += `   - Primary objects: ${result.scene_graph.metadata.primary_objects.join(", ")}\n`;
            }
            responseContent += "\n";
          });

          responseContent += `Query completed in ${queryResponse.query_time_ms}ms. `;
          responseContent += "You can click on any memory in the right sidebar to explore its scene graph.";
        } else {
          responseContent = "I couldn't find any memories matching your query. Try:\n";
          responseContent += "- Using different keywords\n";
          responseContent += "- Uploading an image first to create memories\n";
          responseContent += "- Asking about objects or scenes in your stored images\n\n";
          responseContent += "*Tip: Enable VLM mode in settings for intelligent conversations.*";
        }

        const assistantMessage: Message = {
          id: (Date.now() + 1).toString(),
          role: "assistant",
          content: responseContent,
          timestamp: new Date(),
        };

        setChats((prev) =>
          prev.map((c) =>
            c.id === activeChatId
              ? { ...c, messages: [...c.messages, assistantMessage] }
              : c
          )
        );
      }
    } catch (error) {
      console.error("Query failed:", error);
      
      const errorMsg = error instanceof Error ? error.message : "Query failed";
      setErrorMessage(errorMsg);
      
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: `Sorry, I encountered an error while processing your request: ${errorMsg}\n\nPlease check your backend connection and try again.`,
        timestamp: new Date(),
      };

      setChats((prev) =>
        prev.map((c) =>
          c.id === activeChatId
            ? { ...c, messages: [...c.messages, assistantMessage] }
            : c
        )
      );
    } finally {
      setIsLoading(false);
    }
  }, [inputValue, isLoading, activeChat, activeChatId, settings.query.defaultLimit, settings.query.scoreThreshold, inferMemoryType, isSlashCommand, matchedCommand, commandArgs, executeSlashCommand]);

  // Handle feature action (legacy - now using slash commands)
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const handleFeatureAction = (actionId: string, _example: string) => {
    // Map feature actions to slash commands
    const commandMap: Record<string, string> = {
      upload: "/store",
      search: "/query ",
      spatial: "/spatial ",
      graph: "/graph ",
      attention: "/attention ",
      video: "/video ",
    };
    
    const slashCommand = commandMap[actionId];
    if (slashCommand) {
      setInputValue(slashCommand);
      inputRef.current?.focus();
    } else if (actionId === "upload") {
      fileInputRef.current?.click();
    }
  };

  // Handle file upload
  const handleFileUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    // Validate file type
    const validTypes = ["image/jpeg", "image/png", "image/gif", "image/webp", "video/mp4", "video/webm"];
    if (!validTypes.includes(file.type)) {
      setErrorMessage("Invalid file type. Please upload an image (JPEG, PNG, GIF, WebP) or video (MP4, WebM).");
      return;
    }

    setIsLoading(true);
    setErrorMessage(null);

    try {
      // Add user message about upload
      const userMessage: Message = {
        id: Date.now().toString(),
        role: "user",
        content: `Uploading and analyzing: ${file.name}`,
        attachments: [{
          type: file.type.startsWith("video/") ? "video" : "image",
          url: URL.createObjectURL(file),
          name: file.name,
        }],
        timestamp: new Date(),
      };

      setChats((prev) =>
        prev.map((c) =>
          c.id === activeChatId
            ? {
                ...c,
                messages: [...c.messages, userMessage],
                name: c.messages.length === 0 ? `Analyzing: ${file.name}` : c.name,
              }
            : c
        )
      );

      // Convert to base64 and store
      const base64 = await fileToBase64(file);
      
      // Store image context for annotation overlay functionality (only for images)
      if (!file.type.startsWith("video/")) {
        setCurrentImageContext(base64);
      }
      
      if (file.type.startsWith("video/")) {
        // Process video
        const result = await playgroundAPI.processVideo({
          file,
          content: `Uploaded from playground: ${file.name}`,
          extractKeyframes: true,
          keyframeIntervalSec: settings.video.keyframeInterval,
        });

        const assistantMessage: Message = {
          id: (Date.now() + 1).toString(),
          role: "assistant",
          content: `Video processed successfully!\n\n` +
            `- **Video ID**: ${result.video_id}\n` +
            `- **Duration**: ${result.duration_sec.toFixed(1)} seconds\n` +
            `- **Keyframes extracted**: ${result.keyframes.length}\n` +
            `- **Scene changes detected**: ${result.scene_changes.length}\n\n` +
            `You can now query moments from this video using natural language.`,
          timestamp: new Date(),
        };

        setChats((prev) =>
          prev.map((c) =>
            c.id === activeChatId
              ? { ...c, messages: [...c.messages, assistantMessage] }
              : c
          )
        );
      } else {
        // Store image memory
        const result = await playgroundAPI.storeMemory({
          imageBase64: base64,
          content: `Uploaded from playground: ${file.name}`,
          generateSceneGraph: settings.sceneGraph.minConfidence > 0,
        });

        // Add to memories
        const newMemory: Memory = {
          id: result.memory_id,
          content: file.name,
          source: "playground_upload",
          timestamp: new Date(),
          type: result.scene_graph ? "spatial" : "visual",
        };
        setMemories((prev) => [newMemory, ...prev]);

        const assistantMessage: Message = {
          id: (Date.now() + 1).toString(),
          role: "assistant",
          content: `Image stored successfully!\n\n` +
            `- **Memory ID**: ${result.memory_id}\n` +
            `- **Embedding**: Generated (${result.embedding_generated ? "✓" : "pending"})\n` +
            (result.scene_graph
              ? `- **Scene Graph**: ${result.scene_graph.metadata?.total_objects || 0} objects, ${result.scene_graph.metadata?.total_relationships || 0} relationships\n`
              : "") +
            `- **Processing time**: ${result.processing_time_ms}ms\n\n` +
            `You can now search for this image using natural language queries.`,
          timestamp: new Date(),
        };

        setChats((prev) =>
          prev.map((c) =>
            c.id === activeChatId
              ? { ...c, messages: [...c.messages, assistantMessage] }
              : c
          )
        );
      }
    } catch (error) {
      console.error("Upload failed:", error);
      const errorMsg = error instanceof Error ? error.message : "Upload failed";
      setErrorMessage(errorMsg);

      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: `Failed to process the file: ${errorMsg}\n\nPlease check your backend connection and try again.`,
        timestamp: new Date(),
      };

      setChats((prev) =>
        prev.map((c) =>
          c.id === activeChatId
            ? { ...c, messages: [...c.messages, assistantMessage] }
            : c
        )
      );
    } finally {
      setIsLoading(false);
      // Reset file input
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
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

  // Refresh memories from backend
  const refreshMemories = async () => {
    setIsLoadingMemories(true);
    try {
      const response = await playgroundAPI.queryText({
        query: "*",
        limit: 20,
        scoreThreshold: 0,
      });
      
      const loadedMemories: Memory[] = response.results.map((m: ApiMemoryResult) => ({
        id: m.memory_id,
        content: m.content || "Visual memory",
        source: (m.metadata?.source as string) || "unknown",
        timestamp: new Date(m.created_at || Date.now()),
        type: inferMemoryType(m),
        score: m.score,
        thumbnailUrl: m.thumbnail_url,
      }));
      
      setMemories(loadedMemories);
      setErrorMessage(null);
    } catch (error) {
      console.error("Failed to refresh memories:", error);
      setErrorMessage("Failed to refresh memories");
    } finally {
      setIsLoadingMemories(false);
    }
  };

  return (
    <div className="flex flex-col h-screen bg-background">
      {/* Connection status banner */}
      {connectionStatus === "disconnected" && (
        <div className="bg-destructive/10 border-b border-destructive/20 px-4 py-2 flex items-center gap-2 text-sm">
          <WifiOff className="h-4 w-4 text-destructive" />
          <span className="text-destructive">Backend disconnected. Some features may be unavailable.</span>
          <button 
            onClick={() => window.location.reload()} 
            className="ml-auto text-xs text-destructive hover:underline"
          >
            Retry
          </button>
        </div>
      )}
      
      {/* Error message banner */}
      {errorMessage && connectionStatus !== "disconnected" && (
        <div className="bg-amber-500/10 border-b border-amber-500/20 px-4 py-2 flex items-center gap-2 text-sm">
          <AlertCircle className="h-4 w-4 text-amber-600" />
          <span className="text-amber-700 dark:text-amber-400">{errorMessage}</span>
          <button 
            onClick={() => setErrorMessage(null)} 
            className="ml-auto text-xs text-amber-600 hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Main Header */}
      <header className="h-11 border-b border-border/40 bg-background/95 backdrop-blur-sm flex items-center justify-between px-4 flex-shrink-0">
        {/* Connection indicator */}
        <div className="flex items-center gap-2">
          <Tooltip>
            <TooltipTrigger asChild>
              <div className={cn(
                "flex items-center gap-1.5 px-2 py-1 rounded text-xs",
                connectionStatus === "connected" && "text-green-600 bg-green-500/10",
                connectionStatus === "disconnected" && "text-destructive bg-destructive/10",
                connectionStatus === "checking" && "text-muted-foreground bg-muted"
              )}>
                {connectionStatus === "connected" && <Wifi className="h-3 w-3" />}
                {connectionStatus === "disconnected" && <WifiOff className="h-3 w-3" />}
                {connectionStatus === "checking" && <Loader2 className="h-3 w-3 animate-spin" />}
                <span className="hidden sm:inline">
                  {connectionStatus === "connected" && "Connected"}
                  {connectionStatus === "disconnected" && "Disconnected"}
                  {connectionStatus === "checking" && "Connecting..."}
                </span>
              </div>
            </TooltipTrigger>
            <TooltipContent>
              {connectionStatus === "connected" && "Connected to Backtrack backend"}
              {connectionStatus === "disconnected" && "Unable to connect to backend"}
              {connectionStatus === "checking" && "Checking backend connection..."}
            </TooltipContent>
          </Tooltip>
        </div>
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
                    {memories.length === 0 ? (
                      <div className="px-3 py-4 text-center text-sm text-muted-foreground">
                        No recent notifications
                      </div>
                    ) : (
                      memories.slice(0, 3).map((memory) => (
                        <div key={memory.id} className="px-3 py-2 hover:bg-accent transition-colors cursor-pointer">
                          <p className="text-sm">Memory stored: {memory.content}</p>
                          <p className="text-xs text-muted-foreground">{formatRelativeTime(memory.timestamp)}</p>
                        </div>
                      ))
                    )}
                  </div>
                  <div className="px-3 py-2 border-t border-border">
                    <Link href="/memories" className="text-xs text-primary hover:underline">View all memories</Link>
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

                {/* VLM Settings */}
                <div className="space-y-2.5">
                  <h3 className="text-[10px] font-medium uppercase text-muted-foreground tracking-wider flex items-center gap-1.5">
                    <Sparkles className="h-3 w-3" />
                    VLM (AI Chat)
                  </h3>
                  <div className="space-y-2">
                    <SettingToggle
                      label="Enable VLM"
                      tooltip="Use Fireworks.ai Vision Language Model for intelligent chat responses. When disabled, only memory search results are shown."
                      checked={useVlm}
                      onCheckedChange={setUseVlm}
                    />
                    {useVlm && (
                      <>
                        <div>
                          <div className="flex items-center gap-1 mb-1.5">
                            <span className="text-xs text-muted-foreground">Model</span>
                            <Tooltip>
                              <TooltipTrigger asChild>
                                <button className="text-muted-foreground/50 hover:text-muted-foreground transition-colors">
                                  <HelpCircle className="h-3 w-3" />
                                </button>
                              </TooltipTrigger>
                              <TooltipContent side="right" className="max-w-[240px] text-[10px] leading-relaxed">
                                Choose the VLM model. Larger models provide better quality but may be slower and more expensive.
                              </TooltipContent>
                            </Tooltip>
                          </div>
                          <select
                            value={selectedVlmModel}
                            onChange={(e) => setSelectedVlmModel(e.target.value)}
                            className="w-full h-7 px-2 text-xs rounded border border-input bg-background"
                          >
                            <option value={VLM_MODELS.QWEN3_VL_235B}>Qwen3 VL 235B (Best)</option>
                            <option value={VLM_MODELS.LLAMA4_MAVERICK}>Llama 4 Maverick (1M ctx)</option>
                            <option value={VLM_MODELS.QWEN2_5_VL_72B}>Qwen2.5 VL 72B</option>
                            <option value={VLM_MODELS.LLAMA_3_2_90B_VISION}>Llama 3.2 90B Vision</option>
                            <option value={VLM_MODELS.QWEN3_VL_32B}>Qwen3 VL 32B (Fast)</option>
                          </select>
                        </div>
                        <div>
                          <div className="flex items-center gap-1 mb-1.5">
                            <span className="text-xs text-muted-foreground">API Key</span>
                            <Tooltip>
                              <TooltipTrigger asChild>
                                <button className="text-muted-foreground/50 hover:text-muted-foreground transition-colors">
                                  <HelpCircle className="h-3 w-3" />
                                </button>
                              </TooltipTrigger>
                              <TooltipContent side="right" className="max-w-[240px] text-[10px] leading-relaxed">
                                Your Fireworks.ai API key. Get one at fireworks.ai/api-keys
                              </TooltipContent>
                            </Tooltip>
                          </div>
                          <Input
                            type="password"
                            value={vlmApiKey}
                            onChange={(e) => setVlmApiKey(e.target.value)}
                            placeholder="fw_..."
                            className="h-7 text-xs"
                          />
                        </div>
                      </>
                    )}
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
                  <p className="text-muted-foreground text-center mb-6 max-w-md">
                    Query your visual memories, explore scene graphs, and analyze spatial relationships.
                  </p>
                  
                  {/* Slash Commands Hint */}
                  <div className="mb-8 text-center">
                    <p className="text-sm text-muted-foreground mb-2">
                      Type <kbd className="px-1.5 py-0.5 rounded bg-muted font-mono text-xs">/</kbd> to access commands
                    </p>
                    <div className="flex flex-wrap justify-center gap-2">
                      {SLASH_COMMANDS.slice(0, 6).map((cmd) => (
                        <button
                          key={cmd.id}
                          onClick={() => {
                            setInputValue(`/${cmd.name} `);
                            inputRef.current?.focus();
                          }}
                          className="px-2 py-1 text-xs rounded-full bg-muted hover:bg-accent transition-colors text-muted-foreground hover:text-foreground"
                        >
                          /{cmd.name}
                        </button>
                      ))}
                    </div>
                  </div>
                  
                  {/* Feature Actions - Now as Slash Commands */}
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
                <div className="space-y-4">
                  {activeChat?.messages.map((message) => (
                    <ChatMessage
                      key={message.id}
                      role={message.role}
                      content={message.content}
                      timestamp={message.timestamp}
                      showTimestamp={settings.display.showTimestamps}
                      imageUrl={message.role === "assistant" ? (message.imageContext || currentImageContext || undefined) : undefined}
                      ocrAnnotations={message.ocrAnnotations}
                    />
                  ))}
                  {isLoading && <ChatLoadingIndicator />}
                  <div ref={messagesEndRef} />
                </div>
              )}
            </div>
          </ScrollArea>

          {/* Input Area - With Slash Commands */}
          <div className="p-4 border-t border-border/40">
            <div className="max-w-3xl mx-auto">
              <div className="flex items-end gap-2 relative">
                <input 
                  type="file" 
                  ref={fileInputRef} 
                  className="hidden" 
                  accept="image/*,video/*" 
                  onChange={handleFileUpload}
                />
                
                {/* Slash Command Menu */}
                <SlashCommandMenu
                  isOpen={showSlashMenu}
                  onClose={() => setShowSlashMenu(false)}
                  onSelect={handleSlashCommandSelect}
                  filterText={inputValue}
                />
                
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="flex-shrink-0 text-muted-foreground hover:text-foreground"
                      onClick={() => fileInputRef.current?.click()}
                      disabled={isLoading || connectionStatus === "disconnected"}
                    >
                      <ImageIcon className="h-5 w-5" />
                    </Button>
                  </TooltipTrigger>
                  <TooltipContent side="top">Upload image or video</TooltipContent>
                </Tooltip>
                <div className="flex-1 relative">
                  <Input
                    ref={inputRef}
                    value={inputValue}
                    onChange={(e) => setInputValue(e.target.value)}
                    onKeyDown={(e) => {
                      // Don't submit if slash menu is open (let it handle navigation)
                      if (showSlashMenu && (e.key === "ArrowUp" || e.key === "ArrowDown" || e.key === "Tab")) {
                        return;
                      }
                      if (e.key === "Enter" && !e.shiftKey && !showSlashMenu) {
                        e.preventDefault();
                        sendMessage();
                      }
                      if (e.key === "Escape") {
                        setShowSlashMenu(false);
                      }
                    }}
                    placeholder="Ask about your visual memories... (type / for commands)"
                    className="flex-1 border-0 bg-transparent focus-visible:ring-0 focus-visible:ring-offset-0 text-base pr-8"
                  />
                  {!inputValue && (
                    <div className="absolute right-2 top-1/2 -translate-y-1/2 pointer-events-none flex items-center gap-1">
                      <kbd className="text-[10px] text-muted-foreground/50 font-mono bg-muted px-1.5 py-0.5 rounded">
                        /
                      </kbd>
                    </div>
                  )}
                  {/* Show selected memory indicator */}
                  {selectedMemoryForCommand && (
                    <div className="absolute left-0 -top-7 flex items-center gap-1 text-[10px] text-muted-foreground bg-primary/10 px-2 py-1 rounded">
                      <ImageIcon className="h-3 w-3 text-primary" />
                      <span className="truncate max-w-[200px]">{selectedMemoryForCommand.content}</span>
                      <button 
                        onClick={() => setSelectedMemoryForCommand(null)}
                        className="ml-1 hover:text-foreground"
                      >
                        ×
                      </button>
                    </div>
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
            <h2 className="text-xs font-medium text-muted-foreground">
              {isLoadingMemories ? "Loading..." : `Memories (${memories.length})`}
            </h2>
            <Tooltip>
              <TooltipTrigger asChild>
                <button 
                  onClick={refreshMemories}
                  disabled={isLoadingMemories || connectionStatus === "disconnected"}
                  className={cn(
                    "p-0.5 rounded hover:bg-accent transition-colors text-muted-foreground hover:text-foreground",
                    isLoadingMemories && "animate-spin"
                  )}
                >
                  <RefreshCw className="h-3 w-3" />
                </button>
              </TooltipTrigger>
              <TooltipContent side="left">Refresh memories</TooltipContent>
            </Tooltip>
          </div>
          <ScrollArea className="flex-1">
            <div className="p-2 space-y-1.5">
              {isLoadingMemories ? (
                <div className="flex flex-col items-center justify-center py-6">
                  <Loader2 className="h-6 w-6 text-muted-foreground animate-spin mb-2" />
                  <p className="text-xs text-muted-foreground">Loading memories...</p>
                </div>
              ) : connectionStatus === "disconnected" ? (
                <div className="flex flex-col items-center justify-center py-6 text-center">
                  <div className="w-10 h-10 rounded-full bg-destructive/10 flex items-center justify-center mb-2">
                    <WifiOff className="h-5 w-5 text-destructive" />
                  </div>
                  <p className="text-xs text-muted-foreground mb-0.5">Backend disconnected</p>
                  <p className="text-[10px] text-muted-foreground/60">Unable to load memories</p>
                </div>
              ) : memories.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-6 text-center">
                  <div className="w-10 h-10 rounded-full bg-muted flex items-center justify-center mb-2">
                    <Eye className="h-5 w-5 text-muted-foreground" />
                  </div>
                  <p className="text-xs text-muted-foreground mb-0.5">No memories yet</p>
                  <p className="text-[10px] text-muted-foreground/60">Upload images to create memories</p>
                  <Button 
                    variant="outline" 
                    size="sm" 
                    className="mt-3 text-xs h-7"
                    onClick={() => fileInputRef.current?.click()}
                  >
                    <Upload className="h-3 w-3 mr-1.5" />
                    Upload Image
                  </Button>
                </div>
              ) : (
                memories.map((memory) => (
                  <div
                    key={memory.id}
                    className="p-2 rounded-md bg-background border hover:border-primary/50 transition-colors cursor-pointer group relative"
                    onClick={() => openMemoryDetail(memory.id)}
                  >
                    {/* Three-dot menu */}
                    <div className="absolute top-1 right-1 opacity-0 group-hover:opacity-100 transition-opacity z-10">
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild onClick={(e) => e.stopPropagation()}>
                          <button className="p-1 rounded hover:bg-accent transition-colors">
                            <MoreHorizontal className="h-3 w-3 text-muted-foreground" />
                          </button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end" className="w-36">
                          <DropdownMenuItem
                            onClick={(e) => {
                              e.stopPropagation();
                              openMemoryDetail(memory.id);
                            }}
                          >
                            <Info className="h-3.5 w-3.5 mr-2" />
                            <span className="text-xs">View Details</span>
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            onClick={(e) => {
                              e.stopPropagation();
                              openMemoryDetail(memory.id);
                            }}
                          >
                            <Pencil className="h-3.5 w-3.5 mr-2" />
                            <span className="text-xs">Edit</span>
                          </DropdownMenuItem>
                          <DropdownMenuSeparator />
                          <DropdownMenuItem
                            onClick={async (e) => {
                              e.stopPropagation();
                              try {
                                await playgroundAPI.deleteMemory(memory.id);
                                handleMemoryDelete(memory.id);
                              } catch (err) {
                                console.error("Failed to delete memory:", err);
                              }
                            }}
                            className="text-destructive focus:text-destructive"
                          >
                            <Trash2 className="h-3.5 w-3.5 mr-2" />
                            <span className="text-xs">Delete</span>
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </div>
                    
                    <div className="flex items-start justify-between gap-1.5 mb-1 pr-6">
                      <p className="text-xs flex-1 leading-relaxed line-clamp-2" title={memory.content}>{memory.content}</p>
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
                    {settings.display.showConfidenceScores && memory.score !== undefined && (
                      <div className="mb-1">
                        <div className="h-1 bg-muted rounded-full overflow-hidden">
                          <div 
                            className="h-full bg-primary/60 rounded-full transition-all"
                            style={{ width: `${Math.max(Math.round(memory.score * 100), 5)}%` }}
                          />
                        </div>
                        <span className="text-[10px] text-muted-foreground/70">
                          {(memory.score * 100).toFixed(1)}%
                        </span>
                      </div>
                    )}
                    <div className="flex items-center justify-between text-[10px] text-muted-foreground/60">
                      {memory.source && memory.source !== "unknown" ? (
                        <span className="truncate max-w-[100px]" title={memory.source}>{memory.source}</span>
                      ) : (
                        <span className="font-mono text-muted-foreground/40">{memory.id.slice(0, 8)}...</span>
                      )}
                      {settings.display.showTimestamps && (
                        <span>{formatRelativeTime(memory.timestamp)}</span>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          </ScrollArea>
        </div>
      </div>
      
      {/* Memory Detail Modal */}
      <MemoryDetailModal
        isOpen={isMemoryModalOpen}
        onClose={closeMemoryDetail}
        memoryId={selectedMemoryId}
        onDelete={handleMemoryDelete}
        onUpdate={handleMemoryUpdate}
      />
      
      {/* Memory Picker for Slash Commands */}
      <MemoryPicker
        isOpen={showMemoryPicker}
        onClose={() => {
          setShowMemoryPicker(false);
          setPendingCommand(null);
        }}
        onSelect={handleMemorySelectForCommand}
        memories={memoriesForCommands}
        command={pendingCommand}
      />
    </div>
  );
}
