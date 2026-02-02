/**
 * Visual Memory API
 *
 * VLM-native visual memory storage and retrieval.
 */

import type { HttpClient } from './http';
import type {
  BacktrackConfig,
  VisualMemoryResult,
  QueryResult,
  SceneGraph,
  StoreVisualRequest,
  QueryVisualRequest,
  SpatialQueryRequest,
  VisualContent,
  MemoryResult,
} from './types';

/**
 * Helper class for creating visual content.
 */
export class VisualContentHelper {
  /**
   * Create visual content from a file path (Node.js only).
   */
  static async fromFile(path: string): Promise<VisualContent> {
    const fs = await import('fs').then((m) => m.promises);
    const nodePath = await import('path');

    const data = await fs.readFile(path);
    const base64 = data.toString('base64');

    const ext = nodePath.extname(path).toLowerCase();
    const mimeTypes: Record<string, string> = {
      '.png': 'image/png',
      '.jpg': 'image/jpeg',
      '.jpeg': 'image/jpeg',
      '.gif': 'image/gif',
      '.webp': 'image/webp',
    };

    return {
      data: base64,
      mimeType: mimeTypes[ext] || 'image/png',
      filename: nodePath.basename(path),
    };
  }

  /**
   * Create visual content from a Blob (browser).
   */
  static async fromBlob(blob: Blob, filename?: string): Promise<VisualContent> {
    const arrayBuffer = await blob.arrayBuffer();
    const base64 = btoa(
      new Uint8Array(arrayBuffer).reduce(
        (data, byte) => data + String.fromCharCode(byte),
        ''
      )
    );

    return {
      data: base64,
      mimeType: blob.type || 'image/png',
      filename,
    };
  }

  /**
   * Create visual content from a URL.
   */
  static async fromUrl(url: string): Promise<VisualContent> {
    const response = await fetch(url);
    const blob = await response.blob();
    return this.fromBlob(blob);
  }

  /**
   * Create visual content from base64 string.
   */
  static fromBase64(data: string, mimeType = 'image/png'): VisualContent {
    return { data, mimeType };
  }

  /**
   * Create visual content from Uint8Array.
   */
  static fromBytes(bytes: Uint8Array, mimeType = 'image/png'): VisualContent {
    const base64 = btoa(
      bytes.reduce((data, byte) => data + String.fromCharCode(byte), '')
    );
    return { data: base64, mimeType };
  }
}

export class VisualMemory {
  private http: HttpClient;
  private config: BacktrackConfig;

  constructor(http: HttpClient, config: BacktrackConfig) {
    this.http = http;
    this.config = config;
  }

  /**
   * Store a visual memory.
   *
   * @param request - Store request parameters
   * @returns The stored memory result
   *
   * @example
   * ```typescript
   * const memory = await client.visual.store({
   *   userId: 'user_123',
   *   visualContent: await VisualContentHelper.fromFile('chart.png'),
   *   content: 'Q4 Sales Report',
   *   extractSceneGraph: true,
   * });
   * ```
   */
  async store(request: StoreVisualRequest): Promise<VisualMemoryResult> {
    const payload = {
      user_id: request.userId,
      content: request.content || '',
      visual_content: {
        data: request.visualContent.data,
        mime_type: request.visualContent.mimeType,
      },
      extract_scene_graph:
        request.extractSceneGraph ?? this.config.defaultExtractSceneGraph,
      store_multi_resolution:
        request.storeMultiResolution ?? this.config.defaultMultiResolution,
      metadata: request.metadata || {},
    };

    const response = await this.http.post<{
      memory_id: string;
      visual_content_url: string;
      embedding_generated: boolean;
      scene_graph_generated: boolean;
      object_count: number;
      processing_time_ms: number;
      scene_graph?: SceneGraph;
    }>('/visual/memories', payload);

    return {
      memoryId: response.memory_id,
      visualContentUrl: response.visual_content_url,
      embeddingGenerated: response.embedding_generated,
      sceneGraphGenerated: response.scene_graph_generated,
      objectCount: response.object_count,
      processingTimeMs: response.processing_time_ms,
      sceneGraph: response.scene_graph,
    };
  }

  /**
   * Query visual memories using text or image.
   *
   * @param request - Query parameters
   * @returns Query results
   *
   * @example
   * ```typescript
   * const results = await client.visual.query({
   *   userId: 'user_123',
   *   text: 'charts showing revenue growth',
   *   topK: 10,
   * });
   * ```
   */
  async query(request: QueryVisualRequest): Promise<QueryResult> {
    const payload: Record<string, unknown> = {
      user_id: request.userId,
      limit: request.topK || 10,
      score_threshold: request.minSimilarity || 0.0,
      include_objects: false,
      include_scene_graph: request.includeSceneGraph || false,
    };

    if (request.text) {
      payload.query = request.text;
    }

    if (request.referenceImage) {
      payload.image_base64 = request.referenceImage.data;
    }

    if (request.metadataFilter) {
      payload.metadata_filter = request.metadataFilter;
    }

    const response = await this.http.post<{
      results: Array<{
        memory_id: string;
        score: number;
        visual_content_url?: string;
        content?: string;
        object_count: number;
        has_scene_graph: boolean;
        created_at?: string;
        metadata?: Record<string, unknown>;
      }>;
      total: number;
      query_time_ms: number;
      query_type: string;
    }>('/visual/query', payload);

    return {
      results: response.results.map((r) => ({
        memoryId: r.memory_id,
        score: r.score,
        visualContentUrl: r.visual_content_url,
        content: r.content,
        objectCount: r.object_count,
        hasSceneGraph: r.has_scene_graph,
        createdAt: r.created_at,
        metadata: r.metadata,
      })),
      total: response.total,
      queryTimeMs: response.query_time_ms,
      queryType: response.query_type,
    };
  }

  /**
   * Query using spatial/scene graph relationships.
   *
   * @param request - Spatial query parameters
   * @returns Query results
   *
   * @example
   * ```typescript
   * const results = await client.visual.spatialQuery({
   *   userId: 'user_123',
   *   find: 'bar chart',
   *   relationship: 'left_of',
   *   target: 'legend',
   * });
   * ```
   */
  async spatialQuery(request: SpatialQueryRequest): Promise<QueryResult> {
    const payload = {
      user_id: request.userId,
      subject: request.find,
      relation: request.relationship,
      target: request.target,
      attributes: request.attributes,
      limit: request.topK || 20,
    };

    const response = await this.http.post<{
      results: Array<{
        memory_id: string;
        score: number;
        visual_content_url?: string;
        content?: string;
        object_count: number;
        has_scene_graph: boolean;
        created_at?: string;
        metadata?: Record<string, unknown>;
      }>;
      total: number;
      query_time_ms: number;
      query_type: string;
    }>('/visual/spatial-query', payload);

    return {
      results: response.results.map((r) => ({
        memoryId: r.memory_id,
        score: r.score,
        visualContentUrl: r.visual_content_url,
        content: r.content,
        objectCount: r.object_count,
        hasSceneGraph: r.has_scene_graph,
        createdAt: r.created_at,
        metadata: r.metadata,
      })),
      total: response.total,
      queryTimeMs: response.query_time_ms,
      queryType: response.query_type,
    };
  }

  /**
   * Find visually similar memories.
   *
   * @param userId - User ID
   * @param referenceImage - Reference image for similarity search
   * @param topK - Number of results to return
   * @param minSimilarity - Minimum similarity threshold
   * @returns Similar memories
   */
  async findSimilar(
    userId: string,
    referenceImage: VisualContent,
    topK = 10,
    minSimilarity = 0.5
  ): Promise<MemoryResult[]> {
    const result = await this.query({
      userId,
      referenceImage,
      topK,
      minSimilarity,
    });
    return result.results;
  }

  /**
   * Get a memory by ID.
   *
   * @param memoryId - Memory ID
   * @returns Memory details
   */
  async get(memoryId: string): Promise<MemoryResult> {
    const response = await this.http.get<{
      memory_id: string;
      score: number;
      visual_content_url?: string;
      content?: string;
      object_count: number;
      has_scene_graph: boolean;
      created_at?: string;
      metadata?: Record<string, unknown>;
    }>(`/visual/memories/${memoryId}`);

    return {
      memoryId: response.memory_id,
      score: response.score,
      visualContentUrl: response.visual_content_url,
      content: response.content,
      objectCount: response.object_count,
      hasSceneGraph: response.has_scene_graph,
      createdAt: response.created_at,
      metadata: response.metadata,
    };
  }

  /**
   * Get scene graph for a memory.
   *
   * @param memoryId - Memory ID
   * @returns Scene graph
   */
  async getSceneGraph(memoryId: string): Promise<SceneGraph | null> {
    const response = await this.http.get<{
      scene_graph?: SceneGraph;
    }>(`/visual/memories/${memoryId}/scene-graph`);

    return response.scene_graph || null;
  }

  /**
   * Delete a memory.
   *
   * @param memoryId - Memory ID
   */
  async delete(memoryId: string): Promise<void> {
    await this.http.delete(`/visual/memories/${memoryId}`);
  }
}

// Re-export helper
export { VisualContentHelper as VisualContent };
