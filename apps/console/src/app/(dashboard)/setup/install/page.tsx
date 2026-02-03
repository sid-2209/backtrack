"use client";

import * as React from "react";
import { cn } from "@/lib/utils";
import {
    Check,
    Copy,
    ExternalLink,
    Play,
    Book,
    ChevronLeft,
    ChevronRight,
    Eye,
    EyeOff,
    Clock,
    Sparkles,
    CheckCircle2,
    ArrowRight,
} from "lucide-react";
import { SiPython, SiNodedotjs, SiDocker, SiTypescript } from "react-icons/si";
import { VscTerminalBash, VscCode } from "react-icons/vsc";
import {
    Tooltip,
    TooltipContent,
    TooltipProvider,
    TooltipTrigger,
} from "@/components/ui/tooltip";
import Link from "next/link";

// ============================================================================
// TOOLTIP DEFINITIONS
// ============================================================================

const TOOLTIPS = {
    playground: "Try the API interactively without writing code",
    documentation: "Full API reference and guides",
    python: "Python SDK - Best for data science and ML workflows",
    nodejs: "Node.js SDK - Best for web applications and servers",
    api: "REST API - Use with any language via HTTP requests",
    docker: "Self-hosted deployment with Docker Compose",
    copyKey: "Copy your API key to clipboard",
    showKey: "Toggle API key visibility",
    estimatedTime: "Typical setup time for this installation method",
};

// SDK installation content - verified from actual backend code
const sdkContent = {
    python: {
        install: {
            lang: "bash",
            code: `pip install backtrack`
        },
        apiKey: {
            lang: "api_key",
            code: `bt_••••••••null`
        },
        initialize: {
            lang: "python",
            code: `from backtrack import BacktrackClient

client = BacktrackClient(api_key="your-api-key")`
        },
        addMemory: {
            lang: "python",
            code: `messages = [
    {"role": "user", "content": "Hi, I'm Alex. I'm a vegetarian and I'm allergic to nuts."},
    {"role": "assistant", "content": "Hello Alex! I see that you're a vegetarian with a nut allergy."}
]

client.add(messages, user_id="alex")`
        },
        retrieveMemory: {
            lang: "python",
            code: `query = "What can I cook for dinner tonight?"

filters = {
    "OR": [
        {"user_id": "alex"}
    ]
}

client.search(query, version="v2", filters=filters)`
        },
    },
    nodejs: {
        install: {
            lang: "bash",
            code: `npm install @backtrack/sdk`
        },
        apiKey: {
            lang: "api_key",
            code: `bt_••••••••null`
        },
        initialize: {
            lang: "typescript",
            code: `import { BacktrackClient } from '@backtrack/sdk';

const client = new BacktrackClient({ apiKey: 'your-api-key' });`
        },
        addMemory: {
            lang: "typescript",
            code: `const messages = [
  { role: "user", content: "Hi, I'm Alex. I'm a vegetarian and I'm allergic to nuts." },
  { role: "assistant", content: "Hello Alex! I see that you're a vegetarian with a nut allergy." }
];

await client.add(messages, { userId: "alex" });`
        },
        retrieveMemory: {
            lang: "typescript",
            code: `const query = "What can I cook for dinner tonight?";

const filters = {
  OR: [{ user_id: "alex" }]
};

const results = await client.search(query, { version: "v2", filters });`
        },
    },
    docker: {
        install: {
            lang: "bash",
            code: `git clone https://github.com/backtrack-ai/backtrack.git
cd backtrack/infra/docker`
        },
        apiKey: {
            lang: "bash",
            code: `# Set environment variables in .env file
BACKTRACK_API_KEY=bt_your_secret_key
DB_PASSWORD=your_secure_password`
        },
        initialize: {
            lang: "bash",
            code: `# Start all services (PostgreSQL, Redis, Neo4j, API)
docker-compose up -d

# Verify services are running
docker-compose ps`
        },
        addMemory: {
            lang: "bash",
            code: `# API endpoint available at http://localhost:8000
curl -X POST http://localhost:8000/v1/memories \\
  -H "Authorization: Bearer $BACKTRACK_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"user_id": "alex", "content": "I am a vegetarian"}'`
        },
        retrieveMemory: {
            lang: "bash",
            code: `# Query memories
curl -X POST http://localhost:8000/v1/memories/query \\
  -H "Authorization: Bearer $BACKTRACK_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"user_id": "alex", "query": "dietary preferences"}'`
        },
    },
    rest: {
        // For REST API, first step is Get API Key (no SDK install)
        getApiKey: {
            lang: "bash",
            code: `export BACKTRACK_API_KEY="bt_your_api_key"
export BACKTRACK_URL="https://api.backtrack.ai/v1"`
        },
        apiKey: {
            lang: "api_key",
            code: `bt_••••••••null`
        },
        initialize: {
            lang: "bash",
            code: `# Test API connection
curl -X GET "$BACKTRACK_URL/health" \\
  -H "Authorization: Bearer $BACKTRACK_API_KEY"`
        },
        addMemory: {
            lang: "bash",
            code: `curl -X POST "$BACKTRACK_URL/memories" \\
  -H "Authorization: Bearer $BACKTRACK_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "user_id": "alex",
    "content": "I am a vegetarian and allergic to nuts"
  }'`
        },
        retrieveMemory: {
            lang: "bash",
            code: `curl -X POST "$BACKTRACK_URL/memories/query" \\
  -H "Authorization: Bearer $BACKTRACK_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "user_id": "alex",
    "query": "What are my dietary preferences?",
    "limit": 10
  }'`
        },
    },
};

// Language icon component
function LanguageIcon({ lang, className }: { lang: string; className?: string }) {
    switch (lang) {
        case "python":
            return <SiPython className={cn("text-[#3776AB]", className)} />;
        case "typescript":
        case "javascript":
            return <SiTypescript className={cn("text-[#3178C6]", className)} />;
        case "bash":
            return <VscTerminalBash className={cn("text-zinc-400", className)} />;
        case "api_key":
            return null; // No icon for api_key
        default:
            return <VscCode className={cn("text-zinc-400", className)} />;
    }
}

// Code Block Component
function CodeBlock({
    code,
    language,
    showVisibilityToggle = false,
}: {
    code: string;
    language: string;
    showVisibilityToggle?: boolean;
}) {
    const [copied, setCopied] = React.useState(false);
    const [visible, setVisible] = React.useState(false);

    const handleCopy = async () => {
        await navigator.clipboard.writeText(code);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    };

    const displayCode = showVisibilityToggle && !visible
        ? code.replace(/[a-zA-Z0-9]/g, '•')
        : code;

    return (
        <div className="rounded-xl bg-zinc-950 dark:bg-zinc-950 border border-zinc-800/50 overflow-hidden shadow-lg">
            {/* Header */}
            <div className="flex items-center justify-between px-4 py-2.5 border-b border-zinc-800/50 bg-zinc-900/50">
                <div className="flex items-center gap-2">
                    <LanguageIcon lang={language} className="h-4 w-4" />
                    <span className="text-xs font-medium text-zinc-400">
                        {language === "api_key" ? "api_key" : language}
                    </span>
                </div>
                <div className="flex items-center gap-1">
                    {showVisibilityToggle && (
                        <Tooltip>
                            <TooltipTrigger asChild>
                                <button
                                    onClick={() => setVisible(!visible)}
                                    className="flex h-7 w-7 items-center justify-center rounded-lg hover:bg-zinc-800 transition-colors"
                                    aria-label={visible ? "Hide API key" : "Show API key"}
                                >
                                    {visible ? (
                                        <EyeOff className="h-4 w-4 text-zinc-400" />
                                    ) : (
                                        <Eye className="h-4 w-4 text-zinc-400" />
                                    )}
                                </button>
                            </TooltipTrigger>
                            <TooltipContent>
                                <p className="text-xs">{TOOLTIPS.showKey}</p>
                            </TooltipContent>
                        </Tooltip>
                    )}
                    <Tooltip>
                        <TooltipTrigger asChild>
                            <button
                                onClick={handleCopy}
                                className="flex h-7 w-7 items-center justify-center rounded-lg hover:bg-zinc-800 transition-colors"
                                aria-label="Copy code"
                            >
                                {copied ? (
                                    <Check className="h-4 w-4 text-emerald-400" />
                                ) : (
                                    <Copy className="h-4 w-4 text-zinc-400" />
                                )}
                            </button>
                        </TooltipTrigger>
                        <TooltipContent>
                            <p className="text-xs">{copied ? "Copied!" : "Copy to clipboard"}</p>
                        </TooltipContent>
                    </Tooltip>
                </div>
            </div>

            {/* Code content - always dark for visibility */}
            <pre className="p-4 overflow-x-auto bg-zinc-950">
                <code className="text-sm font-mono leading-relaxed whitespace-pre">
                    {displayCode.split('\n').map((line, i) => (
                        <div key={i}>{highlightSyntax(line, language)}</div>
                    ))}
                </code>
            </pre>
        </div>
    );
}

// Simple syntax highlighting
function highlightSyntax(line: string, _lang: string): React.ReactNode {
    // Note: lang parameter reserved for language-specific highlighting in future
    void _lang;
    
    // Handle comments (gray)
    if (line.trimStart().startsWith('#')) {
        return <span className="text-zinc-500">{line}</span>;
    }
    if (line.trimStart().startsWith('//')) {
        return <span className="text-zinc-500">{line}</span>;
    }

    // Tokenize and highlight
    const tokens: React.ReactNode[] = [];
    let remaining = line;
    let key = 0;

    while (remaining.length > 0) {
        // Match strings
        const stringMatch = remaining.match(/^("[^"]*"|'[^']*')/);
        if (stringMatch) {
            tokens.push(<span key={key++} className="text-emerald-400">{stringMatch[1]}</span>);
            remaining = remaining.slice(stringMatch[1].length);
            continue;
        }

        // Match keywords
        const keywordMatch = remaining.match(/^(from|import|const|let|await|async|export|def|class|return|if|else|for|in|curl|pip|npm|install|git|clone|cd|docker-compose|docker)\b/);
        if (keywordMatch) {
            tokens.push(<span key={key++} className="text-pink-400">{keywordMatch[1]}</span>);
            remaining = remaining.slice(keywordMatch[1].length);
            continue;
        }

        // Match function calls / variables
        const varMatch = remaining.match(/^(BacktrackClient|client|messages|query|filters|results)\b/);
        if (varMatch) {
            tokens.push(<span key={key++} className="text-blue-400">{varMatch[1]}</span>);
            remaining = remaining.slice(varMatch[1].length);
            continue;
        }

        // Match URLs
        const urlMatch = remaining.match(/^(https?:\/\/[^\s"'\]]+)/);
        if (urlMatch) {
            tokens.push(<span key={key++} className="text-cyan-400">{urlMatch[1]}</span>);
            remaining = remaining.slice(urlMatch[1].length);
            continue;
        }

        // Match environment variables
        const envMatch = remaining.match(/^(\$[A-Z_]+)/);
        if (envMatch) {
            tokens.push(<span key={key++} className="text-yellow-400">{envMatch[1]}</span>);
            remaining = remaining.slice(envMatch[1].length);
            continue;
        }

        // Default: take one character
        tokens.push(<span key={key++} className="text-zinc-300">{remaining[0]}</span>);
        remaining = remaining.slice(1);
    }

    return <>{tokens}</>;
}

// Cookbook Card Component
function CookbookCard({
    title,
    tags,
    href,
}: {
    title: string;
    tags: string[];
    href: string;
}) {
    return (
        <Link
            href={href}
            className="block p-5 rounded-xl border border-border hover:border-primary/50 hover:bg-muted/20 transition-all min-w-[300px] flex-shrink-0"
        >
            <h4 className="text-sm font-semibold text-foreground">{title}</h4>
            <div className="flex flex-wrap gap-1.5 mt-3">
                {tags.map((tag) => (
                    <span
                        key={tag}
                        className="text-[10px] px-2 py-1 bg-muted rounded-md text-muted-foreground"
                    >
                        {tag}
                    </span>
                ))}
            </div>
        </Link>
    );
}

// Step Row Component - Step and Code Block inline with proper connecting lines
function StepRow({
    number,
    title,
    description,
    codeBlock,
    isLast = false,
    action,
}: {
    number: number;
    title: string;
    description: string;
    codeBlock: React.ReactNode;
    isLast?: boolean;
    isFirst?: boolean;
    action?: React.ReactNode;
    totalSteps?: number;
}) {
    return (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 lg:gap-10">
            {/* Left: Step */}
            <div className="flex gap-4 relative">
                {/* Vertical connecting line - extends full height */}
                {!isLast && (
                    <div 
                        className="absolute left-4 top-8 bottom-0 w-px bg-gradient-to-b from-primary/40 to-border"
                        style={{ transform: 'translateX(-50%)' }}
                    />
                )}
                
                {/* Number circle */}
                <div className="relative z-10 flex flex-col items-center flex-shrink-0">
                    <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary text-primary-foreground text-sm font-semibold shadow-md ring-4 ring-background">
                        {number}
                    </div>
                </div>

                {/* Content */}
                <div className="flex-1 pb-10">
                    <div className="flex items-center gap-2">
                        <h3 className="text-base font-semibold text-foreground">{title}</h3>
                    </div>
                    <p className="text-sm text-muted-foreground mt-1.5 leading-relaxed max-w-md">{description}</p>
                    {action && <div className="mt-4">{action}</div>}
                </div>
            </div>

            {/* Right: Code Block */}
            <div className="pb-6 lg:pb-10">
                {codeBlock}
            </div>
        </div>
    );
}

export default function InstallBacktrackPage() {
    const [selectedSdk, setSelectedSdk] = React.useState<"python" | "nodejs" | "docker" | "rest">("python");
    const [apiKeyCopied, setApiKeyCopied] = React.useState(false);
    const [completedSteps, setCompletedSteps] = React.useState<number[]>([]);

    const content = sdkContent[selectedSdk];
    const isRestApi = selectedSdk === "rest";

    const handleCopyApiKey = async () => {
        await navigator.clipboard.writeText("bt_live_your_actual_key");
        setApiKeyCopied(true);
        setTimeout(() => setApiKeyCopied(false), 2000);
    };

    // Reserved for future use - will track completion of individual setup steps
    const _markStepComplete = (step: number) => {
        if (!completedSteps.includes(step)) {
            setCompletedSteps([...completedSteps, step]);
        }
    };
    void _markStepComplete; // Suppress unused warning

    const getSdkDescription = () => {
        switch (selectedSdk) {
            case "python": return "Python package using pip";
            case "nodejs": return "Node.js package using npm";
            case "docker": return "Docker stack using docker-compose";
            case "rest": return "REST API using curl or any HTTP client";
        }
    };

    const getEstimatedTime = () => {
        switch (selectedSdk) {
            case "python": return "3 mins";
            case "nodejs": return "3 mins";
            case "docker": return "10 mins";
            case "rest": return "2 mins";
        }
    };

    // Get steps based on SDK type
    const getSteps = () => {
        if (isRestApi) {
            // REST API: No SDK install, start with Get API Key
            return [
                {
                    number: 1,
                    title: "Get API Key",
                    description: "Set up your API key and endpoint URL as environment variables.",
                    codeBlock: <CodeBlock code={(content as typeof sdkContent.rest).getApiKey.code} language={(content as typeof sdkContent.rest).getApiKey.lang} />,
                },
                {
                    number: 2,
                    title: "Copy API Key",
                    description: "Get your auto-generated API key to use in your requests.",
                    action: (
                        <Tooltip>
                            <TooltipTrigger asChild>
                                <button
                                    onClick={handleCopyApiKey}
                                    className="flex items-center gap-2 px-4 py-2.5 text-sm font-medium bg-primary/10 text-primary rounded-lg border border-primary/20 hover:bg-primary/20 transition-colors"
                                >
                                    {apiKeyCopied ? (
                                        <Check className="h-4 w-4 text-emerald-500" />
                                    ) : (
                                        <Copy className="h-4 w-4" />
                                    )}
                                    <span>{apiKeyCopied ? "Copied!" : "Copy Key"}</span>
                                </button>
                            </TooltipTrigger>
                            <TooltipContent>
                                <p className="text-xs">{TOOLTIPS.copyKey}</p>
                            </TooltipContent>
                        </Tooltip>
                    ),
                    codeBlock: <CodeBlock code={content.apiKey.code} language={content.apiKey.lang} showVisibilityToggle />,
                },
                {
                    number: 3,
                    title: "Test Connection",
                    description: "Verify your API connection is working correctly.",
                    codeBlock: <CodeBlock code={content.initialize.code} language={content.initialize.lang} />,
                },
                {
                    number: 4,
                    title: "Add Memory",
                    description: "Store conversation history and important information for your users.",
                    codeBlock: <CodeBlock code={content.addMemory.code} language={content.addMemory.lang} />,
                },
                {
                    number: 5,
                    title: "Retrieve Memory",
                    description: "Query and retrieve memory history for a specific user.",
                    codeBlock: <CodeBlock code={content.retrieveMemory.code} language={content.retrieveMemory.lang} />,
                },
            ];
        } else {
            // SDK install flow
            const sdkContent_ = content as typeof sdkContent.python;
            return [
                {
                    number: 1,
                    title: "Install the SDK",
                    description: `Get started by installing the Backtrack ${getSdkDescription()}.`,
                    codeBlock: <CodeBlock code={sdkContent_.install.code} language={sdkContent_.install.lang} />,
                },
                {
                    number: 2,
                    title: "Copy API Key",
                    description: "Get your auto-generated API key to add into initialization code.",
                    action: (
                        <Tooltip>
                            <TooltipTrigger asChild>
                                <button
                                    onClick={handleCopyApiKey}
                                    className="flex items-center gap-2 px-4 py-2.5 text-sm font-medium bg-primary/10 text-primary rounded-lg border border-primary/20 hover:bg-primary/20 transition-colors"
                                >
                                    {apiKeyCopied ? (
                                        <Check className="h-4 w-4 text-emerald-500" />
                                    ) : (
                                        <Copy className="h-4 w-4" />
                                    )}
                                    <span>{apiKeyCopied ? "Copied!" : "Copy Key"}</span>
                                </button>
                            </TooltipTrigger>
                            <TooltipContent>
                                <p className="text-xs">{TOOLTIPS.copyKey}</p>
                            </TooltipContent>
                        </Tooltip>
                    ),
                    codeBlock: <CodeBlock code={sdkContent_.apiKey.code} language={sdkContent_.apiKey.lang} showVisibilityToggle />,
                },
                {
                    number: 3,
                    title: "Initialize the Client",
                    description: "Initialize the Backtrack client with your API key to start making requests.",
                    codeBlock: <CodeBlock code={sdkContent_.initialize.code} language={sdkContent_.initialize.lang} />,
                },
                {
                    number: 4,
                    title: "Add Memory",
                    description: "Store conversation history and important information for your users.",
                    codeBlock: <CodeBlock code={sdkContent_.addMemory.code} language={sdkContent_.addMemory.lang} />,
                },
                {
                    number: 5,
                    title: "Retrieve Memory",
                    description: "Query and retrieve memory history for a specific user.",
                    codeBlock: <CodeBlock code={sdkContent_.retrieveMemory.code} language={sdkContent_.retrieveMemory.lang} />,
                },
            ];
        }
    };

    const steps = getSteps();

    return (
        <TooltipProvider>
            <div className="max-w-7xl mx-auto">
                {/* Header - Enhanced with better spacing and visual hierarchy */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-8">
                    <div className="flex items-center gap-3 flex-wrap">
                        <h1 className="text-xl font-semibold text-foreground">
                            Install Backtrack easily in your preferred stack
                        </h1>
                        <Tooltip>
                            <TooltipTrigger asChild>
                                <span className="inline-flex items-center gap-1.5 text-xs px-2.5 py-1 bg-muted rounded-full text-muted-foreground cursor-help">
                                    <Clock className="h-3 w-3" />
                                    {getEstimatedTime()}
                                </span>
                            </TooltipTrigger>
                            <TooltipContent>
                                <p className="text-xs">{TOOLTIPS.estimatedTime}</p>
                            </TooltipContent>
                        </Tooltip>
                    </div>

                    <div className="flex items-center gap-2">
                        <Tooltip>
                            <TooltipTrigger asChild>
                                <Link
                                    href="/playground"
                                    className="flex items-center gap-2 px-4 py-2 text-sm font-medium bg-primary text-primary-foreground rounded-lg hover:bg-primary/90 transition-colors shadow-sm"
                                >
                                    <Play className="h-4 w-4" />
                                    <span className="hidden sm:inline">Launch API Playground</span>
                                    <span className="sm:hidden">Playground</span>
                                </Link>
                            </TooltipTrigger>
                            <TooltipContent>
                                <p className="text-xs">{TOOLTIPS.playground}</p>
                            </TooltipContent>
                        </Tooltip>
                        <Tooltip>
                            <TooltipTrigger asChild>
                                <Link
                                    href="/docs"
                                    className="flex items-center gap-2 px-4 py-2 text-sm font-medium border border-border rounded-lg hover:bg-muted transition-colors"
                                >
                                    <Book className="h-4 w-4" />
                                    <span className="hidden sm:inline">Documentation</span>
                                    <span className="sm:hidden">Docs</span>
                                </Link>
                            </TooltipTrigger>
                            <TooltipContent>
                                <p className="text-xs">{TOOLTIPS.documentation}</p>
                            </TooltipContent>
                        </Tooltip>
                    </div>
                </div>

                {/* SDK Tabs - Enhanced with tooltips and better visual feedback */}
                <div className="flex items-center gap-2 mb-10 overflow-x-auto pb-2">
                    <Tooltip>
                        <TooltipTrigger asChild>
                            <button
                                onClick={() => setSelectedSdk("python")}
                                className={cn(
                                    "flex items-center gap-2.5 px-4 py-2.5 rounded-xl text-sm font-medium transition-all whitespace-nowrap",
                                    selectedSdk === "python"
                                        ? "bg-muted border-2 border-primary/40 text-foreground shadow-sm"
                                        : "bg-muted/40 text-muted-foreground hover:bg-muted hover:text-foreground border-2 border-transparent"
                                )}
                            >
                                <SiPython className="h-5 w-5 text-[#3776AB]" />
                                Python
                            </button>
                        </TooltipTrigger>
                        <TooltipContent>
                            <p className="text-xs">{TOOLTIPS.python}</p>
                        </TooltipContent>
                    </Tooltip>

                    <Tooltip>
                        <TooltipTrigger asChild>
                            <button
                                onClick={() => setSelectedSdk("nodejs")}
                                className={cn(
                                    "flex items-center gap-2.5 px-4 py-2.5 rounded-xl text-sm font-medium transition-all whitespace-nowrap",
                                    selectedSdk === "nodejs"
                                        ? "bg-muted border-2 border-primary/40 text-foreground shadow-sm"
                                        : "bg-muted/40 text-muted-foreground hover:bg-muted hover:text-foreground border-2 border-transparent"
                                )}
                            >
                                <SiNodedotjs className="h-5 w-5 text-[#339933]" />
                                Node.js
                            </button>
                        </TooltipTrigger>
                        <TooltipContent>
                            <p className="text-xs">{TOOLTIPS.nodejs}</p>
                        </TooltipContent>
                    </Tooltip>

                    <Tooltip>
                        <TooltipTrigger asChild>
                            <button
                                onClick={() => setSelectedSdk("rest")}
                                className={cn(
                                    "flex items-center gap-2.5 px-4 py-2.5 rounded-xl text-sm font-medium transition-all whitespace-nowrap",
                                    selectedSdk === "rest"
                                        ? "bg-muted border-2 border-primary/40 text-foreground shadow-sm"
                                        : "bg-muted/40 text-muted-foreground hover:bg-muted hover:text-foreground border-2 border-transparent"
                                )}
                            >
                                <VscCode className="h-5 w-5 text-emerald-500" />
                                API
                            </button>
                        </TooltipTrigger>
                        <TooltipContent>
                            <p className="text-xs">{TOOLTIPS.api}</p>
                        </TooltipContent>
                    </Tooltip>

                    <Tooltip>
                        <TooltipTrigger asChild>
                            <button
                                onClick={() => setSelectedSdk("docker")}
                                className={cn(
                                    "flex items-center gap-2.5 px-4 py-2.5 rounded-xl text-sm font-medium transition-all whitespace-nowrap",
                                    selectedSdk === "docker"
                                        ? "bg-muted border-2 border-primary/40 text-foreground shadow-sm"
                                        : "bg-muted/40 text-muted-foreground hover:bg-muted hover:text-foreground border-2 border-transparent"
                                )}
                            >
                                <SiDocker className="h-5 w-5 text-[#2496ED]" />
                                Docker
                            </button>
                        </TooltipTrigger>
                        <TooltipContent>
                            <p className="text-xs">{TOOLTIPS.docker}</p>
                        </TooltipContent>
                    </Tooltip>
                </div>

                {/* Steps - Dynamic rendering based on SDK type */}
                <div className="relative">
                    {steps.map((step, index) => (
                        <StepRow
                            key={`${selectedSdk}-${step.number}`}
                            number={step.number}
                            title={step.title}
                            description={step.description}
                            codeBlock={step.codeBlock}
                            action={(step as { action?: React.ReactNode }).action}
                            isFirst={index === 0}
                            isLast={index === steps.length - 1}
                            totalSteps={steps.length}
                        />
                    ))}
                </div>

                {/* Success Banner */}
                <div className="mt-8 p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center gap-3">
                    <div className="flex h-8 w-8 items-center justify-center rounded-full bg-emerald-500/20">
                        <CheckCircle2 className="h-5 w-5 text-emerald-500" />
                    </div>
                    <div className="flex-1">
                        <p className="text-sm font-medium text-foreground">Ready to build!</p>
                        <p className="text-xs text-muted-foreground mt-0.5">
                            You&apos;re all set. Explore the cookbooks below or start building your VLM memory layer.
                        </p>
                    </div>
                    <Link
                        href="/playground"
                        className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-emerald-600 hover:text-emerald-500 transition-colors"
                    >
                        Try it now
                        <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                </div>

                {/* Cookbooks Section - Enhanced */}
                <div className="mt-12 pt-8 border-t border-border">
                    <div className="flex items-center justify-between mb-6">
                        <div className="flex items-center gap-2">
                            <Sparkles className="h-4 w-4 text-primary" />
                            <h2 className="text-base font-semibold">Explore Advanced Memory Cookbooks</h2>
                        </div>
                        <div className="flex items-center gap-2">
                            <button className="flex h-8 w-8 items-center justify-center rounded-lg border border-border hover:bg-muted transition-colors">
                                <ChevronLeft className="h-4 w-4 text-muted-foreground" />
                            </button>
                            <button className="flex h-8 w-8 items-center justify-center rounded-lg border border-border hover:bg-muted transition-colors">
                                <ChevronRight className="h-4 w-4 text-muted-foreground" />
                            </button>
                            <Link href="/cookbooks" className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground ml-3">
                                Open Cookbook
                                <ExternalLink className="h-3.5 w-3.5" />
                            </Link>
                        </div>
                    </div>

                    <div className="flex gap-4 overflow-x-auto pb-4 -mx-2 px-2">
                        <CookbookCard
                            title="Build a Visual Memory Companion"
                            tags={["beginner", "personalization", "conversation-memory"]}
                            href="/cookbooks/visual-companion"
                        />
                        <CookbookCard
                            title="Scene Graph Spatial Queries"
                            tags={["intermediate", "scene-graphs", "relationships"]}
                            href="/cookbooks/scene-graphs"
                        />
                        <CookbookCard
                            title="Video Timeline Analysis"
                            tags={["advanced", "video", "keyframes", "moments"]}
                            href="/cookbooks/video-analysis"
                        />
                    </div>
                </div>
            </div>
        </TooltipProvider>
    );
}
