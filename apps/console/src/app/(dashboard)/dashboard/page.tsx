"use client";

import * as React from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { useVLMStatsOverview, useServicesHealth, useHealthStatus } from "@/lib/hooks";
import { formatNumber, formatBytes, cn } from "@/lib/utils";
import {
  Brain,
  Database,
  Image,
  Video,
  Network,
  Eye,
  Search,
  GitBranch,
  Layers,
  TrendingUp,
  TrendingDown,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Server,
  RefreshCw,
  ArrowRight,
  Clock,
  Zap,
  Play,
  Code,
  BookOpen,
  HelpCircle,
} from "lucide-react";
import Link from "next/link";
import type { ServiceHealth } from "@/lib/api";

// ============================================================================
// TOOLTIP DEFINITIONS - Clear explanations for every metric
// ============================================================================

const TOOLTIPS = {
  // Primary Metrics
  totalMemories: "Total number of visual memories stored in Backtrack. Includes images, video frames, and processed visual data that can be queried by AI agents.",
  sceneGraphs: "Knowledge graphs representing spatial relationships between objects in visual memories. Each scene graph maps objects and their positions (e.g., 'laptop on desk', 'person near window').",
  queries24h: "Total cross-modal queries executed in the last 24 hours. Includes text-to-visual, visual-to-visual, spatial, and hybrid queries.",
  embeddings: "Vector representations of visual content. Used for semantic similarity search. Dimension indicates the size of each embedding vector.",

  // Secondary Metrics
  withSceneGraph: "Memories that have been processed to extract a scene graph with object detection and spatial relationship mapping.",
  withAttention: "Memories with VLM attention heatmaps captured, showing which regions the vision-language model focused on during processing.",
  totalNodes: "Total object nodes across all scene graphs. Each node represents a detected object (person, car, table, etc.) with position and attributes.",
  relationships: "Total spatial/functional relationships between objects in scene graphs (e.g., 'left_of', 'contains', 'uses').",
  videos: "Total video memories processed. Videos are broken into keyframes for efficient querying and temporal analysis.",
  attentionMaps: "Number of VLM attention heatmaps stored. These visualize where vision models focus attention during inference.",

  // Memory Distribution
  memoryImages: "Static image memories - photographs, screenshots, diagrams, and other single-frame visual content.",
  memoryVideos: "Video memories - recorded footage processed into searchable visual content with temporal relationships.",
  memoryFrames: "Extracted video keyframes stored as individual queryable memories with frame-level embeddings.",

  // Query Types
  queryTextVisual: "Text → Visual: Natural language queries that find visually similar content (e.g., 'red sports car on highway').",
  queryVisualVisual: "Visual → Visual: Image-based similarity search finding memories that look like the query image.",
  querySpatial: "Spatial queries using scene graph relationships (e.g., 'find where laptop is left of monitor').",
  queryHybrid: "Combined vector similarity + scene graph constraints for precise cross-modal retrieval.",
  p99Latency: "99th percentile query latency - 99% of queries complete faster than this time. Key SLA metric.",
  avgLatency: "Average query response time across all query types in the last 24 hours.",

  // Scene Graph Stats
  nodesPerGraph: "Average number of detected objects per scene graph. Higher values indicate more detailed scene understanding.",
  totalGraphs: "Total scene graphs generated. Each memory can have one scene graph representing its spatial structure.",
  relSpatial: "Spatial relationships: left_of, right_of, above, below, contains, near, overlaps, adjacent_to.",
  relFunctional: "Functional relationships: uses, connected_to, part_of, displays, controls, annotates.",
  relTemporal: "Temporal relationships for video: appears_before, appears_after, moves_to, transforms_into.",

  // Embeddings & Storage
  sceneEmbeddings: "Full-scene embeddings capturing overall visual composition and content. Used for scene-level similarity search.",
  objectEmbeddings: "Per-object embeddings for individual detected objects. Enables fine-grained object-level search.",
  modelsUsed: "VLM embedding models currently in use. Multiple models can provide different embedding perspectives.",
  storageImages: "Storage consumed by original and processed image data (thumbnails, resolutions).",
  storageVideos: "Storage consumed by video files and extracted keyframes.",
  storageEmbeddings: "Storage consumed by vector embeddings in the vector database (Qdrant).",

  // Service Health
  serviceHealth: "Real-time health status and response latency for all Backtrack microservices. Green = healthy, Yellow = degraded, Red = down.",
  serviceLatency: "Round-trip health check latency in milliseconds. Lower is better. High latency may indicate service stress.",

  // Video Processing
  videoTotal: "Total number of video files ingested into Backtrack for visual memory indexing.",
  videoDuration: "Combined duration of all processed videos. Longer videos = more keyframes and temporal data.",
  videoKeyframes: "Total keyframes extracted from videos. Keyframes capture scene changes and are individually searchable.",
  videoProcessing: "Videos currently being processed in the ingestion pipeline. Processing includes frame extraction, embedding generation, and scene graph creation.",

  // Attention Capture
  attentionTotal: "Total VLM attention maps captured. Each map shows where the vision model 'looked' when processing an image.",
  attentionByModel: "Breakdown of attention maps by the VLM model that generated them (GPT-4V, Claude-3, Gemini Pro, etc.).",
} as const;

// ============================================================================
// DASHBOARD PAGE
// ============================================================================

export default function DashboardPage() {
  const {
    data: vlmStats,
    isLoading: statsLoading,
    refetch: refetchStats,
  } = useVLMStatsOverview();

  const {
    data: services,
    isLoading: servicesLoading,
    refetch: refetchServices,
  } = useServicesHealth();

  const { isLoading: healthLoading } = useHealthStatus();

  const isLoading = statsLoading || servicesLoading || healthLoading;

  // Calculate service health summary
  const healthSummary = React.useMemo(() => {
    if (!services) return { healthy: 0, degraded: 0, down: 0, total: 0 };
    return {
      healthy: services.filter(s => s.status === "up").length,
      degraded: services.filter(s => s.status === "degraded").length,
      down: services.filter(s => s.status === "down").length,
      total: services.length,
    };
  }, [services]);

  const overallStatus = healthSummary.down > 0 ? "critical" : healthSummary.degraded > 0 ? "degraded" : "healthy";

  return (
    <TooltipProvider delayDuration={200}>
      <div className="space-y-5 pb-8">
        {/* Minimal Header - Just actions, no redundant title */}
        <header className="flex items-center justify-end gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => { refetchStats(); refetchServices(); }}
            className="h-8 gap-1.5 text-xs"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
          <StatusBadge status={overallStatus} loading={healthLoading} />
        </header>

        {/* Primary Metrics Row */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <PrimaryMetric
            label="Total Memories"
            tooltip={TOOLTIPS.totalMemories}
            value={vlmStats?.memories.total}
            icon={Brain}
            loading={isLoading}
            trend={12.5}
            trendLabel="vs last week"
          />
          <PrimaryMetric
            label="Scene Graphs"
            tooltip={TOOLTIPS.sceneGraphs}
            value={vlmStats?.sceneGraphs.total}
            icon={Network}
            loading={isLoading}
            trend={8.2}
            trendLabel="vs last week"
          />
          <PrimaryMetric
            label="Queries (24h)"
            tooltip={TOOLTIPS.queries24h}
            value={vlmStats?.queries.total24h}
            icon={Search}
            loading={isLoading}
            subtitle={vlmStats ? `${vlmStats.queries.avgLatencyMs}ms avg` : undefined}
          />
          <PrimaryMetric
            label="Embeddings"
            tooltip={TOOLTIPS.embeddings}
            value={vlmStats?.embeddings.total}
            icon={Layers}
            loading={isLoading}
            subtitle={vlmStats ? `${vlmStats.embeddings.avgDimension}d vectors` : undefined}
          />
        </div>

        {/* Secondary Metrics Row */}
        <div className="grid grid-cols-3 lg:grid-cols-6 gap-3">
          <SecondaryMetric
            label="With Scene Graph"
            tooltip={TOOLTIPS.withSceneGraph}
            value={vlmStats?.memories.withSceneGraph}
            loading={isLoading}
          />
          <SecondaryMetric
            label="With Attention"
            tooltip={TOOLTIPS.withAttention}
            value={vlmStats?.memories.withAttention}
            loading={isLoading}
          />
          <SecondaryMetric
            label="Total Nodes"
            tooltip={TOOLTIPS.totalNodes}
            value={vlmStats?.sceneGraphs.totalNodes}
            loading={isLoading}
          />
          <SecondaryMetric
            label="Relationships"
            tooltip={TOOLTIPS.relationships}
            value={vlmStats?.sceneGraphs.totalRelationships}
            loading={isLoading}
          />
          <SecondaryMetric
            label="Videos"
            tooltip={TOOLTIPS.videos}
            value={vlmStats?.videos.total}
            loading={isLoading}
          />
          <SecondaryMetric
            label="Attention Maps"
            tooltip={TOOLTIPS.attentionMaps}
            value={vlmStats?.attention.total}
            loading={isLoading}
          />
        </div>

        {/* Main Content - 3 Column Grid */}
        <div className="grid lg:grid-cols-3 gap-4">
          {/* Memory Distribution */}
          <CompactCard 
            title="Memory Distribution" 
            icon={Database}
            tooltip="Breakdown of stored memories by content type. Helps understand your visual data composition."
          >
            {isLoading ? (
              <div className="space-y-2">
                {[1, 2, 3].map(i => <Skeleton key={i} className="h-6" />)}
              </div>
            ) : vlmStats ? (
              <div className="space-y-2">
                <DistributionRow
                  icon={Image}
                  label="Images"
                  tooltip={TOOLTIPS.memoryImages}
                  value={vlmStats.memories.byType.image}
                  total={vlmStats.memories.total}
                  color="bg-blue-500"
                />
                <DistributionRow
                  icon={Video}
                  label="Videos"
                  tooltip={TOOLTIPS.memoryVideos}
                  value={vlmStats.memories.byType.video}
                  total={vlmStats.memories.total}
                  color="bg-purple-500"
                />
                <DistributionRow
                  icon={GitBranch}
                  label="Frames"
                  tooltip={TOOLTIPS.memoryFrames}
                  value={vlmStats.memories.byType.frame}
                  total={vlmStats.memories.total}
                  color="bg-emerald-500"
                />
              </div>
            ) : null}
          </CompactCard>

          {/* Query Analytics */}
          <CompactCard 
            title="Query Distribution" 
            icon={Search}
            tooltip="Cross-modal query types executed in the last 24 hours. Shows how AI agents are searching your visual memories."
          >
            {isLoading ? (
              <div className="space-y-2">
                {[1, 2, 3, 4].map(i => <Skeleton key={i} className="h-5" />)}
              </div>
            ) : vlmStats ? (
              <>
                <div className="space-y-1.5">
                  <QueryRow 
                    label="Text → Visual" 
                    tooltip={TOOLTIPS.queryTextVisual}
                    value={vlmStats.queries.byType.text} 
                    total={vlmStats.queries.total24h} 
                  />
                  <QueryRow 
                    label="Visual → Visual" 
                    tooltip={TOOLTIPS.queryVisualVisual}
                    value={vlmStats.queries.byType.image} 
                    total={vlmStats.queries.total24h} 
                  />
                  <QueryRow 
                    label="Spatial" 
                    tooltip={TOOLTIPS.querySpatial}
                    value={vlmStats.queries.byType.spatial} 
                    total={vlmStats.queries.total24h} 
                  />
                  <QueryRow 
                    label="Hybrid" 
                    tooltip={TOOLTIPS.queryHybrid}
                    value={vlmStats.queries.byType.hybrid} 
                    total={vlmStats.queries.total24h} 
                  />
                </div>
                <div className="flex items-center justify-between pt-2 mt-2 border-t text-xs">
                  <MetricWithTooltip
                    label={`P99: ${vlmStats.queries.p99LatencyMs}ms`}
                    tooltip={TOOLTIPS.p99Latency}
                    icon={Clock}
                  />
                  <MetricWithTooltip
                    label={`Avg: ${vlmStats.queries.avgLatencyMs}ms`}
                    tooltip={TOOLTIPS.avgLatency}
                    icon={Zap}
                  />
                </div>
              </>
            ) : null}
          </CompactCard>

          {/* Scene Graph Stats */}
          <CompactCard 
            title="Scene Graph Stats" 
            icon={Network}
            tooltip="Visual knowledge graph metrics. Scene graphs represent object detection and spatial relationships in your memories."
          >
            {isLoading ? (
              <div className="space-y-2">
                {[1, 2, 3].map(i => <Skeleton key={i} className="h-5" />)}
              </div>
            ) : vlmStats ? (
              <>
                <div className="grid grid-cols-2 gap-2 text-sm">
                  <MiniStat 
                    label="Nodes/Graph" 
                    tooltip={TOOLTIPS.nodesPerGraph}
                    value={vlmStats.sceneGraphs.avgNodesPerGraph.toFixed(1)} 
                  />
                  <MiniStat 
                    label="Total Graphs" 
                    tooltip={TOOLTIPS.totalGraphs}
                    value={formatNumber(vlmStats.sceneGraphs.total)} 
                  />
                </div>
                <div className="pt-2 mt-2 border-t space-y-1">
                  <div className="text-xs text-muted-foreground mb-1.5 flex items-center gap-1">
                    Relationship Types
                    <InfoTooltip content="Types of connections between objects in scene graphs" />
                  </div>
                  <RelTypeRow 
                    label="Spatial" 
                    tooltip={TOOLTIPS.relSpatial}
                    value={vlmStats.sceneGraphs.relationshipTypes.spatial} 
                    color="bg-blue-500" 
                  />
                  <RelTypeRow 
                    label="Functional" 
                    tooltip={TOOLTIPS.relFunctional}
                    value={vlmStats.sceneGraphs.relationshipTypes.functional} 
                    color="bg-green-500" 
                  />
                  <RelTypeRow 
                    label="Temporal" 
                    tooltip={TOOLTIPS.relTemporal}
                    value={vlmStats.sceneGraphs.relationshipTypes.temporal} 
                    color="bg-amber-500" 
                  />
                </div>
              </>
            ) : null}
          </CompactCard>
        </div>

        {/* Services & Storage Row */}
        <div className="grid lg:grid-cols-2 gap-4">
          {/* Service Health */}
          <Card className="overflow-hidden">
            <CardHeader className="py-3 px-4 border-b bg-muted/30">
              <div className="flex items-center justify-between">
                <CardTitle className="text-sm font-medium flex items-center gap-2">
                  <Server className="h-4 w-4" />
                  Service Health
                  <InfoTooltip content={TOOLTIPS.serviceHealth} />
                </CardTitle>
                <div className="flex items-center gap-2 text-xs">
                  <span className="flex items-center gap-1">
                    <span className="h-2 w-2 rounded-full bg-green-500" />
                    {healthSummary.healthy}
                  </span>
                  {healthSummary.degraded > 0 && (
                    <span className="flex items-center gap-1">
                      <span className="h-2 w-2 rounded-full bg-yellow-500" />
                      {healthSummary.degraded}
                    </span>
                  )}
                  {healthSummary.down > 0 && (
                    <span className="flex items-center gap-1">
                      <span className="h-2 w-2 rounded-full bg-red-500" />
                      {healthSummary.down}
                    </span>
                  )}
                </div>
              </div>
            </CardHeader>
            <CardContent className="p-0">
              {servicesLoading ? (
                <div className="p-4 space-y-2">
                  {[1, 2, 3, 4].map(i => <Skeleton key={i} className="h-6" />)}
                </div>
              ) : services ? (
                <div className="divide-y max-h-[200px] overflow-y-auto">
                  {services.map(service => (
                    <ServiceRow key={service.name} service={service} />
                  ))}
                </div>
              ) : null}
            </CardContent>
          </Card>

          {/* Embeddings & Storage */}
          <Card className="overflow-hidden">
            <CardHeader className="py-3 px-4 border-b bg-muted/30">
              <CardTitle className="text-sm font-medium flex items-center gap-2">
                <Layers className="h-4 w-4" />
                Embeddings & Storage
                <InfoTooltip content="Vector embedding statistics and storage consumption breakdown across data types." />
              </CardTitle>
            </CardHeader>
            <CardContent className="p-4 space-y-4">
              {isLoading ? (
                <div className="space-y-3">
                  {[1, 2, 3].map(i => <Skeleton key={i} className="h-8" />)}
                </div>
              ) : vlmStats ? (
                <>
                  <div className="grid grid-cols-2 gap-3">
                    <div className="p-2.5 rounded-md bg-muted/50">
                      <div className="flex items-center justify-between">
                        <div className="text-lg font-semibold">{formatNumber(vlmStats.embeddings.sceneEmbeddings)}</div>
                        <InfoTooltip content={TOOLTIPS.sceneEmbeddings} />
                      </div>
                      <div className="text-xs text-muted-foreground">Scene Embeddings</div>
                    </div>
                    <div className="p-2.5 rounded-md bg-muted/50">
                      <div className="flex items-center justify-between">
                        <div className="text-lg font-semibold">{formatNumber(vlmStats.embeddings.objectEmbeddings)}</div>
                        <InfoTooltip content={TOOLTIPS.objectEmbeddings} />
                      </div>
                      <div className="text-xs text-muted-foreground">Object Embeddings</div>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-1.5 items-center">
                    <span className="text-xs text-muted-foreground mr-1">Models:</span>
                    {vlmStats.embeddings.modelsUsed.map(model => (
                      <Badge key={model} variant="secondary" className="text-[10px] px-1.5 py-0">
                        {model}
                      </Badge>
                    ))}
                    <InfoTooltip content={TOOLTIPS.modelsUsed} />
                  </div>
                  <div className="space-y-1.5">
                    <StorageRow 
                      label="Images" 
                      tooltip={TOOLTIPS.storageImages}
                      bytes={vlmStats.storage.imageBytes} 
                      color="bg-blue-500" 
                    />
                    <StorageRow 
                      label="Videos" 
                      tooltip={TOOLTIPS.storageVideos}
                      bytes={vlmStats.storage.videoBytes} 
                      color="bg-purple-500" 
                    />
                    <StorageRow 
                      label="Embeddings" 
                      tooltip={TOOLTIPS.storageEmbeddings}
                      bytes={vlmStats.storage.embeddingBytes} 
                      color="bg-emerald-500" 
                    />
                    <div className="text-xs text-right pt-1 text-muted-foreground">
                      Total: <span className="font-medium text-foreground">{formatBytes(vlmStats.storage.totalBytes)}</span>
                    </div>
                  </div>
                </>
              ) : null}
            </CardContent>
          </Card>
        </div>

        {/* Video & Attention Row */}
        <div className="grid lg:grid-cols-2 gap-4">
          <CompactCard 
            title="Video Processing" 
            icon={Video}
            tooltip="Video memory ingestion and processing statistics. Videos are processed into searchable keyframes."
          >
            {isLoading ? (
              <div className="grid grid-cols-4 gap-2">
                {[1, 2, 3, 4].map(i => <Skeleton key={i} className="h-12" />)}
              </div>
            ) : vlmStats ? (
              <div className="grid grid-cols-4 gap-2">
                <MiniStatBox 
                  label="Videos" 
                  tooltip={TOOLTIPS.videoTotal}
                  value={formatNumber(vlmStats.videos.total)} 
                />
                <MiniStatBox 
                  label="Duration" 
                  tooltip={TOOLTIPS.videoDuration}
                  value={formatDuration(vlmStats.videos.totalDurationSec)} 
                />
                <MiniStatBox 
                  label="Keyframes" 
                  tooltip={TOOLTIPS.videoKeyframes}
                  value={formatNumber(vlmStats.videos.totalKeyframes)} 
                />
                <MiniStatBox
                  label="Processing"
                  tooltip={TOOLTIPS.videoProcessing}
                  value={vlmStats.videos.processing.toString()}
                  highlight={vlmStats.videos.processing > 0}
                />
              </div>
            ) : null}
          </CompactCard>

          <CompactCard 
            title="Attention Capture" 
            icon={Eye}
            tooltip="VLM attention heatmaps showing where vision models focus during inference. Useful for explainability and debugging."
          >
            {isLoading ? (
              <Skeleton className="h-12" />
            ) : vlmStats ? (
              <div className="flex items-start justify-between">
                <MiniStatBox 
                  label="Total Maps" 
                  tooltip={TOOLTIPS.attentionTotal}
                  value={formatNumber(vlmStats.attention.total)} 
                  className="flex-shrink-0" 
                />
                <div className="flex-1 ml-4">
                  <div className="flex items-center gap-1 mb-1">
                    <span className="text-xs text-muted-foreground">By Model</span>
                    <InfoTooltip content={TOOLTIPS.attentionByModel} />
                  </div>
                  {Object.entries(vlmStats.attention.byModel).length > 0 ? (
                    <div className="space-y-1">
                      {Object.entries(vlmStats.attention.byModel).slice(0, 3).map(([model, count]) => (
                        <div key={model} className="flex items-center justify-between text-xs">
                          <span className="text-muted-foreground truncate mr-2">{model}</span>
                          <span className="font-medium">{formatNumber(count as number)}</span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-muted-foreground">No attention maps yet</p>
                  )}
                </div>
              </div>
            ) : null}
          </CompactCard>
        </div>

        {/* Explore the Platform */}
        <div>
          <h2 className="text-sm font-medium mb-3">Explore the Platform</h2>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <ExploreCard
              title="Memory Browser"
              description="Explore and manage stored visual memories"
              href="/memories"
              icon={Database}
              badge="Start here"
            />
            <ExploreCard
              title="Scene Graphs"
              description="Visualize spatial relationships and objects"
              href="/scene-graphs"
              icon={Network}
            />
            <ExploreCard
              title="API Playground"
              description="Test queries and ingestion endpoints"
              href="/playground"
              icon={Play}
            />
            <ExploreCard
              title="Documentation"
              description="Guides, SDK reference, and examples"
              href="/docs"
              icon={BookOpen}
            />
          </div>
        </div>

        {/* Developer Resources */}
        <div>
          <h2 className="text-sm font-medium mb-3">Developer Resources</h2>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-3">
            <DevResourceCard
              title="Python SDK"
              code="pip install backtrack"
              href="/docs/sdk/python"
            />
            <DevResourceCard
              title="TypeScript SDK"
              code="npm install @backtrack/sdk"
              href="/docs/sdk/typescript"
            />
            <DevResourceCard
              title="REST API"
              code="POST /v1/memories"
              href="/docs/api"
            />
          </div>
        </div>
      </div>
    </TooltipProvider>
  );
}

// ============================================================================
// REUSABLE TOOLTIP COMPONENT
// ============================================================================

function InfoTooltip({ content }: { content: string }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button type="button" className="text-muted-foreground/60 hover:text-muted-foreground transition-colors">
          <HelpCircle className="h-3.5 w-3.5" />
        </button>
      </TooltipTrigger>
      <TooltipContent side="top" className="max-w-[280px] text-xs leading-relaxed">
        {content}
      </TooltipContent>
    </Tooltip>
  );
}

function MetricWithTooltip({ label, tooltip, icon: Icon }: { label: string; tooltip: string; icon: React.ElementType }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span className="text-muted-foreground flex items-center gap-1 cursor-help">
          <Icon className="h-3 w-3" /> {label}
        </span>
      </TooltipTrigger>
      <TooltipContent side="top" className="max-w-[240px] text-xs">
        {tooltip}
      </TooltipContent>
    </Tooltip>
  );
}

// ============================================================================
// SUB-COMPONENTS
// ============================================================================

function StatusBadge({ status, loading }: { status: string; loading: boolean }) {
  if (loading) return <Skeleton className="h-6 w-28" />;

  const config: Record<string, { icon: React.ElementType; className: string; label: string }> = {
    healthy: { icon: CheckCircle2, className: "bg-green-500/10 text-green-600 border-green-500/20", label: "All Systems OK" },
    degraded: { icon: AlertTriangle, className: "bg-yellow-500/10 text-yellow-600 border-yellow-500/20", label: "Degraded" },
    critical: { icon: XCircle, className: "bg-red-500/10 text-red-600 border-red-500/20", label: "Issues Detected" },
  };

  const { icon: Icon, className, label } = config[status] || config.healthy;

  return (
    <Badge variant="outline" className={cn("gap-1 text-xs font-normal", className)}>
      <Icon className="h-3 w-3" />
      {label}
    </Badge>
  );
}

function PrimaryMetric({
  label,
  tooltip,
  value,
  icon: Icon,
  loading,
  trend,
  trendLabel,
  subtitle,
}: {
  label: string;
  tooltip: string;
  value?: number;
  icon: React.ElementType;
  loading: boolean;
  trend?: number;
  trendLabel?: string;
  subtitle?: string;
}) {
  return (
    <Card className="overflow-hidden">
      <CardContent className="p-4">
        {loading ? (
          <div className="space-y-2">
            <Skeleton className="h-4 w-20" />
            <Skeleton className="h-7 w-16" />
          </div>
        ) : (
          <>
            <div className="flex items-center justify-between mb-1">
              <div className="flex items-center gap-1.5">
                <span className="text-xs text-muted-foreground">{label}</span>
                <InfoTooltip content={tooltip} />
              </div>
              <Icon className="h-4 w-4 text-muted-foreground/50" />
            </div>
            <div className="text-2xl font-semibold tracking-tight">
              {value !== undefined ? formatNumber(value) : "—"}
            </div>
            {trend !== undefined && (
              <div className="flex items-center gap-1 mt-1">
                {trend >= 0 ? (
                  <TrendingUp className="h-3 w-3 text-green-500" />
                ) : (
                  <TrendingDown className="h-3 w-3 text-red-500" />
                )}
                <span className={cn("text-xs", trend >= 0 ? "text-green-500" : "text-red-500")}>
                  {Math.abs(trend)}%
                </span>
                {trendLabel && <span className="text-xs text-muted-foreground">{trendLabel}</span>}
              </div>
            )}
            {subtitle && <div className="text-xs text-muted-foreground mt-1">{subtitle}</div>}
          </>
        )}
      </CardContent>
    </Card>
  );
}

function SecondaryMetric({ label, tooltip, value, loading }: { label: string; tooltip: string; value?: number; loading: boolean }) {
  return (
    <div className="p-3 rounded-lg border bg-card">
      {loading ? (
        <div className="space-y-1">
          <Skeleton className="h-5 w-12" />
          <Skeleton className="h-3 w-16" />
        </div>
      ) : (
        <>
          <div className="text-lg font-semibold">{value !== undefined ? formatNumber(value) : "—"}</div>
          <div className="flex items-center gap-1">
            <span className="text-[10px] text-muted-foreground uppercase tracking-wide">{label}</span>
            <InfoTooltip content={tooltip} />
          </div>
        </>
      )}
    </div>
  );
}

function CompactCard({ 
  title, 
  icon: Icon, 
  tooltip,
  children 
}: { 
  title: string; 
  icon: React.ElementType; 
  tooltip?: string;
  children: React.ReactNode;
}) {
  return (
    <Card>
      <CardHeader className="py-2.5 px-4 border-b bg-muted/30">
        <CardTitle className="text-xs font-medium flex items-center gap-1.5 text-muted-foreground">
          <Icon className="h-3.5 w-3.5" />
          {title}
          {tooltip && <InfoTooltip content={tooltip} />}
        </CardTitle>
      </CardHeader>
      <CardContent className="p-3">{children}</CardContent>
    </Card>
  );
}

function DistributionRow({
  icon: Icon,
  label,
  tooltip,
  value,
  total,
  color,
}: {
  icon: React.ElementType;
  label: string;
  tooltip: string;
  value: number;
  total: number;
  color: string;
}) {
  const pct = total > 0 ? (value / total) * 100 : 0;
  return (
    <div className="flex items-center gap-2">
      <Icon className="h-3.5 w-3.5 text-muted-foreground flex-shrink-0" />
      <Tooltip>
        <TooltipTrigger asChild>
          <span className="text-xs w-14 truncate cursor-help">{label}</span>
        </TooltipTrigger>
        <TooltipContent side="top" className="max-w-[240px] text-xs">
          {tooltip}
        </TooltipContent>
      </Tooltip>
      <div className="flex-1 min-w-0">
        <div className="h-1.5 w-full rounded-full bg-muted">
          <div className={cn("h-full rounded-full", color)} style={{ width: `${pct}%` }} />
        </div>
      </div>
      <span className="text-xs font-medium w-12 text-right">{formatNumber(value)}</span>
    </div>
  );
}

function QueryRow({ label, tooltip, value, total }: { label: string; tooltip: string; value: number; total: number }) {
  const pct = total > 0 ? ((value / total) * 100).toFixed(0) : "0";
  return (
    <div className="flex items-center justify-between text-xs">
      <Tooltip>
        <TooltipTrigger asChild>
          <span className="text-muted-foreground cursor-help">{label}</span>
        </TooltipTrigger>
        <TooltipContent side="left" className="max-w-[240px] text-xs">
          {tooltip}
        </TooltipContent>
      </Tooltip>
      <div className="flex items-center gap-2">
        <span className="font-medium">{formatNumber(value)}</span>
        <span className="text-muted-foreground w-8 text-right">{pct}%</span>
      </div>
    </div>
  );
}

function MiniStat({ label, tooltip, value }: { label: string; tooltip: string; value: string }) {
  return (
    <div className="p-2 rounded bg-muted/50">
      <div className="text-sm font-semibold">{value}</div>
      <div className="flex items-center gap-1">
        <span className="text-[10px] text-muted-foreground">{label}</span>
        <InfoTooltip content={tooltip} />
      </div>
    </div>
  );
}

function MiniStatBox({ 
  label, 
  tooltip, 
  value, 
  highlight, 
  className 
}: { 
  label: string; 
  tooltip: string;
  value: string; 
  highlight?: boolean; 
  className?: string;
}) {
  return (
    <div className={cn("p-2 rounded bg-muted/50 text-center", className)}>
      <div className={cn("text-sm font-semibold", highlight && "text-amber-500")}>{value}</div>
      <div className="flex items-center justify-center gap-1">
        <span className="text-[10px] text-muted-foreground">{label}</span>
        <InfoTooltip content={tooltip} />
      </div>
    </div>
  );
}

function RelTypeRow({ label, tooltip, value, color }: { label: string; tooltip: string; value: number; color: string }) {
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className={cn("h-1.5 w-1.5 rounded-full", color)} />
      <Tooltip>
        <TooltipTrigger asChild>
          <span className="text-muted-foreground flex-1 cursor-help">{label}</span>
        </TooltipTrigger>
        <TooltipContent side="left" className="max-w-[280px] text-xs">
          {tooltip}
        </TooltipContent>
      </Tooltip>
      <span className="font-medium">{formatNumber(value)}</span>
    </div>
  );
}

function ServiceRow({ service }: { service: ServiceHealth }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <div className="flex items-center justify-between px-4 py-2 hover:bg-muted/30 transition-colors cursor-help">
          <div className="flex items-center gap-2">
            <span
              className={cn(
                "h-1.5 w-1.5 rounded-full",
                service.status === "up" ? "bg-green-500" : service.status === "degraded" ? "bg-yellow-500" : "bg-red-500"
              )}
            />
            <span className="text-sm">{service.name}</span>
            <Badge variant="outline" className="text-[10px] px-1 py-0 h-4">
              {service.type}
            </Badge>
          </div>
          <span className="text-xs text-muted-foreground">
            {service.latencyMs !== null ? `${service.latencyMs}ms` : "—"}
          </span>
        </div>
      </TooltipTrigger>
      <TooltipContent side="left" className="text-xs">
        <div className="space-y-1">
          <div className="font-medium">{service.name}</div>
          <div>Status: {service.status === "up" ? "Healthy" : service.status === "degraded" ? "Degraded" : "Down"}</div>
          {service.latencyMs !== null && <div>Response time: {service.latencyMs}ms</div>}
        </div>
      </TooltipContent>
    </Tooltip>
  );
}

function StorageRow({ label, tooltip, bytes, color }: { label: string; tooltip: string; bytes: number; color: string }) {
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className={cn("h-1.5 w-1.5 rounded-full flex-shrink-0", color)} />
      <Tooltip>
        <TooltipTrigger asChild>
          <span className="text-muted-foreground flex-1 cursor-help">{label}</span>
        </TooltipTrigger>
        <TooltipContent side="left" className="max-w-[240px] text-xs">
          {tooltip}
        </TooltipContent>
      </Tooltip>
      <span className="font-medium">{formatBytes(bytes)}</span>
    </div>
  );
}

function ExploreCard({
  title,
  description,
  href,
  icon: Icon,
  badge,
}: {
  title: string;
  description: string;
  href: string;
  icon: React.ElementType;
  badge?: string;
}) {
  return (
    <Link
      href={href}
      className="group relative p-4 rounded-lg border bg-card hover:border-primary/50 hover:shadow-sm transition-all"
    >
      <div className="flex items-start justify-between mb-2">
        <div className="flex items-center gap-2">
          <div className="p-1.5 rounded bg-primary/10">
            <Icon className="h-4 w-4 text-primary" />
          </div>
          {badge && (
            <Badge variant="secondary" className="text-[10px] px-1.5 py-0 bg-green-500/10 text-green-600 border-0">
              {badge}
            </Badge>
          )}
        </div>
        <ArrowRight className="h-4 w-4 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity" />
      </div>
      <h3 className="text-sm font-medium mb-0.5">{title}</h3>
      <p className="text-xs text-muted-foreground line-clamp-2">{description}</p>
    </Link>
  );
}

function DevResourceCard({ title, code, href }: { title: string; code: string; href: string }) {
  return (
    <Link
      href={href}
      className="group flex items-center justify-between p-3 rounded-lg border bg-card hover:border-primary/50 transition-all"
    >
      <div className="flex items-center gap-3">
        <Code className="h-4 w-4 text-muted-foreground" />
        <div>
          <div className="text-sm font-medium">{title}</div>
          <code className="text-xs text-muted-foreground font-mono">{code}</code>
        </div>
      </div>
      <ArrowRight className="h-4 w-4 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity" />
    </Link>
  );
}

function formatDuration(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  if (hours > 0) return `${hours}h ${minutes}m`;
  return `${minutes}m`;
}
