"use client";

import * as React from "react";
import { X, Clock, User, Database, ThumbsUp, ThumbsDown, History, ExternalLink, Copy, Loader2, Brain } from "lucide-react";
import { cn, formatRelativeTime } from "@/lib/utils";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { toast } from "@/components/ui/toaster";
import { useMemoryDetailed, useMemoryVersions, useSubmitMemoryFeedback } from "@/lib/hooks";

interface MemoryDetailSidebarProps {
    memoryId: string | null;
    isOpen: boolean;
    onClose: () => void;
}

// Demo data fallback when backend isn't available
const generateDemoMemory = (id: string) => ({
    id,
    content: "A workspace with multiple monitors displaying code editors and terminal windows.",
    user_id: "user_demo",
    tenant_id: "default",
    created_at: new Date(Date.now() - 3600000).toISOString(),
    updated_at: new Date().toISOString(),
    access_count: 12,
    version: 1,
    has_scene_graph: true,
    has_attention_map: false,
    objects: [
        { id: "obj_1", label: "monitor", confidence: 0.95 },
        { id: "obj_2", label: "keyboard", confidence: 0.89 },
    ],
    metadata: { scene: "office", lighting: "ambient" },
    source: { type: "sdk", app: "python-sdk", version: "1.0.0" },
    feedback: null,
});

// Version type
interface MemoryVersionItem {
    version: number;
    change_type: string;
    changed_by?: string;
    diff_summary?: string;
    created_at: string;
}

export function MemoryDetailSidebar({ memoryId, isOpen, onClose }: MemoryDetailSidebarProps) {
    const [feedbackComment, setFeedbackComment] = React.useState("");

    const { data: apiMemory, isLoading: memoryLoading, error } = useMemoryDetailed(memoryId || "");
    const { data: versions, isLoading: versionsLoading } = useMemoryVersions(memoryId || "");
    const submitFeedback = useSubmitMemoryFeedback();

    // Use demo data if API fails (for demo memories with fake IDs)
    const memory = apiMemory || (error && memoryId ? generateDemoMemory(memoryId) : null);

    const handleCopyId = () => {
        if (memoryId) {
            navigator.clipboard.writeText(memoryId);
            toast.success("Memory ID copied");
        }
    };

    const handleFeedback = async (rating: number, type?: string) => {
        if (!memoryId) return;
        try {
            await submitFeedback.mutateAsync({
                memoryId,
                rating,
                feedbackType: type,
                comment: feedbackComment || undefined,
            });
            toast.success(rating > 0 ? "Positive feedback recorded" : "Feedback recorded");
            setFeedbackComment("");
        } catch {
            toast.error("Failed to submit feedback");
        }
    };

    if (!isOpen) return null;

    return (
        <div
            className={cn(
                "fixed inset-y-0 right-0 z-50 w-full max-w-sm bg-background border-l shadow-lg",
                "transform transition-transform duration-200 ease-out"
            )}
        >
            {/* Sleek Header */}
            <div className="flex items-center justify-between px-4 py-3 border-b bg-muted/30">
                <div className="flex items-center gap-2">
                    <Brain className="h-4 w-4 text-primary" />
                    <span className="text-sm font-medium">Memory</span>
                    {memory && (
                        <Badge variant="secondary" className="text-[10px] h-5">
                            v{memory.version || 1}
                        </Badge>
                    )}
                </div>
                <Button variant="ghost" size="icon" className="h-7 w-7" onClick={onClose}>
                    <X className="h-4 w-4" />
                </Button>
            </div>

            {memoryLoading ? (
                <div className="flex items-center justify-center h-64">
                    <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
                </div>
            ) : memory ? (
                <Tabs defaultValue="details" className="h-[calc(100vh-49px)]">
                    <TabsList className="w-full justify-start px-3 pt-2 bg-transparent h-9">
                        <TabsTrigger value="details" className="text-xs h-7">Details</TabsTrigger>
                        <TabsTrigger value="graph" className="text-xs h-7">Graph</TabsTrigger>
                        <TabsTrigger value="source" className="text-xs h-7">History</TabsTrigger>
                        <TabsTrigger value="feedback" className="text-xs h-7">Feedback</TabsTrigger>
                    </TabsList>

                    {/* Details Tab */}
                    <TabsContent value="details" className="p-4 space-y-4 overflow-y-auto h-[calc(100%-48px)]">
                        {/* ID */}
                        <div className="space-y-1">
                            <label className="text-xs font-medium text-muted-foreground">Memory ID</label>
                            <div className="flex items-center gap-2">
                                <code className="flex-1 text-xs bg-muted p-2 rounded font-mono truncate">
                                    {memory.id}
                                </code>
                                <Button variant="ghost" size="icon" className="h-8 w-8" onClick={handleCopyId}>
                                    <Copy className="h-3.5 w-3.5" />
                                </Button>
                            </div>
                        </div>

                        {/* Content */}
                        {memory.content && (
                            <div className="space-y-1">
                                <label className="text-xs font-medium text-muted-foreground">Content</label>
                                <p className="text-sm bg-muted p-3 rounded">{memory.content}</p>
                            </div>
                        )}

                        {/* Timestamps */}
                        <div className="grid grid-cols-2 gap-3">
                            <div className="space-y-1">
                                <label className="text-xs font-medium text-muted-foreground flex items-center gap-1">
                                    <Clock className="h-3 w-3" /> Created
                                </label>
                                <p className="text-sm">{memory.created_at ? formatRelativeTime(memory.created_at) : "—"}</p>
                            </div>
                            <div className="space-y-1">
                                <label className="text-xs font-medium text-muted-foreground flex items-center gap-1">
                                    <Clock className="h-3 w-3" /> Updated
                                </label>
                                <p className="text-sm">{memory.updated_at ? formatRelativeTime(memory.updated_at) : "—"}</p>
                            </div>
                        </div>

                        {/* User Info */}
                        <div className="grid grid-cols-2 gap-3">
                            <div className="space-y-1">
                                <label className="text-xs font-medium text-muted-foreground flex items-center gap-1">
                                    <User className="h-3 w-3" /> User
                                </label>
                                <p className="text-sm font-mono">{memory.user_id || "—"}</p>
                            </div>
                            <div className="space-y-1">
                                <label className="text-xs font-medium text-muted-foreground flex items-center gap-1">
                                    <Database className="h-3 w-3" /> Tenant
                                </label>
                                <p className="text-sm font-mono">{memory.tenant_id || "—"}</p>
                            </div>
                        </div>

                        {/* Stats */}
                        <div className="flex items-center gap-4 py-2">
                            <div className="text-center">
                                <p className="text-lg font-semibold">{memory.access_count || 0}</p>
                                <p className="text-xs text-muted-foreground">Accesses</p>
                            </div>
                            {memory.objects && (
                                <div className="text-center">
                                    <p className="text-lg font-semibold">{memory.objects.length}</p>
                                    <p className="text-xs text-muted-foreground">Objects</p>
                                </div>
                            )}
                        </div>

                        {/* VLM Features */}
                        <div className="space-y-2">
                            <label className="text-xs font-medium text-muted-foreground">VLM Features</label>
                            <div className="flex flex-wrap gap-2">
                                <Badge variant={memory.has_scene_graph ? "default" : "outline"}>
                                    Scene Graph {memory.has_scene_graph ? "✓" : "—"}
                                </Badge>
                                <Badge variant={memory.has_attention_map ? "default" : "outline"}>
                                    Attention Map {memory.has_attention_map ? "✓" : "—"}
                                </Badge>
                            </div>
                        </div>

                        {/* Metadata JSON */}
                        {memory.metadata && Object.keys(memory.metadata).length > 0 && (
                            <div className="space-y-1">
                                <label className="text-xs font-medium text-muted-foreground">Metadata</label>
                                <pre className="text-xs bg-muted p-3 rounded overflow-x-auto font-mono max-h-48">
                                    {JSON.stringify(memory.metadata, null, 2)}
                                </pre>
                            </div>
                        )}
                    </TabsContent>

                    {/* Scene Graph Tab */}
                    <TabsContent value="graph" className="p-4 space-y-4 overflow-y-auto h-[calc(100%-48px)]">
                        <div className="space-y-3">
                            <div className="flex items-center justify-between">
                                <label className="text-xs font-medium text-muted-foreground">Objects Detected</label>
                                <Badge variant="secondary" className="text-[10px]">
                                    {memory.objects?.length || 0} nodes
                                </Badge>
                            </div>

                            {/* Object List as Graph Nodes */}
                            {memory.objects && memory.objects.length > 0 ? (
                                <div className="space-y-2">
                                    {memory.objects.map((obj: { id: string; label: string; confidence?: number; bbox?: number[] }, i: number) => (
                                        <div key={obj.id} className="flex items-center gap-3 p-2 bg-muted/50 rounded border-l-2 border-primary/50">
                                            <div className="flex-shrink-0 w-8 h-8 rounded-full bg-primary/20 flex items-center justify-center">
                                                <span className="text-xs font-medium">{i + 1}</span>
                                            </div>
                                            <div className="flex-1 min-w-0">
                                                <p className="text-sm font-medium capitalize">{obj.label}</p>
                                                {obj.confidence && (
                                                    <div className="flex items-center gap-2 mt-1">
                                                        <div className="flex-1 h-1 bg-muted rounded-full overflow-hidden">
                                                            <div
                                                                className="h-full bg-primary rounded-full"
                                                                style={{ width: `${obj.confidence * 100}%` }}
                                                            />
                                                        </div>
                                                        <span className="text-[10px] text-muted-foreground">
                                                            {(obj.confidence * 100).toFixed(0)}%
                                                        </span>
                                                    </div>
                                                )}
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            ) : (
                                <div className="flex flex-col items-center justify-center py-8 text-center">
                                    <div className="w-12 h-12 rounded-full bg-muted flex items-center justify-center mb-3">
                                        <Brain className="h-6 w-6 text-muted-foreground" />
                                    </div>
                                    <p className="text-sm text-muted-foreground">No objects detected</p>
                                    <p className="text-xs text-muted-foreground mt-1">Scene graph data unavailable</p>
                                </div>
                            )}

                            {/* Scene Graph Status */}
                            <div className="pt-3 border-t">
                                <div className="flex items-center gap-2">
                                    <div className={cn(
                                        "w-2 h-2 rounded-full",
                                        memory.has_scene_graph ? "bg-green-500" : "bg-muted-foreground"
                                    )} />
                                    <span className="text-xs text-muted-foreground">
                                        {memory.has_scene_graph ? "Scene graph generated" : "Scene graph pending"}
                                    </span>
                                </div>
                            </div>
                        </div>
                    </TabsContent>

                    {/* Source & Updates Tab */}
                    <TabsContent value="source" className="p-4 space-y-4 overflow-y-auto h-[calc(100%-48px)]">
                        {/* Source Info */}
                        {memory.source && (
                            <div className="space-y-3 pb-4 border-b">
                                <label className="text-xs font-medium text-muted-foreground flex items-center gap-1">
                                    <ExternalLink className="h-3 w-3" /> Source
                                </label>
                                <div className="grid grid-cols-2 gap-2 text-sm">
                                    <div>
                                        <span className="text-muted-foreground">Type:</span>{" "}
                                        <Badge variant="outline">{memory.source.type}</Badge>
                                    </div>
                                    {memory.source.app && (
                                        <div>
                                            <span className="text-muted-foreground">App:</span> {memory.source.app}
                                        </div>
                                    )}
                                    {memory.source.version && (
                                        <div>
                                            <span className="text-muted-foreground">Version:</span> {memory.source.version}
                                        </div>
                                    )}
                                </div>
                            </div>
                        )}

                        {/* Changelog */}
                        <div className="space-y-3">
                            <label className="text-xs font-medium text-muted-foreground flex items-center gap-1">
                                <History className="h-3 w-3" /> Changelog
                            </label>
                            {versionsLoading ? (
                                <div className="flex items-center gap-2 text-sm text-muted-foreground">
                                    <Loader2 className="h-4 w-4 animate-spin" /> Loading...
                                </div>
                            ) : versions?.versions && versions.versions.length > 0 ? (
                                <div className="space-y-2">
                                    {versions.versions.map((v: MemoryVersionItem) => (
                                        <div key={v.version} className="flex items-start gap-3 p-2 bg-muted/50 rounded">
                                            <div className="flex-shrink-0 w-6 h-6 rounded-full bg-primary/10 flex items-center justify-center">
                                                <span className="text-xs font-medium">v{v.version}</span>
                                            </div>
                                            <div className="flex-1 min-w-0">
                                                <div className="flex items-center gap-2">
                                                    <Badge variant="outline" className="text-[10px]">{v.change_type}</Badge>
                                                    {v.changed_by && (
                                                        <span className="text-xs text-muted-foreground">by {v.changed_by}</span>
                                                    )}
                                                </div>
                                                {v.diff_summary && (
                                                    <p className="text-xs text-muted-foreground mt-1">{v.diff_summary}</p>
                                                )}
                                                <p className="text-[10px] text-muted-foreground mt-1">
                                                    {formatRelativeTime(v.created_at)}
                                                </p>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            ) : (
                                <p className="text-sm text-muted-foreground">No version history</p>
                            )}
                        </div>
                    </TabsContent>

                    {/* Feedback Tab */}
                    <TabsContent value="feedback" className="p-4 space-y-4 overflow-y-auto h-[calc(100%-48px)]">
                        {/* Current Feedback */}
                        {memory.feedback && (
                            <div className="p-3 bg-muted rounded space-y-2">
                                <div className="flex items-center gap-2">
                                    <span className="text-sm font-medium">Current Rating:</span>
                                    <Badge variant={memory.feedback.rating > 0 ? "default" : memory.feedback.rating < 0 ? "destructive" : "outline"}>
                                        {memory.feedback.rating > 0 ? "👍 Positive" : memory.feedback.rating < 0 ? "👎 Negative" : "Neutral"}
                                    </Badge>
                                </div>
                                {memory.feedback.type && (
                                    <p className="text-xs text-muted-foreground">Type: {memory.feedback.type}</p>
                                )}
                                {memory.feedback.comment && (
                                    <p className="text-sm">{memory.feedback.comment}</p>
                                )}
                            </div>
                        )}

                        {/* Submit Feedback */}
                        <div className="space-y-3">
                            <label className="text-xs font-medium text-muted-foreground">Rate this memory</label>
                            <div className="flex items-center gap-2">
                                <Button
                                    variant="outline"
                                    size="sm"
                                    className="gap-2"
                                    onClick={() => handleFeedback(1)}
                                    disabled={submitFeedback.isPending}
                                >
                                    <ThumbsUp className="h-4 w-4" /> Good
                                </Button>
                                <Button
                                    variant="outline"
                                    size="sm"
                                    className="gap-2"
                                    onClick={() => handleFeedback(-1)}
                                    disabled={submitFeedback.isPending}
                                >
                                    <ThumbsDown className="h-4 w-4" /> Bad
                                </Button>
                            </div>
                        </div>

                        {/* Quick Feedback Types */}
                        <div className="space-y-2">
                            <label className="text-xs font-medium text-muted-foreground">Report an issue</label>
                            <div className="flex flex-wrap gap-2">
                                {["no_strong_match", "wrong_extraction", "missing_context", "conflicting_memories"].map((type) => (
                                    <Button
                                        key={type}
                                        variant="outline"
                                        size="sm"
                                        className="text-xs"
                                        onClick={() => handleFeedback(-1, type)}
                                        disabled={submitFeedback.isPending}
                                    >
                                        {type.replace(/_/g, " ")}
                                    </Button>
                                ))}
                            </div>
                        </div>

                        {/* Comment */}
                        <div className="space-y-2">
                            <label className="text-xs font-medium text-muted-foreground">Additional comment</label>
                            <Textarea
                                placeholder="Tell us more..."
                                value={feedbackComment}
                                onChange={(e) => setFeedbackComment(e.target.value)}
                                className="h-20 text-sm"
                            />
                        </div>
                    </TabsContent>
                </Tabs>
            ) : (
                <div className="flex items-center justify-center h-64">
                    <p className="text-muted-foreground">Memory not found</p>
                </div>
            )}
        </div>
    );
}
