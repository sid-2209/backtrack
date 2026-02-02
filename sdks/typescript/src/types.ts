/**
 * Backtrack SDK Types
 */

export interface BacktrackConfig {
  apiKey: string;
  baseUrl?: string;
  timeout?: number;
  defaultExtractSceneGraph?: boolean;
  defaultMultiResolution?: boolean;
}

export interface Memory {
  id: string;
  userId: string;
  content?: string;
  visualContentUrl?: string;
  hasSceneGraph: boolean;
  hasAttentionMap: boolean;
  metadata?: Record<string, unknown>;
  createdAt: string;
  updatedAt: string;
}

export interface BoundingBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface SceneNode {
  id: string;
  label: string;
  bbox: BoundingBox;
  confidence: number;
  nodeType: string;
  textContent?: string;
  attributes?: Record<string, unknown>;
}

export interface SceneEdge {
  sourceId: string;
  targetId: string;
  relation: string;
  confidence: number;
}

export interface SceneGraph {
  id: string;
  memoryId?: string;
  nodes: SceneNode[];
  edges: SceneEdge[];
  imageWidth: number;
  imageHeight: number;
}

export interface SaliencyRegion {
  x: number;
  y: number;
  width: number;
  height: number;
  score: number;
  label?: string;
}

export interface AttentionMap {
  id: string;
  memoryId: string;
  model: string;
  heatmapUrl: string;
  attentionEmbedding: number[];
  saliencyRegions: SaliencyRegion[];
  taskContext?: string;
  createdAt: string;
}

export interface VisualMemoryResult {
  memoryId: string;
  visualContentUrl: string;
  embeddingGenerated: boolean;
  sceneGraphGenerated: boolean;
  objectCount: number;
  processingTimeMs: number;
  sceneGraph?: SceneGraph;
}

export interface MemoryResult {
  memoryId: string;
  score: number;
  visualContentUrl?: string;
  content?: string;
  objectCount: number;
  hasSceneGraph: boolean;
  createdAt?: string;
  metadata?: Record<string, unknown>;
}

export interface QueryResult {
  results: MemoryResult[];
  total: number;
  queryTimeMs: number;
  queryType: string;
}

export interface VideoFrame {
  frameNumber: number;
  timestampMs: number;
  frameUrl: string;
  thumbnailUrl: string;
  isSceneChange: boolean;
  sceneChangeScore: number;
}

export interface VideoMemoryResult {
  videoId: string;
  memoryId: string;
  durationMs: number;
  fps: number;
  width: number;
  height: number;
  keyframeCount: number;
  keyframes: VideoFrame[];
  processingTimeMs: number;
  status: string;
}

export interface VideoMoment {
  videoId: string;
  memoryId: string;
  frameNumber: number;
  timestampMs: number;
  frameUrl: string;
  score: number;
  context?: string;
}

export interface VisualContent {
  data: string; // Base64 encoded
  mimeType: string;
  filename?: string;
}

export interface VideoContent {
  data: string; // Base64 encoded
  mimeType: string;
  filename?: string;
}

// Request/Response types
export interface StoreVisualRequest {
  userId: string;
  visualContent: VisualContent;
  content?: string;
  extractSceneGraph?: boolean;
  storeMultiResolution?: boolean;
  attentionMap?: string;
  metadata?: Record<string, unknown>;
}

export interface QueryVisualRequest {
  userId: string;
  text?: string;
  referenceImage?: VisualContent;
  topK?: number;
  minSimilarity?: number;
  includeSceneGraph?: boolean;
  includeAttention?: boolean;
  metadataFilter?: Record<string, unknown>;
}

export interface SpatialQueryRequest {
  userId: string;
  find: string;
  relationship?: string;
  target?: string;
  attributes?: Record<string, unknown>;
  topK?: number;
}

export interface StoreVideoRequest {
  userId: string;
  videoContent: VideoContent;
  content?: string;
  extractKeyframes?: boolean;
  keyframeIntervalSec?: number;
  trackObjects?: boolean;
  metadata?: Record<string, unknown>;
}

export interface QueryVideoRequest {
  userId: string;
  query: string;
  videoId?: string;
  topK?: number;
}

export interface CaptureAttentionRequest {
  memoryId: string;
  model: string;
  attentionData: string;
  imageBase64?: string;
  taskContext?: string;
}

export interface AttentionQueryRequest {
  attentionEmbedding: number[];
  topK?: number;
  modelFilter?: string;
}
