/**
 * Backtrack Client
 *
 * Main entry point for the Backtrack TypeScript SDK.
 *
 * @example
 * ```typescript
 * import { BacktrackClient } from '@backtrack/sdk';
 *
 * const client = new BacktrackClient({ apiKey: 'bt_...' });
 *
 * // Store visual memory
 * const memory = await client.visual.store({
 *   userId: 'user_123',
 *   visualContent: await VisualContent.fromFile('image.png'),
 *   extractSceneGraph: true,
 * });
 *
 * // Query memories
 * const results = await client.visual.query({
 *   userId: 'user_123',
 *   text: 'Find charts with declining trends',
 * });
 * ```
 */

import { HttpClient } from './http';
import { VisualMemory } from './visual';
import { VideoMemory } from './video';
import { AttentionCapture } from './attention';
import type { BacktrackConfig } from './types';

export class BacktrackClient {
  private config: BacktrackConfig;
  private httpClient: HttpClient;
  private _visual?: VisualMemory;
  private _video?: VideoMemory;
  private _attention?: AttentionCapture;

  /**
   * Create a new Backtrack client.
   *
   * @param config - Client configuration
   * @param config.apiKey - Your Backtrack API key (required)
   * @param config.baseUrl - Override the API base URL (optional)
   * @param config.timeout - Request timeout in milliseconds (default: 30000)
   */
  constructor(config: BacktrackConfig) {
    if (!config.apiKey) {
      throw new Error(
        'API key required. Pass apiKey in config or set BACKTRACK_API_KEY env var.'
      );
    }

    this.config = {
      baseUrl: 'https://api.backtrack.ai/v1',
      timeout: 30000,
      defaultExtractSceneGraph: true,
      defaultMultiResolution: true,
      ...config,
    };

    this.httpClient = new HttpClient(this.config);
  }

  /**
   * Access visual memory APIs.
   *
   * @example
   * ```typescript
   * const memory = await client.visual.store({
   *   userId: 'user_123',
   *   visualContent: imageContent,
   * });
   * ```
   */
  get visual(): VisualMemory {
    if (!this._visual) {
      this._visual = new VisualMemory(this.httpClient, this.config);
    }
    return this._visual;
  }

  /**
   * Access video memory APIs.
   *
   * @example
   * ```typescript
   * const video = await client.video.store({
   *   userId: 'user_123',
   *   videoContent: videoContent,
   * });
   * ```
   */
  get video(): VideoMemory {
    if (!this._video) {
      this._video = new VideoMemory(this.httpClient, this.config);
    }
    return this._video;
  }

  /**
   * Access attention capture APIs.
   *
   * @example
   * ```typescript
   * const attention = await client.attention.capture({
   *   memoryId: 'mem_123',
   *   model: 'gpt-4o',
   *   attentionData: base64AttentionData,
   * });
   * ```
   */
  get attention(): AttentionCapture {
    if (!this._attention) {
      this._attention = new AttentionCapture(this.httpClient, this.config);
    }
    return this._attention;
  }

  /**
   * Get the API base URL.
   */
  get baseUrl(): string {
    return this.config.baseUrl!;
  }
}

/**
 * Create a Backtrack client from environment variables.
 *
 * Reads BACKTRACK_API_KEY and BACKTRACK_BASE_URL from environment.
 *
 * @example
 * ```typescript
 * const client = BacktrackClient.fromEnv();
 * ```
 */
export function createClientFromEnv(): BacktrackClient {
  const apiKey = process.env.BACKTRACK_API_KEY;
  const baseUrl = process.env.BACKTRACK_BASE_URL;

  if (!apiKey) {
    throw new Error('BACKTRACK_API_KEY environment variable not set');
  }

  return new BacktrackClient({ apiKey, baseUrl });
}
