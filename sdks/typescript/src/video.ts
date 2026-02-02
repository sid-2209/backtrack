/**
 * Video Memory API
 *
 * VLM-native video memory with keyframe extraction and temporal queries.
 */

import type { HttpClient } from './http';
import type {
  BacktrackConfig,
  VideoMemoryResult,
  VideoFrame as _VideoFrame,
  VideoMoment,
  VideoContent,
  StoreVideoRequest,
  QueryVideoRequest,
} from './types';

// Re-export for external use
export type { _VideoFrame as VideoFrame };

/**
 * Helper class for creating video content.
 */
export class VideoContentHelper {
  /**
   * Create video content from a file path (Node.js only).
   */
  static async fromFile(path: string): Promise<VideoContent> {
    const fs = await import('fs').then((m) => m.promises);
    const nodePath = await import('path');

    const data = await fs.readFile(path);
    const base64 = data.toString('base64');

    const ext = nodePath.extname(path).toLowerCase();
    const mimeTypes: Record<string, string> = {
      '.mp4': 'video/mp4',
      '.webm': 'video/webm',
      '.mov': 'video/quicktime',
      '.avi': 'video/x-msvideo',
    };

    return {
      data: base64,
      mimeType: mimeTypes[ext] || 'video/mp4',
      filename: nodePath.basename(path),
    };
  }

  /**
   * Create video content from a Blob (browser).
   */
  static async fromBlob(blob: Blob, filename?: string): Promise<VideoContent> {
    const arrayBuffer = await blob.arrayBuffer();
    const base64 = btoa(
      new Uint8Array(arrayBuffer).reduce(
        (data, byte) => data + String.fromCharCode(byte),
        ''
      )
    );

    return {
      data: base64,
      mimeType: blob.type || 'video/mp4',
      filename,
    };
  }

  /**
   * Create video content from base64 string.
   */
  static fromBase64(data: string, mimeType = 'video/mp4'): VideoContent {
    return { data, mimeType };
  }
}

export class VideoMemory {
  private http: HttpClient;
  private config: BacktrackConfig;

  constructor(http: HttpClient, config: BacktrackConfig) {
    this.http = http;
    this.config = config;
  }

  /**
   * Store a video memory.
   *
   * @param request - Store request parameters
   * @returns The stored video result with keyframes
   *
   * @example
   * ```typescript
   * const video = await client.video.store({
   *   userId: 'user_123',
   *   videoContent: await VideoContentHelper.fromFile('demo.mp4'),
   *   content: 'Product demo walkthrough',
   *   extractKeyframes: true,
   * });
   * ```
   */
  async store(request: StoreVideoRequest): Promise<VideoMemoryResult> {
    // For video uploads, we need to use multipart form data
    const formData = new FormData();

    // Convert base64 to blob
    const binaryString = atob(request.videoContent.data);
    const bytes = new Uint8Array(binaryString.length);
    for (let i = 0; i < binaryString.length; i++) {
      bytes[i] = binaryString.charCodeAt(i);
    }
    const blob = new Blob([bytes], { type: request.videoContent.mimeType });

    formData.append('file', blob, request.videoContent.filename || 'video.mp4');
    formData.append('user_id', request.userId);
    formData.append('content', request.content || '');
    formData.append(
      'extract_keyframes',
      String(request.extractKeyframes ?? true)
    );
    formData.append(
      'keyframe_interval_sec',
      String(request.keyframeIntervalSec ?? 2.0)
    );

    if (request.metadata) {
      formData.append('metadata', JSON.stringify(request.metadata));
    }

    // Note: This requires the http client to handle FormData
    // For simplicity, we'll use fetch directly here
    const response = await fetch(
      `${this.config.baseUrl}/videos/process`,
      {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${this.config.apiKey}`,
        },
        body: formData,
      }
    );

    if (!response.ok) {
      const error = await response.text();
      throw new Error(`Video upload failed: ${error}`);
    }

    const data = await response.json();

    return {
      videoId: data.video_id,
      memoryId: data.memory_id,
      durationMs: data.duration_ms,
      fps: data.fps,
      width: data.width,
      height: data.height,
      keyframeCount: data.keyframe_count,
      keyframes: data.keyframes.map(
        (kf: {
          frame_number: number;
          timestamp_ms: number;
          frame_url: string;
          thumbnail_url: string;
          is_scene_change: boolean;
          scene_change_score: number;
        }) => ({
          frameNumber: kf.frame_number,
          timestampMs: kf.timestamp_ms,
          frameUrl: kf.frame_url,
          thumbnailUrl: kf.thumbnail_url,
          isSceneChange: kf.is_scene_change,
          sceneChangeScore: kf.scene_change_score,
        })
      ),
      processingTimeMs: data.processing_time_ms,
      status: data.status,
    };
  }

  /**
   * Find moments in videos matching a query.
   *
   * @param request - Query parameters
   * @returns Matching video moments
   *
   * @example
   * ```typescript
   * const moments = await client.video.findMoments({
   *   userId: 'user_123',
   *   query: 'When did the error message appear?',
   * });
   *
   * for (const moment of moments) {
   *   console.log(`Found at ${moment.timestampMs}ms`);
   * }
   * ```
   */
  async findMoments(
    request: QueryVideoRequest
  ): Promise<{ results: VideoMoment[]; queryTimeMs: number }> {
    const payload = {
      user_id: request.userId,
      query: request.query,
      video_id: request.videoId,
      top_k: request.topK || 10,
    };

    const response = await this.http.post<{
      results: Array<{
        video_id: string;
        memory_id: string;
        frame_number: number;
        timestamp_ms: number;
        frame_url: string;
        score: number;
        context?: string;
      }>;
      query_time_ms: number;
    }>('/videos/query', payload);

    return {
      results: response.results.map((r) => ({
        videoId: r.video_id,
        memoryId: r.memory_id,
        frameNumber: r.frame_number,
        timestampMs: r.timestamp_ms,
        frameUrl: r.frame_url,
        score: r.score,
        context: r.context,
      })),
      queryTimeMs: response.query_time_ms,
    };
  }

  /**
   * Get video details by ID.
   *
   * @param videoId - Video ID
   * @returns Video details with keyframes
   */
  async get(videoId: string): Promise<VideoMemoryResult> {
    const response = await this.http.get<{
      video_id: string;
      memory_id: string;
      duration_ms: number;
      fps: number;
      width: number;
      height: number;
      video_url: string;
      processing_status: string;
      keyframe_count: number;
      frames: Array<{
        frame_number: number;
        timestamp_ms: number;
        frame_url: string;
        thumbnail_url: string;
        is_keyframe: boolean;
        scene_change_score?: number;
      }>;
    }>(`/videos/${videoId}`);

    return {
      videoId: response.video_id,
      memoryId: response.memory_id,
      durationMs: response.duration_ms,
      fps: response.fps,
      width: response.width,
      height: response.height,
      keyframeCount: response.keyframe_count,
      keyframes: response.frames
        .filter((f) => f.is_keyframe)
        .map((f) => ({
          frameNumber: f.frame_number,
          timestampMs: f.timestamp_ms,
          frameUrl: f.frame_url,
          thumbnailUrl: f.thumbnail_url,
          isSceneChange: f.scene_change_score !== undefined,
          sceneChangeScore: f.scene_change_score || 0,
        })),
      processingTimeMs: 0,
      status: response.processing_status,
    };
  }

  /**
   * Get video timeline with scene changes.
   *
   * @param videoId - Video ID
   * @returns Timeline with scenes
   */
  async getTimeline(videoId: string): Promise<{
    videoId: string;
    durationMs: number;
    sceneCount: number;
    scenes: Array<{
      sceneIndex: number;
      startMs: number;
      endMs: number;
      durationMs: number;
      thumbnailUrl: string;
    }>;
  }> {
    const response = await this.http.get<{
      video_id: string;
      duration_ms: number;
      scene_count: number;
      scenes: Array<{
        scene_index: number;
        start_ms: number;
        end_ms: number;
        duration_ms: number;
        thumbnail_url: string;
      }>;
    }>(`/videos/${videoId}/timeline`);

    return {
      videoId: response.video_id,
      durationMs: response.duration_ms,
      sceneCount: response.scene_count,
      scenes: response.scenes.map((s) => ({
        sceneIndex: s.scene_index,
        startMs: s.start_ms,
        endMs: s.end_ms,
        durationMs: s.duration_ms,
        thumbnailUrl: s.thumbnail_url,
      })),
    };
  }

  /**
   * Delete a video memory.
   *
   * @param videoId - Video ID
   */
  async delete(videoId: string): Promise<void> {
    await this.http.delete(`/videos/${videoId}`);
  }
}

// Re-export helper
export { VideoContentHelper as VideoContent };
