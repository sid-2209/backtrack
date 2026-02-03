"use client";

import * as React from "react";
import Image from "next/image";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { formatRelativeTime } from "@/lib/utils";
import { useMemories, useSceneGraph, usePrefetch } from "@/lib/hooks";
import { Alert, AlertDescription } from "@/components/ui/alert";
import {
  ZoomIn,
  ZoomOut,
  Maximize2,
  Download,
  RefreshCw,
  ArrowRight,
  AlertCircle,
  Network,
  ImageIcon,
} from "lucide-react";

export default function SceneGraphsPage() {
  const [selectedMemoryId, setSelectedMemoryId] = React.useState<string | null>(null);
  const [zoom, setZoom] = React.useState(1);
  const [selectedNode, setSelectedNode] = React.useState<string | null>(null);
  const { prefetchSceneGraph } = usePrefetch();

  // Fetch memories list
  const { 
    data: memoriesData, 
    isLoading: memoriesLoading,
    error: memoriesError,
    refetch: refetchMemories,
  } = useMemories({ limit: 8 });

  // Fetch scene graph for selected memory
  const {
    data: sceneGraph,
    isLoading: graphLoading,
    error: graphError,
    refetch: refetchGraph,
  } = useSceneGraph(selectedMemoryId || "");

  // Auto-select first memory when data loads
  React.useEffect(() => {
    if (memoriesData?.memories?.length && !selectedMemoryId) {
      setSelectedMemoryId(memoriesData.memories[0].id);
    }
  }, [memoriesData, selectedMemoryId]);

  const isLoading = memoriesLoading;
  const hasError = memoriesError || graphError;

  // Prefetch scene graph on hover
  const handleMemoryHover = (memoryId: string) => {
    if (memoryId !== selectedMemoryId) {
      prefetchSceneGraph(memoryId);
    }
  };

  const nodeColors: Record<string, string> = {
    entity: "fill-blue-500",
    object: "fill-emerald-500",
    scene: "fill-purple-500",
    attribute: "fill-amber-500",
  };

  const nodeBgColors: Record<string, string> = {
    entity: "bg-blue-500",
    object: "bg-emerald-500",
    scene: "bg-purple-500",
    attribute: "bg-amber-500",
  };

  // Calculate node positions (circular layout)
  const nodesWithPositions = React.useMemo(() => {
    if (!sceneGraph?.nodes) return [];
    const centerX = 300;
    const centerY = 200;
    const radius = 150;
    
    return sceneGraph.nodes.map((node, i) => {
      const angle = (i / sceneGraph.nodes.length) * 2 * Math.PI - Math.PI / 2;
      return {
        ...node,
        x: centerX + Math.cos(angle) * radius,
        y: centerY + Math.sin(angle) * radius,
      };
    });
  }, [sceneGraph?.nodes]);

  return (
    <div className="space-y-6" role="main" aria-label="Scene graphs visualization">
      {/* Page Header */}
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Scene Graphs</h1>
          <p className="text-muted-foreground mt-1">
            Explore visual relationships in your memories
          </p>
        </div>
        {hasError && (
          <button
            onClick={() => {
              refetchMemories();
              if (selectedMemoryId) refetchGraph();
            }}
            className="inline-flex items-center gap-2 rounded-md border px-3 py-1.5 text-sm hover:bg-accent transition-colors"
            aria-label="Retry loading"
          >
            <RefreshCw className="h-4 w-4" />
            Retry
          </button>
        )}
      </div>

      {/* Error Alert */}
      {hasError && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>
            Failed to load scene graph data. Please try again.
          </AlertDescription>
        </Alert>
      )}

      <div className="grid gap-6 lg:grid-cols-4">
        {/* Memory Selector */}
        <Card className="lg:col-span-1">
          <CardHeader className="pb-3">
            <CardTitle className="text-base font-medium">Memories</CardTitle>
            <CardDescription className="text-xs">Select a memory to view its scene graph</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 max-h-[500px] overflow-y-auto scrollbar-subtle">
            {isLoading ? (
              Array.from({ length: 6 }).map((_, i) => (
                <div key={i} className="flex gap-3 p-2">
                  <Skeleton className="h-12 w-16 rounded" />
                  <div className="flex-1 space-y-2">
                    <Skeleton className="h-3 w-20" />
                    <Skeleton className="h-3 w-16" />
                  </div>
                </div>
              ))
            ) : !memoriesData?.memories?.length ? (
              <div className="flex flex-col items-center justify-center py-8 text-center">
                <Network className="h-10 w-10 text-muted-foreground/30" />
                <p className="mt-2 text-sm text-muted-foreground">No memories found</p>
              </div>
            ) : (
              memoriesData.memories.map((memory) => (
                <button
                  key={memory.id}
                  onClick={() => setSelectedMemoryId(memory.id)}
                  onMouseEnter={() => handleMemoryHover(memory.id)}
                  className={`flex w-full items-start gap-3 rounded-lg p-2 text-left transition-colors ${
                    selectedMemoryId === memory.id
                      ? "bg-accent"
                      : "hover:bg-accent/50"
                  }`}
                  aria-pressed={selectedMemoryId === memory.id}
                >
                  {memory.thumbnailUrl ? (
                    <div className="relative h-12 w-16 shrink-0 overflow-hidden rounded">
                      <Image
                        src={memory.thumbnailUrl}
                        alt={memory.tags?.join(", ") || "Memory thumbnail"}
                        fill
                        sizes="64px"
                        className="object-cover"
                      />
                    </div>
                  ) : (
                    <div className="h-12 w-16 rounded bg-muted flex items-center justify-center">
                      <ImageIcon className="h-6 w-6 text-muted-foreground/50" />
                    </div>
                  )}
                  <div className="flex-1 min-w-0">
                    <p className="text-xs text-muted-foreground">
                      {formatRelativeTime(new Date(memory.timestamp))}
                    </p>
                    <p className="text-xs mt-1">
                      {memory.tags?.length || 0} tags
                    </p>
                  </div>
                </button>
              ))
            )}
          </CardContent>
        </Card>

        {/* Graph Visualization */}
        <Card className="lg:col-span-3">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <div>
                <CardTitle className="text-base font-medium">Graph Visualization</CardTitle>
                <CardDescription className="text-xs">
                  Interactive scene graph for the selected memory
                </CardDescription>
              </div>
              <div className="flex items-center gap-1">
                <button
                  onClick={() => setZoom((z) => Math.max(0.5, z - 0.1))}
                  className="flex h-8 w-8 items-center justify-center rounded-md hover:bg-accent transition-colors"
                  title="Zoom out"
                  aria-label="Zoom out"
                >
                  <ZoomOut className="h-4 w-4" />
                </button>
                <span className="w-12 text-center text-xs text-muted-foreground">
                  {Math.round(zoom * 100)}%
                </span>
                <button
                  onClick={() => setZoom((z) => Math.min(2, z + 0.1))}
                  className="flex h-8 w-8 items-center justify-center rounded-md hover:bg-accent transition-colors"
                  title="Zoom in"
                  aria-label="Zoom in"
                >
                  <ZoomIn className="h-4 w-4" />
                </button>
                <div className="mx-2 h-4 w-px bg-border" />
                <button
                  className="flex h-8 w-8 items-center justify-center rounded-md hover:bg-accent transition-colors"
                  title="Fullscreen"
                  aria-label="Fullscreen"
                >
                  <Maximize2 className="h-4 w-4" />
                </button>
                <button
                  className="flex h-8 w-8 items-center justify-center rounded-md hover:bg-accent transition-colors"
                  title="Download"
                  aria-label="Download graph"
                >
                  <Download className="h-4 w-4" />
                </button>
                <button
                  onClick={() => selectedMemoryId && refetchGraph()}
                  className="flex h-8 w-8 items-center justify-center rounded-md hover:bg-accent transition-colors"
                  title="Refresh"
                  aria-label="Refresh graph"
                >
                  <RefreshCw className="h-4 w-4" />
                </button>
              </div>
            </div>
          </CardHeader>
          <CardContent>
            {graphLoading ? (
              <Skeleton className="h-[400px] w-full rounded-lg" />
            ) : !sceneGraph || !nodesWithPositions.length ? (
              <div className="h-[400px] w-full flex flex-col items-center justify-center rounded-lg border bg-muted/30">
                <Network className="h-16 w-16 text-muted-foreground/30" />
                <p className="mt-4 text-sm text-muted-foreground">
                  {selectedMemoryId ? "No scene graph available for this memory" : "Select a memory to view its scene graph"}
                </p>
              </div>
            ) : (
              <div
                className="relative h-[400px] w-full overflow-hidden rounded-lg border bg-muted/30"
                style={{ transform: `scale(${zoom})`, transformOrigin: "center" }}
              >
                {/* SVG Graph */}
                <svg className="h-full w-full" role="img" aria-label="Scene graph visualization">
                  {/* Edges */}
                  {sceneGraph.edges.map((edge, i) => {
                    const source = nodesWithPositions.find((n) => n.id === edge.source);
                    const target = nodesWithPositions.find((n) => n.id === edge.target);
                    if (!source || !target) return null;
                    
                    const midX = (source.x + target.x) / 2;
                    const midY = (source.y + target.y) / 2;
                    
                    return (
                      <g key={`edge-${i}`}>
                        <line
                          x1={source.x}
                          y1={source.y}
                          x2={target.x}
                          y2={target.y}
                          stroke="hsl(var(--border))"
                          strokeWidth="2"
                          markerEnd="url(#arrowhead)"
                        />
                        <text
                          x={midX}
                          y={midY - 8}
                          textAnchor="middle"
                          className="fill-muted-foreground text-[10px]"
                        >
                          {edge.relation}
                        </text>
                      </g>
                    );
                  })}
                  
                  {/* Arrow marker */}
                  <defs>
                    <marker
                      id="arrowhead"
                      markerWidth="10"
                      markerHeight="7"
                      refX="9"
                      refY="3.5"
                      orient="auto"
                    >
                      <polygon
                        points="0 0, 10 3.5, 0 7"
                        fill="hsl(var(--muted-foreground))"
                      />
                    </marker>
                  </defs>
                  
                  {/* Nodes */}
                  {nodesWithPositions.map((node) => (
                    <g
                      key={node.id}
                      className="cursor-pointer"
                      onClick={() => setSelectedNode(selectedNode === node.id ? null : node.id)}
                      role="button"
                      tabIndex={0}
                      aria-label={`Node: ${node.label}`}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                          setSelectedNode(selectedNode === node.id ? null : node.id);
                        }
                      }}
                    >
                      <circle
                        cx={node.x}
                        cy={node.y}
                        r={selectedNode === node.id ? 28 : 24}
                        className={`${nodeColors[node.type] || 'fill-gray-500'} transition-all ${
                          selectedNode === node.id ? "opacity-100" : "opacity-80"
                        }`}
                        stroke={selectedNode === node.id ? "hsl(var(--primary))" : "transparent"}
                        strokeWidth="3"
                      />
                      <text
                        x={node.x}
                        y={node.y + 4}
                        textAnchor="middle"
                        className="fill-white text-xs font-medium pointer-events-none"
                      >
                        {node.label}
                      </text>
                    </g>
                  ))}
                </svg>
              </div>
            )}

            {/* Legend */}
            <div className="mt-4 flex flex-wrap items-center gap-4">
              <span className="text-xs font-medium text-muted-foreground">Legend:</span>
              {Object.entries(nodeBgColors).map(([type, color]) => (
                <div key={type} className="flex items-center gap-1.5">
                  <div className={`h-3 w-3 rounded-full ${color}`} />
                  <span className="text-xs capitalize">{type}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Node Details */}
      {selectedNode && sceneGraph && (
        <Card className="animate-slide-in-from-bottom">
          <CardHeader className="pb-3">
            <CardTitle className="text-base font-medium">Node Details</CardTitle>
          </CardHeader>
          <CardContent>
            {(() => {
              const node = nodesWithPositions.find((n) => n.id === selectedNode);
              if (!node) return null;
              
              const edges = sceneGraph.edges.filter(
                (e) => e.source === selectedNode || e.target === selectedNode
              );
              
              return (
                <div className="grid gap-6 md:grid-cols-2">
                  <div>
                    <h4 className="text-sm font-medium mb-3">Properties</h4>
                    <div className="space-y-2">
                      <div className="flex justify-between text-sm">
                        <span className="text-muted-foreground">ID</span>
                        <span className="font-mono">{node.id}</span>
                      </div>
                      <div className="flex justify-between text-sm">
                        <span className="text-muted-foreground">Label</span>
                        <span>{node.label}</span>
                      </div>
                      <div className="flex justify-between text-sm">
                        <span className="text-muted-foreground">Type</span>
                        <Badge variant="secondary">{node.type}</Badge>
                      </div>
                      {node.properties && Object.entries(node.properties).map(([key, value]) => (
                        <div key={key} className="flex justify-between text-sm">
                          <span className="text-muted-foreground capitalize">{key}</span>
                          <span>{typeof value === 'number' ? `${(value * 100).toFixed(0)}%` : String(value)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                  <div>
                    <h4 className="text-sm font-medium mb-3">Relationships ({edges.length})</h4>
                    <div className="space-y-2">
                      {edges.length === 0 ? (
                        <p className="text-sm text-muted-foreground">No relationships found</p>
                      ) : (
                        edges.map((edge, i) => {
                          const isSource = edge.source === selectedNode;
                          const otherNode = nodesWithPositions.find(
                            (n) => n.id === (isSource ? edge.target : edge.source)
                          );
                          
                          return (
                            <div key={i} className="flex items-center gap-2 text-sm">
                              <span className="font-medium">{node.label}</span>
                              <ArrowRight className="h-3 w-3 text-muted-foreground" />
                              <Badge variant="outline">{edge.relation}</Badge>
                              <ArrowRight className="h-3 w-3 text-muted-foreground" />
                              <span>{otherNode?.label || 'Unknown'}</span>
                            </div>
                          );
                        })
                      )}
                    </div>
                  </div>
                </div>
              );
            })()}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
