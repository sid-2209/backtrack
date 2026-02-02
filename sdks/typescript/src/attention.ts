/**
 * Attention Capture API
 *
 * Capture and store VLM attention patterns.
 */

import type { HttpClient } from './http';
import type {
  BacktrackConfig,
  AttentionMap,
  SaliencyRegion,
  CaptureAttentionRequest,
  AttentionQueryRequest,
} from './types';

export class AttentionCapture {
  private http: HttpClient;

  constructor(http: HttpClient, _config: BacktrackConfig) {
    this.http = http;
    // Config available for future use
  }

  /**
   * Capture VLM attention pattern and store it.
   *
   * @param request - Capture request parameters
   * @returns The stored attention map
   *
   * @example
   * ```typescript
   * const attention = await client.attention.capture({
   *   memoryId: 'mem_123',
   *   model: 'gpt-4o',
   *   attentionData: base64AttentionWeights,
   *   taskContext: 'Analyzing quarterly sales chart',
   * });
   * ```
   */
  async capture(request: CaptureAttentionRequest): Promise<AttentionMap> {
    const payload = {
      memory_id: request.memoryId,
      model: request.model,
      attention_data: request.attentionData,
      image_base64: request.imageBase64,
      task_context: request.taskContext,
    };

    const response = await this.http.post<{
      attention_id: string;
      memory_id: string;
      model: string;
      heatmap_url: string;
      attention_embedding: number[];
      saliency_regions: Array<{
        x: number;
        y: number;
        width: number;
        height: number;
        score: number;
        label?: string;
      }>;
      processing_time_ms: number;
    }>('/attention/capture', payload);

    return {
      id: response.attention_id,
      memoryId: response.memory_id,
      model: response.model,
      heatmapUrl: response.heatmap_url,
      attentionEmbedding: response.attention_embedding,
      saliencyRegions: response.saliency_regions,
      createdAt: new Date().toISOString(),
    };
  }

  /**
   * Find memories with similar attention patterns.
   *
   * @param request - Query parameters
   * @returns Similar attention patterns
   *
   * @example
   * ```typescript
   * const similar = await client.attention.findSimilar({
   *   attentionEmbedding: currentAttention.attentionEmbedding,
   *   topK: 5,
   * });
   * ```
   */
  async findSimilar(
    request: AttentionQueryRequest
  ): Promise<{ results: AttentionMap[]; queryTimeMs: number }> {
    const payload = {
      attention_embedding: request.attentionEmbedding,
      top_k: request.topK || 10,
      model_filter: request.modelFilter,
    };

    const response = await this.http.post<{
      results: Array<{
        attention_id: string;
        memory_id: string;
        model: string;
        similarity: number;
        heatmap_url: string;
        saliency_regions: SaliencyRegion[];
      }>;
      query_time_ms: number;
    }>('/attention/query', payload);

    return {
      results: response.results.map((r) => ({
        id: r.attention_id,
        memoryId: r.memory_id,
        model: r.model,
        heatmapUrl: r.heatmap_url,
        attentionEmbedding: [],
        saliencyRegions: r.saliency_regions,
        createdAt: '',
      })),
      queryTimeMs: response.query_time_ms,
    };
  }

  /**
   * Get attention map by ID.
   *
   * @param attentionId - Attention map ID
   * @returns Attention map details
   */
  async get(attentionId: string): Promise<AttentionMap> {
    const response = await this.http.get<{
      attention_id: string;
      memory_id: string;
      model: string;
      heatmap_url: string;
      saliency_regions: SaliencyRegion[];
      task_context?: string;
      created_at: string;
    }>(`/attention/${attentionId}`);

    return {
      id: response.attention_id,
      memoryId: response.memory_id,
      model: response.model,
      heatmapUrl: response.heatmap_url,
      attentionEmbedding: [],
      saliencyRegions: response.saliency_regions,
      taskContext: response.task_context,
      createdAt: response.created_at,
    };
  }

  /**
   * Get all attention maps for a memory.
   *
   * @param memoryId - Memory ID
   * @returns List of attention maps
   */
  async getByMemory(memoryId: string): Promise<AttentionMap[]> {
    const response = await this.http.get<{
      memory_id: string;
      attention_maps: Array<{
        attention_id: string;
        model: string;
        heatmap_url: string;
        saliency_regions: SaliencyRegion[];
        task_context?: string;
        created_at: string;
      }>;
    }>(`/attention/memory/${memoryId}`);

    return response.attention_maps.map((a) => ({
      id: a.attention_id,
      memoryId: memoryId,
      model: a.model,
      heatmapUrl: a.heatmap_url,
      attentionEmbedding: [],
      saliencyRegions: a.saliency_regions,
      taskContext: a.task_context,
      createdAt: a.created_at,
    }));
  }
}
