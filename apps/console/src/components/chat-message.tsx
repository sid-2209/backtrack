"use client";

import React, { memo, useMemo, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Copy, Check, Image as ImageIcon, ExternalLink, Highlighter } from "lucide-react";
import { parseCoordinatesFromText } from "./image-annotation-overlay";
import { AnnotationModal } from "./annotation-modal";

// ============================================================================
// Types
// ============================================================================

export interface ChatMessageProps {
  role: "user" | "assistant" | "system";
  content: string;
  timestamp?: Date;
  showTimestamp?: boolean;
  /** Image URL to use for annotation overlay (from conversation context) */
  imageUrl?: string;
  /** Filter keywords for annotation (from /annotate --find command) */
  filterKeywords?: string[];
  /** Pre-computed OCR annotations (from OCR service - precise bounding boxes) */
  ocrAnnotations?: Array<{
    id: string;
    label: string;
    x1: number;
    y1: number;
    x2: number;
    y2: number;
    color: string;
    confidence?: number;
  }>;
}

// ============================================================================
// Helper: Extract filter keywords from content
// ============================================================================

/**
 * Extracts filter keywords from VLM response or command text.
 * Looks for patterns like:
 * - --find "diabetes,health"
 * - --find 'keyword1, keyword2'
 * - Searching for: diabetes, health
 */
function extractFilterKeywordsFromContent(content: string): string[] {
  const keywords: string[] = [];
  
  // Pattern 1: --find "keywords" or --find 'keywords'
  const findMatch = content.match(/--find\s+["']([^"']+)["']/i);
  if (findMatch) {
    const extracted = findMatch[1].split(/[,;]\s*/).map(k => k.trim()).filter(Boolean);
    keywords.push(...extracted);
  }
  
  // Pattern 2: Searching for: keyword1, keyword2
  const searchingMatch = content.match(/[Ss]earching\s+for[:\s]+([^\n.]+)/);
  if (searchingMatch) {
    const extracted = searchingMatch[1].split(/[,;]\s*/).map(k => k.trim()).filter(Boolean);
    keywords.push(...extracted);
  }
  
  // Pattern 3: Filter: keyword1, keyword2
  const filterMatch = content.match(/[Ff]ilter[:\s]+([^\n.]+)/);
  if (filterMatch) {
    const extracted = filterMatch[1].split(/[,;]\s*/).map(k => k.trim()).filter(Boolean);
    keywords.push(...extracted);
  }
  
  // Deduplicate and normalize
  return Array.from(new Set(keywords.map(k => k.toLowerCase())));
}

// ============================================================================
// Helper: Format memory references for display
// ============================================================================

function formatContent(content: string): string {
  // Shorten memory UUIDs: @e929072d-a3b3-44f0-a485-18ebec5dd2a7 -> @e929072d...
  return content.replace(
    /@([a-f0-9]{8})-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}/gi,
    "@$1..."
  ).replace(
    /@mem:([a-f0-9]{8})-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}/gi,
    "@mem:$1..."
  );
}

// ============================================================================
// Code Block Component with Copy
// ============================================================================

function CodeBlock({ 
  inline, 
  className, 
  children 
}: { 
  inline?: boolean; 
  className?: string; 
  children?: React.ReactNode;
}) {
  const [copied, setCopied] = useState(false);
  const content = String(children).replace(/\n$/, "");
  const language = className?.replace("language-", "") || "";

  const handleCopy = () => {
    navigator.clipboard.writeText(content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  if (inline) {
    return (
      <code className="px-1.5 py-0.5 rounded bg-muted/80 text-[13px] font-mono text-foreground/90">
        {children}
      </code>
    );
  }

  return (
    <div className="relative group my-3 rounded-lg overflow-hidden bg-zinc-900 dark:bg-zinc-950">
      {/* Language badge & copy button */}
      <div className="flex items-center justify-between px-3 py-1.5 bg-zinc-800 dark:bg-zinc-900 border-b border-zinc-700">
        <span className="text-[10px] font-mono text-zinc-400 uppercase tracking-wider">
          {language || "code"}
        </span>
        <button
          onClick={handleCopy}
          className="flex items-center gap-1 text-[10px] text-zinc-400 hover:text-zinc-200 transition-colors"
        >
          {copied ? (
            <>
              <Check className="h-3 w-3" />
              <span>Copied</span>
            </>
          ) : (
            <>
              <Copy className="h-3 w-3" />
              <span>Copy</span>
            </>
          )}
        </button>
      </div>
      <pre className="p-3 overflow-x-auto">
        <code className="text-[13px] font-mono text-zinc-100 leading-relaxed">
          {content}
        </code>
      </pre>
    </div>
  );
}

// ============================================================================
// Chat Message Component
// ============================================================================

export const ChatMessage = memo(function ChatMessage({
  role,
  content,
  timestamp,
  showTimestamp = false,
  imageUrl,
  filterKeywords: propFilterKeywords,
  ocrAnnotations,
}: ChatMessageProps) {
  const formattedContent = useMemo(() => formatContent(content), [content]);
  const [showOriginalModal, setShowOriginalModal] = useState(false);
  const [showAnnotatedModal, setShowAnnotatedModal] = useState(false);

  // Extract filter keywords from content or use props
  const filterKeywords = useMemo(() => {
    if (propFilterKeywords && propFilterKeywords.length > 0) {
      return propFilterKeywords;
    }
    // Try to extract from content (VLM response may include the command)
    return extractFilterKeywordsFromContent(content);
  }, [content, propFilterKeywords]);

  // Use OCR annotations if available (precise), otherwise parse from VLM content
  const coordinates = useMemo(() => {
    if (role !== "assistant") return [];
    
    // Prefer OCR annotations (precise bounding boxes from EasyOCR)
    if (ocrAnnotations && ocrAnnotations.length > 0) {
      console.log("[ChatMessage] Using OCR annotations (precise):", ocrAnnotations);
      return ocrAnnotations;
    }
    
    // Fallback: parse from VLM content (less precise)
    const parsed = parseCoordinatesFromText(content, filterKeywords.length > 0 ? filterKeywords : undefined);
    if (parsed.length > 0) {
      console.log("[ChatMessage] Parsed VLM coordinates (approximate):", parsed, "Filter keywords:", filterKeywords);
    }
    return parsed;
  }, [content, role, filterKeywords]);
  
  const hasCoordinates = coordinates.length > 0;
  
  // Check if this is an annotation-related response (even without coordinates)
  const isAnnotationResponse = useMemo(() => {
    if (role !== "assistant") return false;
    // Check for annotation command patterns in content
    return /annotation results|bounding box|coordinates/i.test(content);
  }, [content, role]);

  // Show buttons if it's an annotation response with image context
  const showImageButtons = isAnnotationResponse && !!imageUrl;

  // User message - simple bubble, no markdown
  if (role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[75%] flex flex-col items-end gap-1">
          <div className="bg-primary text-primary-foreground rounded-2xl rounded-br-md px-4 py-2.5">
            <p className="text-sm leading-relaxed whitespace-pre-wrap">
              {formattedContent}
            </p>
          </div>
          {showTimestamp && timestamp && (
            <span className="text-[10px] text-muted-foreground/50 px-1">
              {timestamp.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
            </span>
          )}
        </div>
      </div>
    );
  }

  // Assistant message - full markdown support
  return (
    <div className="flex justify-start">
      <div className="max-w-[85%] flex flex-col gap-1">
        <div className="bg-muted/50 rounded-2xl rounded-bl-md px-4 py-3">
          <div className="prose prose-sm dark:prose-invert max-w-none prose-p:leading-relaxed prose-p:my-2 prose-headings:mt-4 prose-headings:mb-2 prose-headings:font-semibold prose-h2:text-base prose-h3:text-sm prose-ul:my-2 prose-ol:my-2 prose-li:my-0.5 prose-hr:my-4 prose-hr:border-border/50">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                // Custom code rendering
                code: ({ inline, className, children }: { inline?: boolean; className?: string; children?: React.ReactNode }) => (
                  <CodeBlock inline={inline} className={className}>
                    {children}
                  </CodeBlock>
                ),
                // Clean paragraph styling
                p: ({ children }) => (
                  <p className="text-sm text-foreground/90 leading-relaxed my-2 first:mt-0 last:mb-0">
                    {children}
                  </p>
                ),
                // Headers
                h1: ({ children }) => (
                  <h1 className="text-lg font-semibold text-foreground mt-4 mb-2 first:mt-0">
                    {children}
                  </h1>
                ),
                h2: ({ children }) => (
                  <h2 className="text-base font-semibold text-foreground mt-4 mb-2 first:mt-0 flex items-center gap-2">
                    {children}
                  </h2>
                ),
                h3: ({ children }) => (
                  <h3 className="text-sm font-semibold text-foreground mt-3 mb-1.5 first:mt-0">
                    {children}
                  </h3>
                ),
                // Lists
                ul: ({ children }) => (
                  <ul className="text-sm text-foreground/90 my-2 ml-4 space-y-1 list-disc marker:text-muted-foreground/50">
                    {children}
                  </ul>
                ),
                ol: ({ children }) => (
                  <ol className="text-sm text-foreground/90 my-2 ml-4 space-y-1 list-decimal marker:text-muted-foreground/50">
                    {children}
                  </ol>
                ),
                li: ({ children }) => (
                  <li className="text-sm leading-relaxed pl-1">{children}</li>
                ),
                // Links
                a: ({ href, children }) => (
                  <a
                    href={href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-primary hover:underline"
                  >
                    {children}
                  </a>
                ),
                // Blockquotes
                blockquote: ({ children }) => (
                  <blockquote className="border-l-2 border-primary/30 pl-3 my-3 text-sm text-muted-foreground italic">
                    {children}
                  </blockquote>
                ),
                // Horizontal rule
                hr: () => <hr className="my-4 border-border/50" />,
                // Strong/Bold
                strong: ({ children }) => (
                  <strong className="font-semibold text-foreground">{children}</strong>
                ),
                // Emphasis/Italic
                em: ({ children }) => (
                  <em className="italic text-foreground/80">{children}</em>
                ),
                // Tables
                table: ({ children }) => (
                  <div className="my-3 overflow-x-auto rounded-lg border border-border/50">
                    <table className="w-full text-sm">{children}</table>
                  </div>
                ),
                thead: ({ children }) => (
                  <thead className="bg-muted/50 border-b border-border/50">
                    {children}
                  </thead>
                ),
                th: ({ children }) => (
                  <th className="px-3 py-2 text-left font-medium text-foreground">
                    {children}
                  </th>
                ),
                td: ({ children }) => (
                  <td className="px-3 py-2 text-foreground/80 border-t border-border/30">
                    {children}
                  </td>
                ),
              }}
            >
              {formattedContent}
            </ReactMarkdown>
          </div>
          
          {/* Image Action Buttons - show when annotation response with image context */}
          {showImageButtons && (
            <div className="flex flex-wrap items-center gap-2 mt-3">
              {/* View Original Image Button */}
              <button
                onClick={() => setShowOriginalModal(true)}
                className="inline-flex items-center gap-2 px-3 py-2 text-xs font-medium 
                  bg-muted/50 hover:bg-muted text-foreground/80 border border-border/50 
                  rounded-lg transition-all duration-200 hover:shadow-sm group"
              >
                <ImageIcon className="h-4 w-4 opacity-70" />
                <span>View Original Image</span>
              </button>
              
              {/* View Annotated Image Button - only show if coordinates detected */}
              {hasCoordinates && (
                <button
                  onClick={() => setShowAnnotatedModal(true)}
                  className="inline-flex items-center gap-2 px-3 py-2 text-xs font-medium 
                    bg-primary/10 hover:bg-primary/20 text-primary border border-primary/20 
                    rounded-lg transition-all duration-200 hover:shadow-md group"
                >
                  <Highlighter className="h-4 w-4 group-hover:scale-110 transition-transform" />
                  <span>View Annotated Image ({coordinates.length})</span>
                  <ExternalLink className="h-3 w-3 opacity-60" />
                </button>
              )}
              
              {/* If no coordinates found, show a hint */}
              {!hasCoordinates && (
                <span className="text-xs text-muted-foreground/60 italic">
                  No bounding boxes detected in response
                </span>
              )}
            </div>
          )}
          
          {/* Original Image Modal */}
          {showOriginalModal && imageUrl && (
            <AnnotationModal
              imageUrl={imageUrl}
              responseText=""
              annotations={[]}
              isOpen={showOriginalModal}
              onClose={() => setShowOriginalModal(false)}
              title="Original Image"
            />
          )}
          
          {/* Annotated Image Modal */}
          {showAnnotatedModal && imageUrl && (
            <AnnotationModal
              imageUrl={imageUrl}
              responseText={content}
              annotations={coordinates}
              filterKeywords={filterKeywords}
              isOpen={showAnnotatedModal}
              onClose={() => setShowAnnotatedModal(false)}
              title="Annotated Image"
            />
          )}
        </div>
        {showTimestamp && timestamp && (
          <span className="text-[10px] text-muted-foreground/50 px-1">
            {timestamp.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
          </span>
        )}
      </div>
    </div>
  );
});

// ============================================================================
// Loading Indicator
// ============================================================================

export function ChatLoadingIndicator() {
  return (
    <div className="flex justify-start">
      <div className="bg-muted/50 rounded-2xl rounded-bl-md px-4 py-3">
        <div className="flex items-center gap-1.5">
          <div className="w-1.5 h-1.5 bg-foreground/40 rounded-full animate-bounce" />
          <div className="w-1.5 h-1.5 bg-foreground/40 rounded-full animate-bounce [animation-delay:0.15s]" />
          <div className="w-1.5 h-1.5 bg-foreground/40 rounded-full animate-bounce [animation-delay:0.3s]" />
        </div>
      </div>
    </div>
  );
}

export default ChatMessage;
