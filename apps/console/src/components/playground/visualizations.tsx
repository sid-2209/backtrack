"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

// ============================================================================
// Types
// ============================================================================

interface SceneGraphNode {
    id: string;
    label: string;
    type: string;
    confidence?: number;
    bbox?: [number, number, number, number];
}

interface SceneGraphEdge {
    source: string;
    target: string;
    relation: string;
    confidence?: number;
}

interface SceneGraphData {
    nodes: SceneGraphNode[];
    edges: SceneGraphEdge[];
}

interface SceneGraphVisualizerProps {
    data: SceneGraphData;
    imageUrl?: string;
    width?: number;
    height?: number;
    showBboxes?: boolean;
    highlightNode?: string | null;
    onNodeClick?: (node: SceneGraphNode) => void;
    className?: string;
}

interface AttentionHeatmapProps {
    imageUrl: string;
    heatmapData?: number[][];
    focusRegions?: Array<{
        x: number;
        y: number;
        width: number;
        height: number;
        attention_score: number;
    }>;
    opacity?: number;
    colorScale?: "hot" | "viridis" | "plasma";
    className?: string;
}

// ============================================================================
// Color Utilities
// ============================================================================

const CATEGORY_COLORS: Record<string, string> = {
    person: "#ef4444",
    object: "#3b82f6",
    furniture: "#8b5cf6",
    electronics: "#06b6d4",
    vehicle: "#f59e0b",
    animal: "#10b981",
    food: "#f97316",
    clothing: "#ec4899",
    default: "#6b7280",
};

function getCategoryColor(type: string): string {
    return CATEGORY_COLORS[type.toLowerCase()] || CATEGORY_COLORS.default;
}

function getHeatmapColor(value: number, scale: "hot" | "viridis" | "plasma" = "hot"): string {
    const scales = {
        hot: [
            [0, "#000000"],
            [0.25, "#7f0000"],
            [0.5, "#ff0000"],
            [0.75, "#ffff00"],
            [1, "#ffffff"],
        ],
        viridis: [
            [0, "#440154"],
            [0.25, "#3b528b"],
            [0.5, "#21918c"],
            [0.75, "#5ec962"],
            [1, "#fde725"],
        ],
        plasma: [
            [0, "#0d0887"],
            [0.25, "#7e03a8"],
            [0.5, "#cc4778"],
            [0.75, "#f89540"],
            [1, "#f0f921"],
        ],
    };

    const colors = scales[scale];
    for (let i = 0; i < colors.length - 1; i++) {
        const [t1, c1] = colors[i] as [number, string];
        const [t2, c2] = colors[i + 1] as [number, string];
        if (value >= t1 && value <= t2) {
            const t = (value - t1) / (t2 - t1);
            return interpolateColor(c1, c2, t);
        }
    }
    return colors[colors.length - 1][1] as string;
}

function interpolateColor(c1: string, c2: string, t: number): string {
    const r1 = parseInt(c1.slice(1, 3), 16);
    const g1 = parseInt(c1.slice(3, 5), 16);
    const b1 = parseInt(c1.slice(5, 7), 16);
    const r2 = parseInt(c2.slice(1, 3), 16);
    const g2 = parseInt(c2.slice(3, 5), 16);
    const b2 = parseInt(c2.slice(5, 7), 16);

    const r = Math.round(r1 + (r2 - r1) * t);
    const g = Math.round(g1 + (g2 - g1) * t);
    const b = Math.round(b1 + (b2 - b1) * t);

    return `rgb(${r}, ${g}, ${b})`;
}

// ============================================================================
// Scene Graph Visualizer
// ============================================================================

export function SceneGraphVisualizer({
    data,
    imageUrl,
    width = 400,
    height = 300,
    showBboxes: _showBboxes = true,
    highlightNode = null,
    onNodeClick,
    className,
}: SceneGraphVisualizerProps) {
    // Note: showBboxes is available for future use when bounding box rendering is implemented
    void _showBboxes;
    const svgRef = React.useRef<SVGSVGElement>(null);
    const [nodePositions, setNodePositions] = React.useState<Map<string, { x: number; y: number }>>(new Map());

    // Calculate node positions using force-directed layout simulation
    React.useEffect(() => {
        if (!data.nodes.length) return;

        const positions = new Map<string, { x: number; y: number }>();
        const centerX = width / 2;
        const centerY = height / 2;
        const radius = Math.min(width, height) * 0.35;

        // Simple circular layout
        data.nodes.forEach((node, i) => {
            const angle = (2 * Math.PI * i) / data.nodes.length - Math.PI / 2;
            positions.set(node.id, {
                x: centerX + radius * Math.cos(angle),
                y: centerY + radius * Math.sin(angle),
            });
        });

        setNodePositions(positions);
    }, [data.nodes, width, height]);

    const getEdgePath = (sourceId: string, targetId: string): string => {
        const source = nodePositions.get(sourceId);
        const target = nodePositions.get(targetId);
        if (!source || !target) return "";

        // Simple straight line
        return `M ${source.x} ${source.y} L ${target.x} ${target.y}`;
    };

    const getEdgeLabelPosition = (sourceId: string, targetId: string): { x: number; y: number } => {
        const source = nodePositions.get(sourceId);
        const target = nodePositions.get(targetId);
        if (!source || !target) return { x: 0, y: 0 };

        return {
            x: (source.x + target.x) / 2,
            y: (source.y + target.y) / 2,
        };
    };

    if (!data.nodes.length) {
        return (
            <div className={cn("flex items-center justify-center bg-muted/30 rounded-lg", className)} style={{ width, height }}>
                <p className="text-sm text-muted-foreground">No scene graph data</p>
            </div>
        );
    }

    return (
        <div className={cn("relative overflow-hidden rounded-lg bg-muted/30", className)}>
            {imageUrl && (
                <img
                    src={imageUrl}
                    alt="Scene"
                    className="absolute inset-0 w-full h-full object-cover opacity-20"
                />
            )}
            <svg
                ref={svgRef}
                width={width}
                height={height}
                className="relative z-10"
            >
                <defs>
                    <marker
                        id="arrowhead"
                        markerWidth="10"
                        markerHeight="7"
                        refX="9"
                        refY="3.5"
                        orient="auto"
                    >
                        <polygon points="0 0, 10 3.5, 0 7" fill="#6b7280" />
                    </marker>
                </defs>

                {/* Edges */}
                <g className="edges">
                    {data.edges.map((edge, i) => {
                        const labelPos = getEdgeLabelPosition(edge.source, edge.target);
                        return (
                            <g key={`${edge.source}-${edge.target}-${i}`}>
                                <path
                                    d={getEdgePath(edge.source, edge.target)}
                                    fill="none"
                                    stroke="#6b7280"
                                    strokeWidth={1.5}
                                    strokeOpacity={0.6}
                                    markerEnd="url(#arrowhead)"
                                />
                                <text
                                    x={labelPos.x}
                                    y={labelPos.y - 4}
                                    textAnchor="middle"
                                    className="text-[9px] fill-muted-foreground"
                                >
                                    {edge.relation.replace(/_/g, " ")}
                                </text>
                            </g>
                        );
                    })}
                </g>

                {/* Nodes */}
                <g className="nodes">
                    {data.nodes.map((node) => {
                        const pos = nodePositions.get(node.id);
                        if (!pos) return null;

                        const color = getCategoryColor(node.type);
                        const isHighlighted = highlightNode === node.id;

                        return (
                            <g
                                key={node.id}
                                transform={`translate(${pos.x}, ${pos.y})`}
                                onClick={() => onNodeClick?.(node)}
                                className="cursor-pointer"
                            >
                                {/* Node circle */}
                                <circle
                                    r={isHighlighted ? 24 : 20}
                                    fill={color}
                                    fillOpacity={0.15}
                                    stroke={color}
                                    strokeWidth={isHighlighted ? 3 : 2}
                                    className="transition-all duration-200"
                                />
                                <circle
                                    r={8}
                                    fill={color}
                                    className="transition-all duration-200"
                                />

                                {/* Label */}
                                <text
                                    y={30}
                                    textAnchor="middle"
                                    className="text-[10px] font-medium fill-foreground"
                                >
                                    {node.label}
                                </text>

                                {/* Confidence badge */}
                                {node.confidence && (
                                    <text
                                        y={-25}
                                        textAnchor="middle"
                                        className="text-[8px] fill-muted-foreground"
                                    >
                                        {(node.confidence * 100).toFixed(0)}%
                                    </text>
                                )}
                            </g>
                        );
                    })}
                </g>
            </svg>
        </div>
    );
}

// ============================================================================
// Attention Heatmap Visualizer
// ============================================================================

export function AttentionHeatmap({
    imageUrl,
    heatmapData,
    focusRegions,
    opacity = 0.6,
    colorScale = "hot",
    className,
}: AttentionHeatmapProps) {
    const canvasRef = React.useRef<HTMLCanvasElement>(null);
    const containerRef = React.useRef<HTMLDivElement>(null);
    const [dimensions, setDimensions] = React.useState({ width: 400, height: 300 });
    const [imageLoaded, setImageLoaded] = React.useState(false);

    // Load image and set dimensions
    React.useEffect(() => {
        const img = new Image();
        img.onload = () => {
            setDimensions({ width: img.width, height: img.height });
            setImageLoaded(true);
        };
        img.src = imageUrl;
    }, [imageUrl]);

    // Render heatmap overlay
    React.useEffect(() => {
        if (!canvasRef.current || !imageLoaded) return;

        const canvas = canvasRef.current;
        const ctx = canvas.getContext("2d");
        if (!ctx) return;

        // Clear canvas
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        // Draw heatmap from grid data
        if (heatmapData) {
            const cellWidth = canvas.width / heatmapData[0].length;
            const cellHeight = canvas.height / heatmapData.length;

            for (let y = 0; y < heatmapData.length; y++) {
                for (let x = 0; x < heatmapData[y].length; x++) {
                    const value = heatmapData[y][x];
                    ctx.fillStyle = getHeatmapColor(value, colorScale);
                    ctx.globalAlpha = value * opacity;
                    ctx.fillRect(x * cellWidth, y * cellHeight, cellWidth, cellHeight);
                }
            }
        }

        // Draw focus regions
        if (focusRegions) {
            ctx.globalAlpha = 1;
            focusRegions.forEach((region) => {
                const gradient = ctx.createRadialGradient(
                    region.x + region.width / 2,
                    region.y + region.height / 2,
                    0,
                    region.x + region.width / 2,
                    region.y + region.height / 2,
                    Math.max(region.width, region.height) / 2
                );
                gradient.addColorStop(0, getHeatmapColor(region.attention_score, colorScale));
                gradient.addColorStop(1, "transparent");

                ctx.fillStyle = gradient;
                ctx.globalAlpha = opacity * region.attention_score;
                ctx.fillRect(region.x, region.y, region.width, region.height);

                // Draw border
                ctx.strokeStyle = getHeatmapColor(region.attention_score, colorScale);
                ctx.lineWidth = 2;
                ctx.globalAlpha = region.attention_score;
                ctx.strokeRect(region.x, region.y, region.width, region.height);
            });
        }
    }, [heatmapData, focusRegions, imageLoaded, opacity, colorScale]);

    return (
        <div
            ref={containerRef}
            className={cn("relative overflow-hidden rounded-lg", className)}
            style={{ aspectRatio: `${dimensions.width} / ${dimensions.height}` }}
        >
            <img
                src={imageUrl}
                alt="Attention target"
                className="w-full h-full object-contain"
            />
            <canvas
                ref={canvasRef}
                width={dimensions.width}
                height={dimensions.height}
                className="absolute inset-0 w-full h-full pointer-events-none"
            />

            {/* Color scale legend */}
            <div className="absolute bottom-2 right-2 flex items-center gap-1 bg-background/80 rounded px-2 py-1">
                <span className="text-[9px] text-muted-foreground">Low</span>
                <div
                    className="w-16 h-2 rounded"
                    style={{
                        background: `linear-gradient(to right, ${getHeatmapColor(0, colorScale)}, ${getHeatmapColor(0.5, colorScale)}, ${getHeatmapColor(1, colorScale)})`,
                    }}
                />
                <span className="text-[9px] text-muted-foreground">High</span>
            </div>
        </div>
    );
}

// ============================================================================
// Bounding Box Overlay
// ============================================================================

interface BoundingBoxOverlayProps {
    imageUrl: string;
    boxes: Array<{
        id: string;
        label: string;
        bbox: [number, number, number, number]; // [x, y, width, height] normalized 0-1
        confidence?: number;
        type?: string;
    }>;
    highlightId?: string | null;
    onBoxClick?: (id: string) => void;
    className?: string;
}

export function BoundingBoxOverlay({
    imageUrl,
    boxes,
    highlightId,
    onBoxClick,
    className,
}: BoundingBoxOverlayProps) {
    return (
        <div className={cn("relative overflow-hidden rounded-lg", className)}>
            <img
                src={imageUrl}
                alt="Scene with detections"
                className="w-full h-auto"
            />
            <div className="absolute inset-0">
                {boxes.map((box) => {
                    const [x, y, w, h] = box.bbox;
                    const color = getCategoryColor(box.type || "default");
                    const isHighlighted = highlightId === box.id;

                    return (
                        <div
                            key={box.id}
                            onClick={() => onBoxClick?.(box.id)}
                            className={cn(
                                "absolute cursor-pointer transition-all duration-200",
                                isHighlighted && "z-10"
                            )}
                            style={{
                                left: `${x * 100}%`,
                                top: `${y * 100}%`,
                                width: `${w * 100}%`,
                                height: `${h * 100}%`,
                            }}
                        >
                            <div
                                className={cn(
                                    "absolute inset-0 border-2 rounded-sm transition-all",
                                    isHighlighted ? "border-4" : "border-2"
                                )}
                                style={{ borderColor: color }}
                            />
                            <div
                                className="absolute -top-5 left-0 px-1.5 py-0.5 rounded text-[10px] font-medium text-white whitespace-nowrap"
                                style={{ backgroundColor: color }}
                            >
                                {box.label}
                                {box.confidence && ` ${(box.confidence * 100).toFixed(0)}%`}
                            </div>
                        </div>
                    );
                })}
            </div>
        </div>
    );
}

// ============================================================================
// Video Timeline Visualizer
// ============================================================================

interface VideoTimelineProps {
    duration: number;
    keyframes: Array<{
        timestamp_sec: number;
        image_url: string;
        label?: string;
    }>;
    sceneChanges?: Array<{
        timestamp_sec: number;
        description: string;
    }>;
    currentTime?: number;
    onSeek?: (time: number) => void;
    className?: string;
}

export function VideoTimeline({
    duration,
    keyframes,
    sceneChanges,
    currentTime = 0,
    onSeek,
    className,
}: VideoTimelineProps) {
    const containerRef = React.useRef<HTMLDivElement>(null);

    const formatTime = (seconds: number): string => {
        const m = Math.floor(seconds / 60);
        const s = Math.floor(seconds % 60);
        return `${m}:${s.toString().padStart(2, "0")}`;
    };

    return (
        <div className={cn("space-y-2", className)}>
            {/* Timeline track */}
            <div
                ref={containerRef}
                className="relative h-16 bg-muted/30 rounded-lg cursor-pointer overflow-hidden"
                onClick={(e) => {
                    if (!containerRef.current || !onSeek) return;
                    const rect = containerRef.current.getBoundingClientRect();
                    const x = e.clientX - rect.left;
                    const time = (x / rect.width) * duration;
                    onSeek(Math.max(0, Math.min(duration, time)));
                }}
            >
                {/* Keyframe markers */}
                {keyframes.map((kf, i) => (
                    <div
                        key={i}
                        className="absolute top-1 bottom-1 w-12 -ml-6"
                        style={{ left: `${(kf.timestamp_sec / duration) * 100}%` }}
                    >
                        <img
                            src={kf.image_url}
                            alt={kf.label || `Keyframe ${i}`}
                            className="w-full h-full object-cover rounded"
                        />
                    </div>
                ))}

                {/* Scene change markers */}
                {sceneChanges?.map((sc, i) => (
                    <div
                        key={`sc-${i}`}
                        className="absolute top-0 bottom-0 w-0.5 bg-yellow-500"
                        style={{ left: `${(sc.timestamp_sec / duration) * 100}%` }}
                        title={sc.description}
                    />
                ))}

                {/* Current time indicator */}
                <div
                    className="absolute top-0 bottom-0 w-0.5 bg-primary z-10"
                    style={{ left: `${(currentTime / duration) * 100}%` }}
                >
                    <div className="absolute -top-1 left-1/2 -translate-x-1/2 w-3 h-3 rounded-full bg-primary" />
                </div>
            </div>

            {/* Time labels */}
            <div className="flex justify-between text-[10px] text-muted-foreground">
                <span>{formatTime(currentTime)}</span>
                <span>{formatTime(duration)}</span>
            </div>
        </div>
    );
}

// ============================================================================
// Export
// ============================================================================

export default {
    SceneGraphVisualizer,
    AttentionHeatmap,
    BoundingBoxOverlay,
    VideoTimeline,
};
