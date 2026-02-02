# @backtrack/sdk

TypeScript SDK for Backtrack - Enterprise Memory Layer for Vision Language AI Agents.

## Installation

```bash
npm install @backtrack/sdk
# or
yarn add @backtrack/sdk
# or
pnpm add @backtrack/sdk
```

## Quick Start

```typescript
import { BacktrackClient, VisualContent } from '@backtrack/sdk';

// Initialize client
const client = new BacktrackClient({ apiKey: 'bt_...' });

// Store visual memory
const memory = await client.visual.store({
  userId: 'user_123',
  visualContent: await VisualContent.fromFile('chart.png'),
  content: 'Q4 Sales Report',
  extractSceneGraph: true,
});

// Query memories
const results = await client.visual.query({
  userId: 'user_123',
  text: 'Find charts with declining trends',
  topK: 10,
});

console.log(`Found ${results.total} results`);
for (const result of results.results) {
  console.log(`Memory: ${result.memoryId}, Score: ${result.score}`);
}
```

## Features

### Visual Memory

```typescript
// Store visual memory
const memory = await client.visual.store({
  userId: 'user_123',
  visualContent: await VisualContent.fromFile('image.png'),
  extractSceneGraph: true,
  metadata: { category: 'reports' },
});

// Cross-modal query (text → visual)
const results = await client.visual.query({
  userId: 'user_123',
  text: 'dashboards with pie charts',
});

// Spatial query using scene graphs
const spatial = await client.visual.spatialQuery({
  userId: 'user_123',
  find: 'button',
  relationship: 'inside',
  target: 'dialog',
});

// Visual similarity search
const similar = await client.visual.findSimilar(
  'user_123',
  referenceImage,
  10,
  0.8
);
```

### Video Memory

```typescript
// Store video memory
const video = await client.video.store({
  userId: 'user_123',
  videoContent: await VideoContent.fromFile('demo.mp4'),
  extractKeyframes: true,
  keyframeIntervalSec: 2.0,
});

console.log(`Extracted ${video.keyframeCount} keyframes`);

// Find moments in video
const moments = await client.video.findMoments({
  userId: 'user_123',
  query: 'When did the error message appear?',
});

for (const moment of moments.results) {
  console.log(`Found at ${moment.timestampMs}ms: ${moment.frameUrl}`);
}

// Get video timeline
const timeline = await client.video.getTimeline(video.videoId);
console.log(`${timeline.sceneCount} scenes detected`);
```

### Attention Capture

```typescript
// Capture VLM attention pattern
const attention = await client.attention.capture({
  memoryId: 'mem_123',
  model: 'gpt-4o',
  attentionData: base64AttentionWeights,
  taskContext: 'Analyzing quarterly sales chart',
});

console.log(`Heatmap: ${attention.heatmapUrl}`);
console.log(`Saliency regions: ${attention.saliencyRegions.length}`);

// Find similar attention patterns
const similar = await client.attention.findSimilar({
  attentionEmbedding: attention.attentionEmbedding,
  topK: 5,
});
```

## React Hooks

```tsx
import { useVisualMemory, useVisualSimilarity, useVideoMoments } from '@backtrack/sdk/react';

// Visual memory query
function SearchResults({ client }) {
  const { data, isLoading, error } = useVisualMemory(client, {
    userId: 'user_123',
    text: 'charts with revenue data',
  });

  if (isLoading) return <Spinner />;
  if (error) return <Error message={error.message} />;

  return (
    <div>
      {data?.results.map(result => (
        <MemoryCard key={result.memoryId} memory={result} />
      ))}
    </div>
  );
}

// Visual similarity
function SimilarImages({ client, referenceImage }) {
  const { similar, isSearching } = useVisualSimilarity(client, {
    userId: 'user_123',
    referenceImage,
  });

  return <ImageGrid images={similar} loading={isSearching} />;
}

// Video moments
function VideoSearch({ client, videoId }) {
  const [query, setQuery] = useState('');
  const { moments, isSearching } = useVideoMoments(client, {
    userId: 'user_123',
    query,
    videoId,
  });

  return (
    <div>
      <SearchInput value={query} onChange={setQuery} />
      <MomentsList moments={moments} loading={isSearching} />
    </div>
  );
}
```

## Content Helpers

### VisualContent

```typescript
// From file (Node.js)
const content = await VisualContent.fromFile('image.png');

// From blob (Browser)
const content = await VisualContent.fromBlob(file);

// From URL
const content = await VisualContent.fromUrl('https://example.com/image.png');

// From base64
const content = VisualContent.fromBase64(base64Data, 'image/png');

// From bytes
const content = VisualContent.fromBytes(uint8Array);
```

### VideoContent

```typescript
// From file (Node.js)
const content = await VideoContent.fromFile('video.mp4');

// From blob (Browser)
const content = await VideoContent.fromBlob(file);
```

## Configuration

```typescript
const client = new BacktrackClient({
  apiKey: 'bt_...', // Required
  baseUrl: 'https://api.backtrack.ai/v1', // Optional
  timeout: 30000, // Optional, in ms
  defaultExtractSceneGraph: true, // Optional
  defaultMultiResolution: true, // Optional
});
```

## Environment Variables

```bash
BACKTRACK_API_KEY=bt_...
BACKTRACK_BASE_URL=https://api.backtrack.ai/v1
```

```typescript
import { createClientFromEnv } from '@backtrack/sdk';

const client = createClientFromEnv();
```

## Error Handling

```typescript
import { BacktrackError } from '@backtrack/sdk';

try {
  const result = await client.visual.query({ ... });
} catch (error) {
  if (error instanceof BacktrackError) {
    console.log(`Status: ${error.statusCode}`);
    console.log(`Message: ${error.message}`);
  }
}
```

## License

Apache-2.0
