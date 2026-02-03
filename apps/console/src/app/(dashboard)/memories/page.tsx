"use client";

import * as React from "react";
import Image from "next/image";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { ErrorFallback, EmptyState } from "@/components/error-boundary";
import { useMemories, useDeleteMemory, usePrefetch } from "@/lib/hooks";
import { formatRelativeTime, cn } from "@/lib/utils";
import { useMemoryFilterStore } from "@/lib/store";
import { toast } from "@/components/ui/toaster";
import { MemoryDetailSidebar } from "@/components/memory/MemoryDetailSidebar";
import type { Memory } from "@/lib/api";

import {
  Search,
  Grid,
  List,
  Image as ImageIcon,
  Video,
  Eye,
  Trash2,
  Brain,
  RefreshCw,
  HelpCircle,
  Network,
  Copy,
  Filter,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

type ViewMode = "grid" | "list";

const TOOLTIPS = {
  search: "Search through memories by content description, detected objects, tags, or scene graph relationships.",
  filters: "Filter memories by type, processing status, date range, or custom tags.",
  gridView: "Display memories as visual cards in a responsive grid.",
  listView: "Display memories as compact rows with detailed metadata.",
  refresh: "Reload the memories list to fetch the latest data.",
  bulkDelete: "Permanently delete all selected memories.",
  selectAll: "Select or deselect all visible memories.",
  memoryId: "Unique identifier (UUID). Click to copy.",
  memoryType: "Content type: image, video, or frame.",
  memoryTags: "Labels describing the memory content.",
  memoryTimestamp: "When this memory was ingested.",
  memorySceneGraph: "Whether spatial relationships have been extracted.",
  memoryAttention: "Whether attention heatmaps have been captured.",
  typeAll: "Show all memory types.",
  typeImage: "Show only image memories.",
  typeVideo: "Show only video memories.",
  viewMemory: "Open detailed view with scene graph and metadata.",
  deleteMemory: "Delete this memory and all associated data.",
  copyId: "Copy memory ID to clipboard.",
};

export default function MemoriesPage() {
  const [viewMode, setViewMode] = React.useState<ViewMode>("list");
  const [selectedMemories, setSelectedMemories] = React.useState<string[]>([]);
  const [sidebarMemoryId, setSidebarMemoryId] = React.useState<string | null>(null);
  const { filters, setSearch, setTypes, reset } = useMemoryFilterStore();
  const [showFilters, setShowFilters] = React.useState(false);
  const [page, setPage] = React.useState(1);
  const { prefetchMemory } = usePrefetch();

  const {
    data: memoriesData,
    isLoading,
    error,
    refetch,
    isFetching,
  } = useMemories({
    page,
    limit: 24,
    search: filters.search || undefined,
    type: filters.types.length === 1 ? filters.types[0] : undefined,
  });

  const deleteMemory = useDeleteMemory();
  const memories = memoriesData?.memories || [];
  const totalPages = memoriesData?.pages || 1;

  const toggleSelect = (id: string) => {
    setSelectedMemories((prev) =>
      prev.includes(id) ? prev.filter((m) => m !== id) : [...prev, id]
    );
  };

  const selectAll = () => {
    if (selectedMemories.length === memories.length) {
      setSelectedMemories([]);
    } else {
      setSelectedMemories(memories.map((m) => m.id));
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteMemory.mutateAsync(id);
      toast.success("Memory deleted");
      setSelectedMemories((prev) => prev.filter((m) => m !== id));
    } catch {
      toast.error("Failed to delete memory");
    }
  };

  const handleBulkDelete = async () => {
    try {
      await Promise.all(selectedMemories.map((id) => deleteMemory.mutateAsync(id)));
      toast.success(selectedMemories.length + " memories deleted");
      setSelectedMemories([]);
    } catch {
      toast.error("Failed to delete some memories");
    }
  };

  const handleCopyId = (id: string) => {
    navigator.clipboard.writeText(id);
    toast.success("Memory ID copied");
  };

  const handleMemoryHover = (id: string) => {
    prefetchMemory(id);
  };

  if (error) {
    return (
      <TooltipProvider>
        <div className="space-y-4">
          <ErrorFallback
            error={error}
            title="Failed to load memories"
            description="Unable to fetch your memories. Please try again."
            onRetry={() => refetch()}
          />
        </div>
      </TooltipProvider>
    );
  }

  return (
    <TooltipProvider>
      <div className="space-y-3">
        <div className="flex items-center gap-2 flex-wrap">
          <div className="relative flex-1 min-w-[200px] max-w-sm">
            <Search className="absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
            <Tooltip>
              <TooltipTrigger asChild>
                <Input
                  placeholder="Search memories..."
                  className="h-8 pl-8 text-sm"
                  value={filters.search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </TooltipTrigger>
              <TooltipContent side="bottom" className="max-w-xs">
                <p className="text-xs">{TOOLTIPS.search}</p>
              </TooltipContent>
            </Tooltip>
          </div>

          <div className="flex items-center border rounded-md overflow-hidden">
            {[
              { key: "all", label: "All", tooltip: TOOLTIPS.typeAll },
              { key: "image", label: "Images", Icon: ImageIcon, tooltip: TOOLTIPS.typeImage },
              { key: "video", label: "Videos", Icon: Video, tooltip: TOOLTIPS.typeVideo },
            ].map((type) => (
              <Tooltip key={type.key}>
                <TooltipTrigger asChild>
                  <button
                    onClick={() => setTypes(type.key === "all" ? [] : [type.key])}
                    className={cn(
                      "flex items-center gap-1 px-2.5 py-1.5 text-xs transition-colors border-r last:border-r-0",
                      (type.key === "all" && filters.types.length === 0) || filters.types.includes(type.key)
                        ? "bg-primary text-primary-foreground"
                        : "hover:bg-muted"
                    )}
                  >
                    {type.Icon && <type.Icon className="h-3 w-3" />}
                    <span className="hidden sm:inline">{type.label}</span>
                  </button>
                </TooltipTrigger>
                <TooltipContent>
                  <p className="text-xs">{type.tooltip}</p>
                </TooltipContent>
              </Tooltip>
            ))}
          </div>

          <Tooltip>
            <TooltipTrigger asChild>
              <button
                onClick={() => setShowFilters(!showFilters)}
                className={cn(
                  "flex items-center gap-1.5 h-8 px-2.5 rounded-md border text-xs transition-colors",
                  showFilters ? "bg-accent" : "hover:bg-muted"
                )}
              >
                <Filter className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Advanced</span>
              </button>
            </TooltipTrigger>
            <TooltipContent>
              <p className="text-xs">{TOOLTIPS.filters}</p>
            </TooltipContent>
          </Tooltip>

          <div className="h-5 w-px bg-border hidden sm:block" />

          <div className="flex items-center border rounded-md overflow-hidden">
            <Tooltip>
              <TooltipTrigger asChild>
                <button
                  onClick={() => setViewMode("grid")}
                  className={cn(
                    "flex h-8 w-8 items-center justify-center transition-colors",
                    viewMode === "grid" ? "bg-primary text-primary-foreground" : "hover:bg-muted"
                  )}
                >
                  <Grid className="h-3.5 w-3.5" />
                </button>
              </TooltipTrigger>
              <TooltipContent>
                <p className="text-xs">{TOOLTIPS.gridView}</p>
              </TooltipContent>
            </Tooltip>
            <Tooltip>
              <TooltipTrigger asChild>
                <button
                  onClick={() => setViewMode("list")}
                  className={cn(
                    "flex h-8 w-8 items-center justify-center border-l transition-colors",
                    viewMode === "list" ? "bg-primary text-primary-foreground" : "hover:bg-muted"
                  )}
                >
                  <List className="h-3.5 w-3.5" />
                </button>
              </TooltipTrigger>
              <TooltipContent>
                <p className="text-xs">{TOOLTIPS.listView}</p>
              </TooltipContent>
            </Tooltip>
          </div>

          <Tooltip>
            <TooltipTrigger asChild>
              <button
                onClick={() => refetch()}
                className="flex h-8 w-8 items-center justify-center rounded-md border hover:bg-muted transition-colors"
                disabled={isFetching}
              >
                <RefreshCw className={cn("h-3.5 w-3.5", isFetching && "animate-spin")} />
              </button>
            </TooltipTrigger>
            <TooltipContent>
              <p className="text-xs">{TOOLTIPS.refresh}</p>
            </TooltipContent>
          </Tooltip>

          {selectedMemories.length > 0 && (
            <>
              <div className="h-5 w-px bg-border" />
              <Tooltip>
                <TooltipTrigger asChild>
                  <button
                    onClick={handleBulkDelete}
                    className="flex items-center gap-1.5 h-8 px-2.5 rounded-md bg-destructive text-destructive-foreground text-xs hover:bg-destructive/90 transition-colors"
                    disabled={deleteMemory.isPending}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete ({selectedMemories.length})
                  </button>
                </TooltipTrigger>
                <TooltipContent>
                  <p className="text-xs">{TOOLTIPS.bulkDelete}</p>
                </TooltipContent>
              </Tooltip>
            </>
          )}

          <span className="text-xs text-muted-foreground ml-auto">
            {memoriesData?.total.toLocaleString() || 0} memories
          </span>
        </div>

        {showFilters && (
          <Card className="animate-in slide-in-from-top-2 duration-150">
            <CardContent className="p-3">
              <div className="flex items-center justify-between gap-4 flex-wrap">
                <div className="flex flex-wrap gap-3">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-medium text-muted-foreground flex items-center gap-1">
                      <Network className="h-3 w-3" />
                      Processing:
                    </span>
                    <div className="flex gap-1">
                      {["Scene Graph", "Attention", "Pending"].map((status) => (
                        <Badge key={status} variant="outline" className="cursor-pointer hover:bg-muted text-xs py-0.5">
                          {status}
                        </Badge>
                      ))}
                    </div>
                  </div>
                </div>
                <button onClick={reset} className="text-xs text-muted-foreground hover:text-foreground transition-colors">
                  Reset
                </button>
              </div>
            </CardContent>
          </Card>
        )}

        {isLoading ? (
          <div className={viewMode === "grid" ? "grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4" : "space-y-2"}>
            {Array.from({ length: 12 }).map((_, i) => (
              <MemorySkeleton key={i} viewMode={viewMode} />
            ))}
          </div>
        ) : memories.length === 0 ? (
          <EmptyState
            icon={<Brain className="h-5 w-5 text-muted-foreground" />}
            title="No memories found"
            description={filters.search ? "No memories match your search." : "Upload images or videos to get started."}
            action={filters.search ? (
              <button onClick={() => setSearch("")} className="text-xs text-primary hover:underline">
                Clear search
              </button>
            ) : undefined}
          />
        ) : viewMode === "grid" ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {memories.map((memory) => (
              <MemoryCard
                key={memory.id}
                memory={memory}
                isSelected={selectedMemories.includes(memory.id)}
                onSelect={() => toggleSelect(memory.id)}
                onHover={() => handleMemoryHover(memory.id)}
                onDelete={() => handleDelete(memory.id)}
                onCopyId={() => handleCopyId(memory.id)}
                onView={() => setSidebarMemoryId(memory.id)}
              />
            ))}
          </div>
        ) : (
          <div className="border rounded-lg overflow-hidden">
            <div className="flex items-center gap-3 px-3 py-2 bg-muted/50 border-b text-xs font-medium text-muted-foreground">
              <Tooltip>
                <TooltipTrigger asChild>
                  <button
                    onClick={selectAll}
                    className={cn(
                      "flex h-4 w-4 items-center justify-center rounded border transition-colors",
                      selectedMemories.length === memories.length && memories.length > 0
                        ? "bg-primary border-primary text-primary-foreground"
                        : "border-muted-foreground/30 hover:border-primary"
                    )}
                  >
                    {selectedMemories.length === memories.length && memories.length > 0 && (
                      <svg className="h-2.5 w-2.5" viewBox="0 0 12 12" fill="none">
                        <path d="M2 6l3 3 5-6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                      </svg>
                    )}
                  </button>
                </TooltipTrigger>
                <TooltipContent>
                  <p className="text-xs">{TOOLTIPS.selectAll}</p>
                </TooltipContent>
              </Tooltip>
              <span className="w-16">Preview</span>
              <span className="flex-1">Content</span>
              <span className="w-20 text-center">Type</span>
              <span className="w-24 flex items-center gap-1">
                Status
                <Tooltip>
                  <TooltipTrigger>
                    <HelpCircle className="h-3 w-3" />
                  </TooltipTrigger>
                  <TooltipContent>
                    <p className="text-xs">{TOOLTIPS.memorySceneGraph}</p>
                  </TooltipContent>
                </Tooltip>
              </span>
              <span className="w-28 text-right">Created</span>
              <span className="w-24 text-right">Actions</span>
            </div>
            <div className="divide-y">
              {memories.map((memory) => (
                <MemoryListItem
                  key={memory.id}
                  memory={memory}
                  isSelected={selectedMemories.includes(memory.id)}
                  onSelect={() => toggleSelect(memory.id)}
                  onDelete={() => handleDelete(memory.id)}
                  onCopyId={() => handleCopyId(memory.id)}
                  onView={() => setSidebarMemoryId(memory.id)}
                />
              ))}
            </div>
          </div>
        )}

        {totalPages > 1 && (
          <div className="flex items-center justify-between pt-2">
            <span className="text-xs text-muted-foreground">
              Page {page} of {totalPages}
            </span>
            <div className="flex items-center gap-1">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page === 1}
                className="flex h-7 w-7 items-center justify-center rounded border text-sm disabled:opacity-50 hover:bg-muted transition-colors"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              {Array.from({ length: Math.min(5, totalPages) }).map((_, i) => {
                const pageNum = i + 1;
                return (
                  <button
                    key={pageNum}
                    onClick={() => setPage(pageNum)}
                    className={cn(
                      "flex h-7 w-7 items-center justify-center rounded border text-xs transition-colors",
                      page === pageNum ? "bg-primary text-primary-foreground border-primary" : "hover:bg-muted"
                    )}
                  >
                    {pageNum}
                  </button>
                );
              })}
              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
                className="flex h-7 w-7 items-center justify-center rounded border text-sm disabled:opacity-50 hover:bg-muted transition-colors"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Memory Detail Sidebar */}
      <MemoryDetailSidebar
        memoryId={sidebarMemoryId}
        isOpen={!!sidebarMemoryId}
        onClose={() => setSidebarMemoryId(null)}
      />
    </TooltipProvider>
  );
}

function MemoryCard({
  memory,
  isSelected,
  onSelect,
  onHover,
  onDelete,
  onCopyId,
  onView,
}: {
  memory: Memory;
  isSelected: boolean;
  onSelect: () => void;
  onHover?: () => void;
  onDelete?: () => void;
  onCopyId?: () => void;
  onView?: () => void;
}) {
  const [showActions, setShowActions] = React.useState(false);

  return (
    <div
      className={cn(
        "group relative overflow-hidden rounded-lg border bg-card transition-all hover:shadow-md",
        isSelected && "ring-2 ring-primary"
      )}
      onMouseEnter={() => { setShowActions(true); onHover?.(); }}
      onMouseLeave={() => setShowActions(false)}
    >
      <div className="relative aspect-[4/3] overflow-hidden bg-muted">
        {memory.thumbnailUrl ? (
          <Image
            src={memory.thumbnailUrl}
            alt={memory.tags?.join(", ") || "Memory"}
            fill
            sizes="(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 25vw"
            className="object-cover transition-transform group-hover:scale-105"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center">
            <ImageIcon className="h-8 w-8 text-muted-foreground/30" />
          </div>
        )}

        <Badge variant="secondary" className="absolute left-1.5 top-1.5 gap-1 text-[10px] bg-background/80 backdrop-blur-sm">
          {memory.type === "video" ? <Video className="h-2.5 w-2.5" /> : <ImageIcon className="h-2.5 w-2.5" />}
          {memory.type}
        </Badge>

        <button
          onClick={(e) => { e.stopPropagation(); onSelect(); }}
          className={cn(
            "absolute right-1.5 top-1.5 flex h-4 w-4 items-center justify-center rounded border-2 transition-all",
            isSelected
              ? "border-primary bg-primary text-primary-foreground"
              : "border-white/60 bg-black/30 opacity-0 group-hover:opacity-100"
          )}
        >
          {isSelected && (
            <svg className="h-2.5 w-2.5" viewBox="0 0 12 12" fill="none">
              <path d="M2 6l3 3 5-6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          )}
        </button>

        {showActions && (
          <div className="absolute inset-0 flex items-center justify-center gap-1.5 bg-black/40 animate-in fade-in duration-150">
            <Tooltip>
              <TooltipTrigger asChild>
                <button onClick={onView} className="flex h-8 w-8 items-center justify-center rounded-full bg-white/90 text-foreground hover:bg-white">
                  <Eye className="h-3.5 w-3.5" />
                </button>
              </TooltipTrigger>
              <TooltipContent><p className="text-xs">{TOOLTIPS.viewMemory}</p></TooltipContent>
            </Tooltip>
            <Tooltip>
              <TooltipTrigger asChild>
                <button onClick={onCopyId} className="flex h-8 w-8 items-center justify-center rounded-full bg-white/90 text-foreground hover:bg-white">
                  <Copy className="h-3.5 w-3.5" />
                </button>
              </TooltipTrigger>
              <TooltipContent><p className="text-xs">{TOOLTIPS.copyId}</p></TooltipContent>
            </Tooltip>
            <Tooltip>
              <TooltipTrigger asChild>
                <button onClick={onDelete} className="flex h-8 w-8 items-center justify-center rounded-full bg-white/90 text-destructive hover:bg-white">
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </TooltipTrigger>
              <TooltipContent><p className="text-xs">{TOOLTIPS.deleteMemory}</p></TooltipContent>
            </Tooltip>
          </div>
        )}
      </div>

      <div className="p-2">
        <div className="flex flex-wrap gap-1">
          {memory.tags.slice(0, 3).map((tag) => (
            <Badge key={tag} variant="secondary" className="text-[9px] py-0">
              {tag}
            </Badge>
          ))}
          {memory.tags.length > 3 && (
            <Badge variant="outline" className="text-[9px] py-0">
              +{memory.tags.length - 3}
            </Badge>
          )}
        </div>
        <p className="mt-1.5 text-[10px] text-muted-foreground truncate">
          {formatRelativeTime(memory.timestamp)}
        </p>
      </div>
    </div>
  );
}

function MemoryListItem({
  memory,
  isSelected,
  onSelect,
  onDelete,
  onCopyId,
  onView,
}: {
  memory: Memory;
  isSelected: boolean;
  onSelect: () => void;
  onDelete?: () => void;
  onCopyId?: () => void;
  onView?: () => void;
}) {
  return (
    <div className={cn(
      "flex items-center gap-3 px-3 py-2 transition-colors hover:bg-muted/50",
      isSelected && "bg-primary/5"
    )}>
      <button
        onClick={onSelect}
        className={cn(
          "flex h-4 w-4 shrink-0 items-center justify-center rounded border transition-colors",
          isSelected
            ? "bg-primary border-primary text-primary-foreground"
            : "border-muted-foreground/30 hover:border-primary"
        )}
      >
        {isSelected && (
          <svg className="h-2.5 w-2.5" viewBox="0 0 12 12" fill="none">
            <path d="M2 6l3 3 5-6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        )}
      </button>

      <div className="relative h-10 w-16 shrink-0 overflow-hidden rounded bg-muted">
        {memory.thumbnailUrl ? (
          <Image src={memory.thumbnailUrl} alt="Memory" fill sizes="64px" className="object-cover" />
        ) : (
          <div className="flex h-full w-full items-center justify-center">
            <ImageIcon className="h-4 w-4 text-muted-foreground/30" />
          </div>
        )}
        {memory.type === "video" && (
          <div className="absolute inset-0 flex items-center justify-center bg-black/30">
            <Video className="h-3 w-3 text-white" />
          </div>
        )}
      </div>

      <div className="flex-1 min-w-0">
        <div className="flex flex-wrap gap-1">
          {memory.tags.slice(0, 4).map((tag) => (
            <Badge key={tag} variant="secondary" className="text-[10px] py-0">
              {tag}
            </Badge>
          ))}
          {memory.tags.length > 4 && (
            <Badge variant="outline" className="text-[10px] py-0">
              +{memory.tags.length - 4}
            </Badge>
          )}
        </div>
        <Tooltip>
          <TooltipTrigger asChild>
            <p className="mt-0.5 text-[10px] text-muted-foreground truncate font-mono cursor-pointer hover:text-foreground" onClick={onCopyId}>
              {memory.id.slice(0, 8)}...
            </p>
          </TooltipTrigger>
          <TooltipContent><p className="text-xs">{TOOLTIPS.memoryId}</p></TooltipContent>
        </Tooltip>
      </div>

      <div className="w-20 text-center">
        <Badge variant="outline" className="text-[10px] py-0 gap-1">
          {memory.type === "video" ? <Video className="h-2.5 w-2.5" /> : <ImageIcon className="h-2.5 w-2.5" />}
          {memory.type}
        </Badge>
      </div>

      <div className="w-24 flex items-center gap-1">
        <Tooltip>
          <TooltipTrigger asChild>
            <div className={cn(
              "flex h-5 w-5 items-center justify-center rounded",
              memory.metadata?.hasSceneGraph ? "bg-green-500/10 text-green-600" : "bg-muted text-muted-foreground/50"
            )}>
              <Network className="h-3 w-3" />
            </div>
          </TooltipTrigger>
          <TooltipContent><p className="text-xs">{TOOLTIPS.memorySceneGraph}</p></TooltipContent>
        </Tooltip>
        <Tooltip>
          <TooltipTrigger asChild>
            <div className={cn(
              "flex h-5 w-5 items-center justify-center rounded",
              memory.metadata?.hasAttention ? "bg-blue-500/10 text-blue-600" : "bg-muted text-muted-foreground/50"
            )}>
              <Eye className="h-3 w-3" />
            </div>
          </TooltipTrigger>
          <TooltipContent><p className="text-xs">{TOOLTIPS.memoryAttention}</p></TooltipContent>
        </Tooltip>
      </div>

      <Tooltip>
        <TooltipTrigger asChild>
          <span className="w-28 text-right text-[11px] text-muted-foreground cursor-default">
            {formatRelativeTime(memory.timestamp)}
          </span>
        </TooltipTrigger>
        <TooltipContent>
          <p className="text-xs">{new Date(memory.timestamp).toLocaleString()}</p>
        </TooltipContent>
      </Tooltip>

      <div className="w-24 flex items-center justify-end gap-0.5">
        <Tooltip>
          <TooltipTrigger asChild>
            <button onClick={onView} className="flex h-7 w-7 items-center justify-center rounded hover:bg-muted transition-colors">
              <Eye className="h-3.5 w-3.5 text-muted-foreground" />
            </button>
          </TooltipTrigger>
          <TooltipContent><p className="text-xs">{TOOLTIPS.viewMemory}</p></TooltipContent>
        </Tooltip>
        <Tooltip>
          <TooltipTrigger asChild>
            <button onClick={onCopyId} className="flex h-7 w-7 items-center justify-center rounded hover:bg-muted transition-colors">
              <Copy className="h-3.5 w-3.5 text-muted-foreground" />
            </button>
          </TooltipTrigger>
          <TooltipContent><p className="text-xs">{TOOLTIPS.copyId}</p></TooltipContent>
        </Tooltip>
        <Tooltip>
          <TooltipTrigger asChild>
            <button onClick={onDelete} className="flex h-7 w-7 items-center justify-center rounded hover:bg-muted transition-colors">
              <Trash2 className="h-3.5 w-3.5 text-muted-foreground hover:text-destructive" />
            </button>
          </TooltipTrigger>
          <TooltipContent><p className="text-xs">{TOOLTIPS.deleteMemory}</p></TooltipContent>
        </Tooltip>
      </div>
    </div>
  );
}

function MemorySkeleton({ viewMode }: { viewMode: ViewMode }) {
  if (viewMode === "grid") {
    return (
      <div className="overflow-hidden rounded-lg border bg-card">
        <Skeleton className="aspect-[4/3]" />
        <div className="p-2 space-y-1.5">
          <div className="flex gap-1">
            <Skeleton className="h-4 w-10 rounded" />
            <Skeleton className="h-4 w-12 rounded" />
          </div>
          <Skeleton className="h-3 w-16" />
        </div>
      </div>
    );
  }

  return (
    <div className="flex items-center gap-3 px-3 py-2 border-b">
      <Skeleton className="h-4 w-4 rounded" />
      <Skeleton className="h-10 w-16 rounded" />
      <div className="flex-1 space-y-1.5">
        <div className="flex gap-1">
          <Skeleton className="h-4 w-10 rounded" />
          <Skeleton className="h-4 w-12 rounded" />
        </div>
        <Skeleton className="h-3 w-20" />
      </div>
      <Skeleton className="h-5 w-14 rounded" />
      <div className="flex gap-1">
        <Skeleton className="h-5 w-5 rounded" />
        <Skeleton className="h-5 w-5 rounded" />
      </div>
      <Skeleton className="h-4 w-20" />
      <div className="flex gap-0.5">
        <Skeleton className="h-7 w-7 rounded" />
        <Skeleton className="h-7 w-7 rounded" />
        <Skeleton className="h-7 w-7 rounded" />
      </div>
    </div>
  );
}
