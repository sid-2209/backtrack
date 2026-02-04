"use client";

import * as React from "react";
import { useState, useEffect, useCallback } from "react";
import Image from "next/image";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import {
  Loader2,
  Save,
  Trash2,
  ImageIcon,
  FileText,
  Network,
  Clock,
  Hash,
  Maximize2,
  Copy,
  Check,
  Download,
  AlertCircle,
  Info,
  Layers,
  Box,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { playgroundAPI, MemoryResult } from "@/lib/playground-api";

// ============================================================================
// Types
// ============================================================================

interface MemoryDetailModalProps {
  isOpen: boolean;
  onClose: () => void;
  memoryId: string | null;
  onDelete?: (memoryId: string) => void;
  onUpdate?: (memoryId: string, updates: { content?: string; metadata?: Record<string, unknown> }) => void;
}

interface MemoryMetadata {
  dimensions?: { width: number; height: number };
  format?: string;
  size_bytes?: number;
  hash?: string;
  mime_type?: string;
  vlm_description?: string;
  source_filename?: string;
  ingested_at?: string;
  total_objects?: number;
  primary_objects?: string[];
  [key: string]: unknown;
}

// ============================================================================
// Helper Functions
// ============================================================================

function formatBytes(bytes: number): string {
  if (bytes === 0) return "0 B";
  const k = 1024;
  const sizes = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
}

function formatDate(date: string | Date | undefined): string {
  if (!date) return "Unknown";
  const d = new Date(date);
  return d.toLocaleDateString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function getMemoryTypeBadgeColor(type: string): string {
  switch (type) {
    case "visual":
      return "bg-blue-500/10 text-blue-500 border-blue-500/20";
    case "spatial":
      return "bg-emerald-500/10 text-emerald-500 border-emerald-500/20";
    case "semantic":
      return "bg-purple-500/10 text-purple-500 border-purple-500/20";
    case "temporal":
      return "bg-amber-500/10 text-amber-500 border-amber-500/20";
    default:
      return "bg-muted text-muted-foreground";
  }
}

// ============================================================================
// Sub-Components
// ============================================================================

function MetadataItem({
  icon: Icon,
  label,
  value,
  copyable = false,
  className,
}: {
  icon: React.ElementType;
  label: string;
  value: string | number | undefined;
  copyable?: boolean;
  className?: string;
}) {
  const [copied, setCopied] = useState(false);

  const handleCopy = useCallback(() => {
    if (value) {
      navigator.clipboard.writeText(String(value));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  }, [value]);

  if (!value) return null;

  return (
    <div className={cn("flex items-start gap-2 text-sm", className)}>
      <Icon className="h-4 w-4 text-muted-foreground mt-0.5 flex-shrink-0" />
      <div className="flex-1 min-w-0">
        <span className="text-muted-foreground">{label}:</span>{" "}
        <span className="font-medium break-all">{String(value)}</span>
      </div>
      {copyable && (
        <button
          onClick={handleCopy}
          className="p-1 hover:bg-accent rounded transition-colors flex-shrink-0"
          title="Copy to clipboard"
        >
          {copied ? (
            <Check className="h-3 w-3 text-green-500" />
          ) : (
            <Copy className="h-3 w-3 text-muted-foreground" />
          )}
        </button>
      )}
    </div>
  );
}

function SceneGraphViewer({ sceneGraph }: { sceneGraph: MemoryResult["scene_graph"] }) {
  if (!sceneGraph || !sceneGraph.nodes || sceneGraph.nodes.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-8 text-muted-foreground">
        <Network className="h-8 w-8 mb-2 opacity-50" />
        <p className="text-sm">No scene graph available</p>
        <p className="text-xs opacity-60">Scene graph will be generated on ingestion</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Summary */}
      <div className="flex items-center gap-4 p-3 bg-muted/50 rounded-lg">
        <div className="flex items-center gap-2">
          <Box className="h-4 w-4 text-blue-500" />
          <span className="text-sm font-medium">{sceneGraph.nodes.length} Objects</span>
        </div>
        <div className="flex items-center gap-2">
          <Network className="h-4 w-4 text-emerald-500" />
          <span className="text-sm font-medium">{sceneGraph.edges?.length || 0} Relationships</span>
        </div>
      </div>

      {/* Nodes */}
      <div>
        <h4 className="text-sm font-medium mb-2 flex items-center gap-2">
          <Box className="h-4 w-4" />
          Detected Objects
        </h4>
        <div className="flex flex-wrap gap-1.5">
          {sceneGraph.nodes.map((node) => (
            <Badge
              key={node.id}
              variant="outline"
              className="text-xs"
            >
              {node.label}
              {node.confidence && (
                <span className="ml-1 opacity-60">
                  {Math.round(node.confidence * 100)}%
                </span>
              )}
            </Badge>
          ))}
        </div>
      </div>

      {/* Relationships */}
      {sceneGraph.edges && sceneGraph.edges.length > 0 && (
        <div>
          <h4 className="text-sm font-medium mb-2 flex items-center gap-2">
            <Network className="h-4 w-4" />
            Spatial Relationships
          </h4>
          <div className="space-y-1">
            {sceneGraph.edges.slice(0, 10).map((edge, idx) => (
              <div
                key={idx}
                className="text-xs p-2 bg-muted/30 rounded flex items-center gap-2"
              >
                <span className="font-medium">
                  {sceneGraph.nodes.find((n) => n.id === edge.source)?.label || edge.source}
                </span>
                <span className="text-muted-foreground px-2 py-0.5 bg-background rounded">
                  {edge.relation}
                </span>
                <span className="font-medium">
                  {sceneGraph.nodes.find((n) => n.id === edge.target)?.label || edge.target}
                </span>
              </div>
            ))}
            {sceneGraph.edges.length > 10 && (
              <p className="text-xs text-muted-foreground text-center pt-2">
                +{sceneGraph.edges.length - 10} more relationships
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

// ============================================================================
// Main Component
// ============================================================================

export function MemoryDetailModal({
  isOpen,
  onClose,
  memoryId,
  onDelete,
  onUpdate,
}: MemoryDetailModalProps) {
  // State
  const [memory, setMemory] = useState<MemoryResult | null>(null);
  const [imageBase64, setImageBase64] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isUpdating, setIsUpdating] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState("details");
  const [isEditing, setIsEditing] = useState(false);
  const [editedContent, setEditedContent] = useState("");
  const [showFullImage, setShowFullImage] = useState(false);

  // Fetch memory data
  useEffect(() => {
    if (!isOpen || !memoryId) {
      setMemory(null);
      setImageBase64(null);
      setError(null);
      setIsEditing(false);
      return;
    }

    const fetchMemory = async () => {
      setIsLoading(true);
      setError(null);

      try {
        const [memoryData, imageData] = await Promise.all([
          playgroundAPI.getMemory(memoryId),
          playgroundAPI.getMemoryImageBase64(memoryId, "768", "jpeg").catch(() => null),
        ]);

        setMemory(memoryData);
        setEditedContent(memoryData.content || "");

        if (imageData?.base64 && imageData?.content_type) {
          setImageBase64(`data:${imageData.content_type};base64,${imageData.base64}`);
        }
      } catch (err) {
        console.error("Failed to fetch memory:", err);
        setError("Failed to load memory details");
      } finally {
        setIsLoading(false);
      }
    };

    fetchMemory();
  }, [isOpen, memoryId]);

  // Handle save
  const handleSave = async () => {
    if (!memoryId || !memory) return;

    setIsUpdating(true);
    try {
      const updates = { content: editedContent };
      await playgroundAPI.updateMemory(memoryId, updates);
      setMemory({ ...memory, content: editedContent });
      setIsEditing(false);
      onUpdate?.(memoryId, updates);
    } catch (err) {
      console.error("Failed to update memory:", err);
      setError("Failed to save changes");
    } finally {
      setIsUpdating(false);
    }
  };

  // Handle delete
  const handleDelete = async () => {
    if (!memoryId) return;

    setIsDeleting(true);
    try {
      await playgroundAPI.deleteMemory(memoryId);
      onDelete?.(memoryId);
      onClose();
    } catch (err) {
      console.error("Failed to delete memory:", err);
      setError("Failed to delete memory");
    } finally {
      setIsDeleting(false);
      setShowDeleteConfirm(false);
    }
  };

  // Handle download
  const handleDownload = async () => {
    if (!memoryId || !imageBase64) return;

    try {
      const link = document.createElement("a");
      link.href = imageBase64;
      link.download = `memory-${memoryId}.jpeg`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } catch (err) {
      console.error("Failed to download image:", err);
    }
  };

  const metadata = (memory?.metadata || {}) as MemoryMetadata;
  const memoryType = metadata.total_objects && metadata.total_objects > 0 ? "visual" : "semantic";

  return (
    <>
      <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
        <DialogContent className="max-w-4xl max-h-[90vh] overflow-hidden flex flex-col">
          <DialogHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <DialogTitle className="text-lg font-semibold">
                  Memory Details
                </DialogTitle>
                <Badge
                  variant="outline"
                  className={cn("text-xs uppercase", getMemoryTypeBadgeColor(memoryType))}
                >
                  {memoryType}
                </Badge>
              </div>
            </div>
            <DialogDescription className="text-xs font-mono text-muted-foreground">
              ID: {memoryId}
            </DialogDescription>
          </DialogHeader>

          {isLoading ? (
            <div className="flex-1 flex items-center justify-center py-12">
              <div className="flex flex-col items-center gap-3">
                <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
                <p className="text-sm text-muted-foreground">Loading memory...</p>
              </div>
            </div>
          ) : error ? (
            <div className="flex-1 flex items-center justify-center py-12">
              <div className="flex flex-col items-center gap-3 text-destructive">
                <AlertCircle className="h-8 w-8" />
                <p className="text-sm">{error}</p>
                <Button variant="outline" size="sm" onClick={onClose}>
                  Close
                </Button>
              </div>
            </div>
          ) : memory ? (
            <div className="flex-1 overflow-hidden flex flex-col gap-4">
              {/* Image Preview */}
              {imageBase64 && (
                <div className="relative group">
                  <div
                    className={cn(
                      "relative bg-muted rounded-lg overflow-hidden transition-all duration-300",
                      showFullImage ? "h-auto max-h-[400px]" : "h-48"
                    )}
                  >
                    <Image
                      src={imageBase64}
                      alt="Memory image"
                      fill
                      className="object-contain"
                      sizes="(max-width: 768px) 100vw, 800px"
                    />
                    {/* Image overlay controls */}
                    <div className="absolute inset-0 bg-gradient-to-t from-black/50 to-transparent opacity-0 group-hover:opacity-100 transition-opacity" />
                    <div className="absolute bottom-2 right-2 flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                      <Button
                        variant="secondary"
                        size="sm"
                        className="h-7 text-xs"
                        onClick={() => setShowFullImage(!showFullImage)}
                      >
                        <Maximize2 className="h-3 w-3 mr-1" />
                        {showFullImage ? "Collapse" : "Expand"}
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        className="h-7 text-xs"
                        onClick={handleDownload}
                      >
                        <Download className="h-3 w-3 mr-1" />
                        Download
                      </Button>
                    </div>
                  </div>
                  {metadata.dimensions && (
                    <div className="absolute top-2 left-2 bg-black/60 text-white text-xs px-2 py-1 rounded">
                      {metadata.dimensions.width} × {metadata.dimensions.height}
                    </div>
                  )}
                </div>
              )}

              {/* Tabs */}
              <Tabs value={activeTab} onValueChange={setActiveTab} className="flex-1 flex flex-col overflow-hidden">
                <TabsList className="grid w-full grid-cols-3">
                  <TabsTrigger value="details" className="text-xs">
                    <FileText className="h-3.5 w-3.5 mr-1.5" />
                    Details
                  </TabsTrigger>
                  <TabsTrigger value="metadata" className="text-xs">
                    <Info className="h-3.5 w-3.5 mr-1.5" />
                    Metadata
                  </TabsTrigger>
                  <TabsTrigger value="scenegraph" className="text-xs">
                    <Network className="h-3.5 w-3.5 mr-1.5" />
                    Scene Graph
                  </TabsTrigger>
                </TabsList>

                <ScrollArea className="flex-1 mt-3">
                  {/* Details Tab */}
                  <TabsContent value="details" className="mt-0 space-y-4">
                    <div className="space-y-3">
                      <div className="flex items-center justify-between">
                        <Label className="text-sm font-medium">VLM Description</Label>
                        <Button
                          variant="ghost"
                          size="sm"
                          className="h-7 text-xs"
                          onClick={() => {
                            if (isEditing) {
                              setEditedContent(memory.content || "");
                            }
                            setIsEditing(!isEditing);
                          }}
                        >
                          {isEditing ? "Cancel" : "Edit"}
                        </Button>
                      </div>

                      {isEditing ? (
                        <Textarea
                          value={editedContent}
                          onChange={(e) => setEditedContent(e.target.value)}
                          placeholder="Enter memory description..."
                          className="min-h-[120px] text-sm"
                        />
                      ) : (
                        <div className="p-3 bg-muted/50 rounded-lg text-sm leading-relaxed">
                          {memory.content || (
                            <span className="text-muted-foreground italic">
                              No description available
                            </span>
                          )}
                        </div>
                      )}
                    </div>

                    {/* Score */}
                    {memory.score !== undefined && (
                      <div className="space-y-1.5">
                        <Label className="text-sm font-medium">Relevance Score</Label>
                        <div className="flex items-center gap-3">
                          <div className="flex-1 h-2 bg-muted rounded-full overflow-hidden">
                            <div
                              className="h-full bg-primary transition-all"
                              style={{ width: `${Math.round(memory.score * 100)}%` }}
                            />
                          </div>
                          <span className="text-sm font-mono">
                            {(memory.score * 100).toFixed(1)}%
                          </span>
                        </div>
                      </div>
                    )}

                    {/* Primary Objects */}
                    {metadata.primary_objects && metadata.primary_objects.length > 0 && (
                      <div className="space-y-2">
                        <Label className="text-sm font-medium">Detected Objects</Label>
                        <div className="flex flex-wrap gap-1.5">
                          {metadata.primary_objects.map((obj, idx) => (
                            <Badge key={idx} variant="secondary" className="text-xs">
                              {obj}
                            </Badge>
                          ))}
                        </div>
                      </div>
                    )}
                  </TabsContent>

                  {/* Metadata Tab */}
                  <TabsContent value="metadata" className="mt-0 space-y-3">
                    <MetadataItem
                      icon={Hash}
                      label="Memory ID"
                      value={memoryId || undefined}
                      copyable
                    />
                    <MetadataItem
                      icon={Clock}
                      label="Created"
                      value={formatDate(memory.created_at || metadata.ingested_at)}
                    />
                    <MetadataItem
                      icon={ImageIcon}
                      label="Format"
                      value={metadata.format || metadata.mime_type}
                    />
                    <MetadataItem
                      icon={Maximize2}
                      label="Dimensions"
                      value={
                        metadata.dimensions
                          ? `${metadata.dimensions.width} × ${metadata.dimensions.height} px`
                          : undefined
                      }
                    />
                    <MetadataItem
                      icon={Layers}
                      label="File Size"
                      value={metadata.size_bytes ? formatBytes(metadata.size_bytes) : undefined}
                    />
                    <MetadataItem
                      icon={Hash}
                      label="Content Hash"
                      value={metadata.hash}
                      copyable
                    />
                    <MetadataItem
                      icon={FileText}
                      label="Source File"
                      value={metadata.source_filename}
                    />
                    <MetadataItem
                      icon={Box}
                      label="Total Objects"
                      value={metadata.total_objects}
                    />
                  </TabsContent>

                  {/* Scene Graph Tab */}
                  <TabsContent value="scenegraph" className="mt-0">
                    <SceneGraphViewer sceneGraph={memory.scene_graph} />
                  </TabsContent>
                </ScrollArea>
              </Tabs>
            </div>
          ) : null}

          {/* Footer Actions */}
          <DialogFooter className="flex items-center justify-between border-t pt-4 mt-2">
            <Button
              variant="destructive"
              size="sm"
              onClick={() => setShowDeleteConfirm(true)}
              disabled={isLoading || isUpdating}
            >
              <Trash2 className="h-4 w-4 mr-1.5" />
              Delete Memory
            </Button>
            <div className="flex items-center gap-2">
              <Button variant="outline" size="sm" onClick={onClose}>
                Close
              </Button>
              {isEditing && (
                <Button
                  size="sm"
                  onClick={handleSave}
                  disabled={isUpdating}
                >
                  {isUpdating ? (
                    <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
                  ) : (
                    <Save className="h-4 w-4 mr-1.5" />
                  )}
                  Save Changes
                </Button>
              )}
            </div>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Delete Confirmation Dialog */}
      <AlertDialog open={showDeleteConfirm} onOpenChange={setShowDeleteConfirm}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete Memory?</AlertDialogTitle>
            <AlertDialogDescription>
              This action cannot be undone. This will permanently delete the memory
              and all associated data including the stored image and scene graph.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={isDeleting}>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleDelete}
              disabled={isDeleting}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {isDeleting ? (
                <>
                  <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
                  Deleting...
                </>
              ) : (
                <>
                  <Trash2 className="h-4 w-4 mr-1.5" />
                  Delete
                </>
              )}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
