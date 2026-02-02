/**
 * Backtrack TypeScript SDK
 *
 * Enterprise Memory Layer for Vision Language AI Agents
 *
 * @packageDocumentation
 */

export { BacktrackClient } from './client';
export { VisualMemory } from './visual';
export { VideoMemory } from './video';
export { AttentionCapture } from './attention';

export type {
  BacktrackConfig,
  Memory,
  VisualMemoryResult,
  QueryResult,
  MemoryResult,
  SceneGraph,
  SceneNode,
  SceneEdge,
  BoundingBox,
  AttentionMap,
  SaliencyRegion,
  VideoMemoryResult,
  VideoFrame,
  VideoMoment,
  VisualContent,
  VideoContent,
} from './types';
