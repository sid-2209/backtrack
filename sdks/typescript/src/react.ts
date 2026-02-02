/**
 * Backtrack React Hooks
 *
 * React hooks for visual memory queries.
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import type {
  QueryResult,
  MemoryResult,
  VideoMoment,
  QueryVisualRequest,
  QueryVideoRequest,
} from './types';
import type { BacktrackClient } from './client';

// Context for providing client instance
export { createBacktrackContext, useBacktrack } from './react-context';

/**
 * Hook state for async operations.
 */
interface AsyncState<T> {
  data: T | null;
  isLoading: boolean;
  error: Error | null;
}

/**
 * Hook for visual memory queries.
 *
 * @example
 * ```tsx
 * function SearchResults() {
 *   const { data, isLoading, error, refetch } = useVisualMemory(client, {
 *     userId: 'user_123',
 *     text: 'charts with revenue data',
 *     topK: 10,
 *   });
 *
 *   if (isLoading) return <Spinner />;
 *   if (error) return <Error message={error.message} />;
 *
 *   return (
 *     <div>
 *       {data?.results.map(result => (
 *         <MemoryCard key={result.memoryId} memory={result} />
 *       ))}
 *     </div>
 *   );
 * }
 * ```
 */
export function useVisualMemory(
  client: BacktrackClient,
  request: QueryVisualRequest,
  options?: { enabled?: boolean }
): AsyncState<QueryResult> & { refetch: () => void } {
  const [state, setState] = useState<AsyncState<QueryResult>>({
    data: null,
    isLoading: false,
    error: null,
  });

  const requestRef = useRef(request);
  requestRef.current = request;

  const enabled = options?.enabled ?? true;

  const fetchData = useCallback(async () => {
    if (!enabled) return;

    setState((prev) => ({ ...prev, isLoading: true, error: null }));

    try {
      const result = await client.visual.query(requestRef.current);
      setState({ data: result, isLoading: false, error: null });
    } catch (err) {
      setState({
        data: null,
        isLoading: false,
        error: err instanceof Error ? err : new Error('Unknown error'),
      });
    }
  }, [client, enabled]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  return { ...state, refetch: fetchData };
}

/**
 * Hook for visual similarity search.
 *
 * @example
 * ```tsx
 * function SimilarImages({ referenceImage }) {
 *   const { similar, isSearching } = useVisualSimilarity(client, {
 *     userId: 'user_123',
 *     referenceImage,
 *     minSimilarity: 0.7,
 *   });
 *
 *   return <ImageGrid images={similar} loading={isSearching} />;
 * }
 * ```
 */
export function useVisualSimilarity(
  client: BacktrackClient,
  request: QueryVisualRequest
): { similar: MemoryResult[]; isSearching: boolean; error: Error | null } {
  const [similar, setSimilar] = useState<MemoryResult[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  useEffect(() => {
    if (!request.referenceImage) {
      setSimilar([]);
      return;
    }

    const search = async () => {
      setIsSearching(true);
      setError(null);

      try {
        const result = await client.visual.query(request);
        setSimilar(result.results);
      } catch (err) {
        setError(err instanceof Error ? err : new Error('Search failed'));
        setSimilar([]);
      } finally {
        setIsSearching(false);
      }
    };

    search();
  }, [client, request.referenceImage?.data, request.userId]);

  return { similar, isSearching, error };
}

/**
 * Hook for spatial queries using scene graphs.
 *
 * @example
 * ```tsx
 * function SpatialSearch() {
 *   const { data, isLoading } = useSpatialQuery(client, {
 *     userId: 'user_123',
 *     find: 'button',
 *     relationship: 'inside',
 *     target: 'dialog',
 *   });
 *
 *   return <ResultsList results={data?.results || []} />;
 * }
 * ```
 */
export function useSpatialQuery(
  client: BacktrackClient,
  request: {
    userId: string;
    find: string;
    relationship?: string;
    target?: string;
    topK?: number;
  }
): AsyncState<QueryResult> {
  const [state, setState] = useState<AsyncState<QueryResult>>({
    data: null,
    isLoading: false,
    error: null,
  });

  useEffect(() => {
    const fetch = async () => {
      setState((prev) => ({ ...prev, isLoading: true }));

      try {
        const result = await client.visual.spatialQuery(request);
        setState({ data: result, isLoading: false, error: null });
      } catch (err) {
        setState({
          data: null,
          isLoading: false,
          error: err instanceof Error ? err : new Error('Query failed'),
        });
      }
    };

    fetch();
  }, [client, request.userId, request.find, request.relationship, request.target]);

  return state;
}

/**
 * Hook for video moment queries.
 *
 * @example
 * ```tsx
 * function VideoSearch({ videoId }) {
 *   const [query, setQuery] = useState('');
 *   const { moments, isSearching } = useVideoMoments(client, {
 *     userId: 'user_123',
 *     query,
 *     videoId,
 *   });
 *
 *   return (
 *     <div>
 *       <SearchInput value={query} onChange={setQuery} />
 *       <MomentsList moments={moments} loading={isSearching} />
 *     </div>
 *   );
 * }
 * ```
 */
export function useVideoMoments(
  client: BacktrackClient,
  request: QueryVideoRequest
): { moments: VideoMoment[]; isSearching: boolean; error: Error | null } {
  const [moments, setMoments] = useState<VideoMoment[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  useEffect(() => {
    if (!request.query) {
      setMoments([]);
      return;
    }

    const search = async () => {
      setIsSearching(true);
      setError(null);

      try {
        const result = await client.video.findMoments(request);
        setMoments(result.results);
      } catch (err) {
        setError(err instanceof Error ? err : new Error('Search failed'));
        setMoments([]);
      } finally {
        setIsSearching(false);
      }
    };

    // Debounce
    const timeout = setTimeout(search, 300);
    return () => clearTimeout(timeout);
  }, [client, request.query, request.userId, request.videoId]);

  return { moments, isSearching, error };
}

/**
 * Hook for storing visual memories.
 *
 * @example
 * ```tsx
 * function UploadForm() {
 *   const { store, isStoring, error, lastResult } = useVisualStore(client);
 *
 *   const handleUpload = async (file: File) => {
 *     const content = await VisualContent.fromBlob(file);
 *     await store({
 *       userId: 'user_123',
 *       visualContent: content,
 *       extractSceneGraph: true,
 *     });
 *   };
 *
 *   return <DropZone onDrop={handleUpload} loading={isStoring} />;
 * }
 * ```
 */
export function useVisualStore(client: BacktrackClient): {
  store: (request: {
    userId: string;
    visualContent: { data: string; mimeType: string };
    content?: string;
    extractSceneGraph?: boolean;
    metadata?: Record<string, unknown>;
  }) => Promise<void>;
  isStoring: boolean;
  error: Error | null;
  lastResult: MemoryResult | null;
} {
  const [isStoring, setIsStoring] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [lastResult, setLastResult] = useState<MemoryResult | null>(null);

  const store = useCallback(
    async (request: {
      userId: string;
      visualContent: { data: string; mimeType: string };
      content?: string;
      extractSceneGraph?: boolean;
      metadata?: Record<string, unknown>;
    }) => {
      setIsStoring(true);
      setError(null);

      try {
        const result = await client.visual.store(request);
        setLastResult({
          memoryId: result.memoryId,
          score: 1.0,
          visualContentUrl: result.visualContentUrl,
          objectCount: result.objectCount,
          hasSceneGraph: result.sceneGraphGenerated,
        });
      } catch (err) {
        setError(err instanceof Error ? err : new Error('Store failed'));
        throw err;
      } finally {
        setIsStoring(false);
      }
    },
    [client]
  );

  return { store, isStoring, error, lastResult };
}
