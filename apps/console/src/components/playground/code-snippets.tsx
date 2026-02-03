"use client";

import * as React from "react";
import { Copy, Check, Terminal } from "lucide-react";
import { cn } from "@/lib/utils";

// ============================================================================
// Types
// ============================================================================

type Language = "python" | "typescript" | "curl";

interface CodeSnippet {
    title: string;
    description?: string;
    python: string;
    typescript: string;
    curl: string;
}

interface CodeSnippetGeneratorProps {
    snippets: CodeSnippet[];
    defaultLanguage?: Language;
    className?: string;
}

// ============================================================================
// Code Snippets for Different Playground Operations
// ============================================================================

export const PLAYGROUND_SNIPPETS: Record<string, CodeSnippet> = {
    storeMemory: {
        title: "Store Visual Memory",
        description: "Upload an image and extract scene graph with VLM embeddings",
        python: `from backtrack import BacktrackClient

client = BacktrackClient(api_key="your_api_key")

# Store a visual memory from file
memory = client.memories.store(
    image_path="./screenshot.png",
    content="Dashboard showing Q4 revenue metrics",
    generate_scene_graph=True
)

print(f"Stored memory: {memory.id}")
print(f"Scene graph nodes: {len(memory.scene_graph.nodes)}")`,
        typescript: `import { BacktrackClient } from "@backtrack/sdk";

const client = new BacktrackClient({ apiKey: "your_api_key" });

// Store a visual memory from file
const memory = await client.memories.store({
  imagePath: "./screenshot.png",
  content: "Dashboard showing Q4 revenue metrics",
  generateSceneGraph: true,
});

console.log(\`Stored memory: \${memory.id}\`);
console.log(\`Scene graph nodes: \${memory.sceneGraph.nodes.length}\`);`,
        curl: `curl -X POST https://api.backtrack.dev/v1/memories \\
  -H "Authorization: Bearer your_api_key" \\
  -H "Content-Type: application/json" \\
  -d '{
    "image_base64": "<base64_encoded_image>",
    "content": "Dashboard showing Q4 revenue metrics",
    "generate_scene_graph": true
  }'`,
    },
    textQuery: {
        title: "Text → Visual Query",
        description: "Find images using natural language descriptions",
        python: `from backtrack import BacktrackClient

client = BacktrackClient(api_key="your_api_key")

# Cross-modal text to visual search
results = client.query.text(
    query="Find charts showing revenue growth",
    limit=10,
    include_scene_graph=True
)

for result in results:
    print(f"Memory: {result.memory_id}, Score: {result.score:.2f}")`,
        typescript: `import { BacktrackClient } from "@backtrack/sdk";

const client = new BacktrackClient({ apiKey: "your_api_key" });

// Cross-modal text to visual search
const results = await client.query.text({
  query: "Find charts showing revenue growth",
  limit: 10,
  includeSceneGraph: true,
});

results.forEach((result) => {
  console.log(\`Memory: \${result.memoryId}, Score: \${result.score.toFixed(2)}\`);
});`,
        curl: `curl -X POST https://api.backtrack.dev/v1/query/text \\
  -H "Authorization: Bearer your_api_key" \\
  -H "Content-Type: application/json" \\
  -d '{
    "query": "Find charts showing revenue growth",
    "limit": 10,
    "include_scene_graph": true
  }'`,
    },
    imageQuery: {
        title: "Visual Similarity Search",
        description: "Find similar images using image-to-image embedding comparison",
        python: `from backtrack import BacktrackClient

client = BacktrackClient(api_key="your_api_key")

# Find visually similar images
results = client.query.image(
    image_path="./reference_chart.png",
    limit=10
)

for result in results:
    print(f"Similar: {result.memory_id}, Similarity: {result.score:.2f}")`,
        typescript: `import { BacktrackClient } from "@backtrack/sdk";

const client = new BacktrackClient({ apiKey: "your_api_key" });

// Find visually similar images
const results = await client.query.image({
  imagePath: "./reference_chart.png",
  limit: 10,
});

results.forEach((result) => {
  console.log(\`Similar: \${result.memoryId}, Similarity: \${result.score.toFixed(2)}\`);
});`,
        curl: `curl -X POST https://api.backtrack.dev/v1/query/image \\
  -H "Authorization: Bearer your_api_key" \\
  -H "Content-Type: application/json" \\
  -d '{
    "image_base64": "<base64_encoded_image>",
    "limit": 10
  }'`,
    },
    spatialQuery: {
        title: "Spatial Reasoning Query",
        description: "Query based on object relationships in scene graphs",
        python: `from backtrack import BacktrackClient

client = BacktrackClient(api_key="your_api_key")

# Query using spatial relationships
results = client.query.spatial(
    subject="chart",
    relation="left_of",
    target="table",
    limit=10
)

for result in results:
    print(f"Found: {result.memory_id}")
    for edge in result.scene_graph.edges:
        print(f"  {edge.source} --{edge.relation}--> {edge.target}")`,
        typescript: `import { BacktrackClient } from "@backtrack/sdk";

const client = new BacktrackClient({ apiKey: "your_api_key" });

// Query using spatial relationships
const results = await client.query.spatial({
  subject: "chart",
  relation: "left_of",
  target: "table",
  limit: 10,
});

results.forEach((result) => {
  console.log(\`Found: \${result.memoryId}\`);
  result.sceneGraph.edges.forEach((edge) => {
    console.log(\`  \${edge.source} --\${edge.relation}--> \${edge.target}\`);
  });
});`,
        curl: `curl -X POST https://api.backtrack.dev/v1/query/spatial \\
  -H "Authorization: Bearer your_api_key" \\
  -H "Content-Type: application/json" \\
  -d '{
    "subject": "chart",
    "relation": "left_of",
    "target": "table",
    "limit": 10
  }'`,
    },
    processVideo: {
        title: "Process Video",
        description: "Extract keyframes and create searchable video memories",
        python: `from backtrack import BacktrackClient

client = BacktrackClient(api_key="your_api_key")

# Process video and extract keyframes
video = client.videos.process(
    video_path="./meeting_recording.mp4",
    keyframe_interval_sec=2.0,
    extract_scene_graphs=True
)

print(f"Video ID: {video.id}")
print(f"Duration: {video.duration_sec}s")
print(f"Keyframes: {len(video.keyframes)}")

# Search for moments in the video
moments = client.videos.query(
    video_id=video.id,
    query="when the presenter shows the slide"
)`,
        typescript: `import { BacktrackClient } from "@backtrack/sdk";

const client = new BacktrackClient({ apiKey: "your_api_key" });

// Process video and extract keyframes
const video = await client.videos.process({
  videoPath: "./meeting_recording.mp4",
  keyframeIntervalSec: 2.0,
  extractSceneGraphs: true,
});

console.log(\`Video ID: \${video.id}\`);
console.log(\`Duration: \${video.durationSec}s\`);
console.log(\`Keyframes: \${video.keyframes.length}\`);

// Search for moments in the video
const moments = await client.videos.query({
  videoId: video.id,
  query: "when the presenter shows the slide",
});`,
        curl: `# Upload and process video
curl -X POST https://api.backtrack.dev/v1/videos/process \\
  -H "Authorization: Bearer your_api_key" \\
  -F "file=@meeting_recording.mp4" \\
  -F "user_id=demo_user" \\
  -F "extract_keyframes=true" \\
  -F "keyframe_interval_sec=2.0"

# Query video moments
curl -X POST https://api.backtrack.dev/v1/videos/query \\
  -H "Authorization: Bearer your_api_key" \\
  -H "Content-Type: application/json" \\
  -d '{
    "video_id": "video_123",
    "query": "when the presenter shows the slide"
  }'`,
    },
    hybridQuery: {
        title: "Hybrid Query",
        description: "Combine vector search with spatial constraints",
        python: `from backtrack import BacktrackClient

client = BacktrackClient(api_key="your_api_key")

# Hybrid query: text + spatial constraints
results = client.query.hybrid(
    text_query="dashboard metrics",
    spatial_constraints=[
        {"subject": "chart", "relation": "above", "target": "table"},
        {"subject": "logo", "relation": "near", "target": "header"}
    ],
    vector_weight=0.6,
    limit=10
)

for result in results:
    print(f"Match: {result.memory_id}, Score: {result.score:.2f}")`,
        typescript: `import { BacktrackClient } from "@backtrack/sdk";

const client = new BacktrackClient({ apiKey: "your_api_key" });

// Hybrid query: text + spatial constraints
const results = await client.query.hybrid({
  textQuery: "dashboard metrics",
  spatialConstraints: [
    { subject: "chart", relation: "above", target: "table" },
    { subject: "logo", relation: "near", target: "header" },
  ],
  vectorWeight: 0.6,
  limit: 10,
});

results.forEach((result) => {
  console.log(\`Match: \${result.memoryId}, Score: \${result.score.toFixed(2)}\`);
});`,
        curl: `curl -X POST https://api.backtrack.dev/v1/query/hybrid \\
  -H "Authorization: Bearer your_api_key" \\
  -H "Content-Type: application/json" \\
  -d '{
    "text_query": "dashboard metrics",
    "spatial_constraints": [
      {"subject": "chart", "relation": "above", "target": "table"},
      {"subject": "logo", "relation": "near", "target": "header"}
    ],
    "vector_weight": 0.6,
    "limit": 10
  }'`,
    },
};

// ============================================================================
// Syntax Highlighting (Simple)
// ============================================================================

function highlightCode(code: string, language: Language): React.ReactNode {
    // Simple keyword highlighting
    const keywords: Record<Language, string[]> = {
        python: ["from", "import", "def", "class", "for", "in", "if", "else", "return", "print", "True", "False", "None", "await", "async", "with", "as"],
        typescript: ["import", "from", "const", "let", "var", "function", "class", "for", "of", "in", "if", "else", "return", "console", "true", "false", "null", "undefined", "await", "async", "export"],
        curl: ["curl", "-X", "-H", "-d", "-F", "POST", "GET", "PUT", "DELETE"],
    };

    const lines = code.split("\n");
    
    return lines.map((line, i) => {
        let highlighted = line;
        
        // Comments
        if (language === "python" && line.trim().startsWith("#")) {
            return <span key={i} className="text-emerald-500">{line}{"\n"}</span>;
        }
        if (language === "typescript" && line.trim().startsWith("//")) {
            return <span key={i} className="text-emerald-500">{line}{"\n"}</span>;
        }
        
        // Strings
        highlighted = highlighted.replace(/"([^"]*)"/g, '<span class="text-amber-400">"$1"</span>');
        highlighted = highlighted.replace(/'([^']*)'/g, '<span class="text-amber-400">\'$1\'</span>');
        highlighted = highlighted.replace(/`([^`]*)`/g, '<span class="text-amber-400">`$1`</span>');
        
        // Keywords
        keywords[language].forEach((kw) => {
            const regex = new RegExp(`\\b${kw}\\b`, "g");
            highlighted = highlighted.replace(regex, `<span class="text-purple-400">${kw}</span>`);
        });
        
        // Numbers
        highlighted = highlighted.replace(/\b(\d+\.?\d*)\b/g, '<span class="text-cyan-400">$1</span>');
        
        return <span key={i} dangerouslySetInnerHTML={{ __html: highlighted + "\n" }} />;
    });
}

// ============================================================================
// Code Snippet Generator Component
// ============================================================================

export function CodeSnippetGenerator({
    snippets,
    defaultLanguage = "python",
    className,
}: CodeSnippetGeneratorProps) {
    const [activeSnippet, setActiveSnippet] = React.useState(0);
    const [language, setLanguage] = React.useState<Language>(defaultLanguage);
    const [copied, setCopied] = React.useState(false);

    const currentSnippet = snippets[activeSnippet];
    const code = currentSnippet[language];

    const handleCopy = async () => {
        await navigator.clipboard.writeText(code);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    };

    return (
        <div className={cn("rounded-lg border border-border overflow-hidden", className)}>
            {/* Header with snippet selector */}
            <div className="flex items-center justify-between px-4 py-2 border-b border-border bg-muted/30">
                <div className="flex items-center gap-4">
                    <Terminal className="h-4 w-4 text-muted-foreground" />
                    <div className="flex gap-1">
                        {snippets.map((snippet, i) => (
                            <button
                                key={i}
                                onClick={() => setActiveSnippet(i)}
                                className={cn(
                                    "px-3 py-1 text-xs rounded-full transition-colors",
                                    activeSnippet === i
                                        ? "bg-primary text-primary-foreground"
                                        : "text-muted-foreground hover:text-foreground hover:bg-muted"
                                )}
                            >
                                {snippet.title}
                            </button>
                        ))}
                    </div>
                </div>
                <div className="flex items-center gap-2">
                    {/* Language selector */}
                    <div className="flex gap-1 p-0.5 bg-muted rounded">
                        {(["python", "typescript", "curl"] as Language[]).map((lang) => (
                            <button
                                key={lang}
                                onClick={() => setLanguage(lang)}
                                className={cn(
                                    "px-2 py-0.5 text-[10px] font-medium rounded transition-colors",
                                    language === lang
                                        ? "bg-background text-foreground shadow-sm"
                                        : "text-muted-foreground hover:text-foreground"
                                )}
                            >
                                {lang === "typescript" ? "TS" : lang.toUpperCase()}
                            </button>
                        ))}
                    </div>
                    {/* Copy button */}
                    <button
                        onClick={handleCopy}
                        className="p-1.5 rounded hover:bg-muted transition-colors"
                        title="Copy code"
                    >
                        {copied ? (
                            <Check className="h-4 w-4 text-emerald-500" />
                        ) : (
                            <Copy className="h-4 w-4 text-muted-foreground" />
                        )}
                    </button>
                </div>
            </div>

            {/* Description */}
            {currentSnippet.description && (
                <div className="px-4 py-2 bg-muted/20 border-b border-border">
                    <p className="text-xs text-muted-foreground">{currentSnippet.description}</p>
                </div>
            )}

            {/* Code block */}
            <div className="bg-zinc-950 overflow-x-auto">
                <pre className="p-4 text-xs font-mono leading-relaxed">
                    <code className="text-zinc-300">{highlightCode(code, language)}</code>
                </pre>
            </div>
        </div>
    );
}

// ============================================================================
// Quick Code Preview (Inline)
// ============================================================================

interface QuickCodePreviewProps {
    code: string;
    language?: Language;
    className?: string;
}

export function QuickCodePreview({ code, language = "python", className }: QuickCodePreviewProps) {
    const [copied, setCopied] = React.useState(false);

    const handleCopy = async () => {
        await navigator.clipboard.writeText(code);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    };

    return (
        <div className={cn("relative group rounded-lg bg-zinc-950 border border-zinc-800 overflow-hidden", className)}>
            <button
                onClick={handleCopy}
                className="absolute top-2 right-2 p-1.5 rounded bg-zinc-800 opacity-0 group-hover:opacity-100 transition-opacity"
            >
                {copied ? (
                    <Check className="h-3 w-3 text-emerald-500" />
                ) : (
                    <Copy className="h-3 w-3 text-zinc-400" />
                )}
            </button>
            <pre className="p-3 text-[11px] font-mono leading-relaxed overflow-x-auto">
                <code className="text-zinc-300">{highlightCode(code, language)}</code>
            </pre>
        </div>
    );
}

// ============================================================================
// Export
// ============================================================================

export default CodeSnippetGenerator;
