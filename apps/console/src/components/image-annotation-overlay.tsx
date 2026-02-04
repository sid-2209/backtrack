"use client";

import React, { useRef, useEffect, useState, useCallback } from "react";
import { cn } from "@/lib/utils";
import { Download, ZoomIn, ZoomOut, RotateCcw, Eye, EyeOff, Copy, Check } from "lucide-react";
import { Button } from "@/components/ui/button";

// ============================================================================
// Types
// ============================================================================

export interface AnnotationBox {
  id: string;
  label: string;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  color?: string;
  confidence?: number;
}

export interface ImageAnnotationOverlayProps {
  imageUrl: string;
  imageBase64?: string;
  annotations: AnnotationBox[];
  title?: string;
  className?: string;
  onDownload?: (dataUrl: string) => void;
}

// ============================================================================
// Color Palette for Annotations
// ============================================================================

const ANNOTATION_COLORS = [
  "#22c55e", // green
  "#eab308", // yellow  
  "#3b82f6", // blue
  "#ef4444", // red
  "#a855f7", // purple
  "#f97316", // orange
  "#06b6d4", // cyan
  "#ec4899", // pink
];

function getAnnotationColor(index: number): string {
  return ANNOTATION_COLORS[index % ANNOTATION_COLORS.length];
}

// ============================================================================
// Parse Coordinates from Text
// ============================================================================

/**
 * Parse coordinates from VLM response text
 * 
 * @param text - VLM response containing bounding box coordinates
 * @param filterKeywords - Optional array of keywords to filter results (only show matching labels)
 * @returns Array of annotation boxes
 */
export function parseCoordinatesFromText(text: string, filterKeywords?: string[]): AnnotationBox[] {
  const annotations: AnnotationBox[] = [];
  let id = 0;
  
  // Normalize filter keywords for case-insensitive matching
  const normalizedKeywords = filterKeywords?.map(k => k.toLowerCase().trim()) || [];
  
  // Try to extract LABELED annotations first (most reliable)
  // Pattern: Text: "diabetes" Bounding box: x1=48, 295, 950, 315
  // Also handles: Text: "health" Bounding box: x1="150", y1="177, 293, 293, 198"
  const labeledPatterns = [
    // Pattern A: Text: "label" Bounding box: x1=N, N, N, N
    /[Tt]ext[:\s]*["']([^"']+)["'][^B]*[Bb]ounding\s*[Bb]ox[:\s]*x1[=:]?\s*["']?(\d+)["']?,\s*["']?(\d+)["']?,\s*["']?(\d+)["']?,\s*["']?(\d+)["']?/gi,
    // Pattern B: Text: "label" Bounding box: x1="N", y1="N, N, N" (malformed VLM output)
    /[Tt]ext[:\s]*["']([^"']+)["'][^B]*[Bb]ounding\s*[Bb]ox[:\s]*x1[=:]?\s*["']?(\d+)["']?,?\s*y1[=:]?\s*["']?(\d+),?\s*(\d+),?\s*(\d+)/gi,
  ];
  
  let match;
  const seenLabels = new Set<string>(); // Avoid duplicates
  
  for (const pattern of labeledPatterns) {
    pattern.lastIndex = 0; // Reset regex
    while ((match = pattern.exec(text)) !== null) {
      const label = match[1].trim();
      const labelLower = label.toLowerCase();
      
      // Skip duplicates
      if (seenLabels.has(labelLower)) continue;
      
      // If filter keywords provided, only include matching labels
      if (normalizedKeywords.length > 0) {
        const matchesKeyword = normalizedKeywords.some(keyword => 
          labelLower.includes(keyword) || keyword.includes(labelLower)
        );
        if (!matchesKeyword) continue;
      }
      
      seenLabels.add(labelLower);
      
      const coords = {
        x1: parseInt(match[2]),
        y1: parseInt(match[3]),
        x2: parseInt(match[4]),
        y2: parseInt(match[5]),
      };
      
      // Validate coordinates (must be positive and x2 > x1, y2 > y1)
      if (coords.x1 >= 0 && coords.y1 >= 0 && 
          coords.x2 > coords.x1 && coords.y2 > coords.y1 &&
          coords.x2 < 10000 && coords.y2 < 10000) { // Reasonable bounds
        annotations.push({
          id: `annotation-${id++}`,
          label: label.slice(0, 50),
          ...coords,
          color: getAnnotationColor(annotations.length),
        });
      }
    }
  }
  
  // If labeled patterns found matches, return those
  if (annotations.length > 0) {
    return annotations;
  }
  
  // Fallback: Try unlabeled patterns
  // Pattern 1: Full format - x1=120, y1=310, x2=880, y2=350
  const pattern1 = /x1[=:]?\s*(\d+),?\s*y1[=:]?\s*(\d+),?\s*x2[=:]?\s*(\d+),?\s*y2[=:]?\s*(\d+)/gi;
  
  // Pattern 2: Shortened format - x1=48, 295, 950, 315 (VLM often outputs this)
  const pattern2 = /x1[=:]?\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)/gi;
  
  // Pattern 3: Bracket format - [48, 295, 950, 315] or (48, 295, 950, 315)
  const pattern3 = /[\[(](\d+),\s*(\d+),\s*(\d+),\s*(\d+)[\])]/g;

  const patterns = [pattern1, pattern2, pattern3];
  
  for (const pattern of patterns) {
    pattern.lastIndex = 0;
    while ((match = pattern.exec(text)) !== null) {
      const coords = {
        x1: parseInt(match[1]),
        y1: parseInt(match[2]),
        x2: parseInt(match[3]),
        y2: parseInt(match[4]),
      };
      
      // Validate coordinates
      if (coords.x1 >= 0 && coords.y1 >= 0 && 
          coords.x2 > coords.x1 && coords.y2 > coords.y1 &&
          coords.x2 < 10000 && coords.y2 < 10000) {
        annotations.push({
          id: `annotation-${id++}`,
          label: `Region ${annotations.length + 1}`,
          ...coords,
          color: getAnnotationColor(annotations.length),
        });
      }
    }
    if (annotations.length > 0) break; // Use first pattern that works
  }
  
  return annotations;
}

// ============================================================================
// Image Annotation Overlay Component
// ============================================================================

export function ImageAnnotationOverlay({
  imageUrl,
  imageBase64,
  annotations,
  title = "Annotated Image",
  className,
  onDownload,
}: ImageAnnotationOverlayProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const [imageLoaded, setImageLoaded] = useState(false);
  const [showAnnotations, setShowAnnotations] = useState(true);
  const [zoom, setZoom] = useState(1);
  const [copied, setCopied] = useState(false);
  const [downloadUrl, setDownloadUrl] = useState<string | null>(null);
  const imageRef = useRef<HTMLImageElement | null>(null);

  // Load image and get dimensions
  useEffect(() => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    
    img.onload = () => {
      setImageLoaded(true);
      imageRef.current = img;
    };
    
    img.onerror = () => {
      console.error("Failed to load image for annotation");
    };
    
    // Prefer base64 for reliable loading
    img.src = imageBase64 || imageUrl;
  }, [imageUrl, imageBase64]);

  // Render annotations on canvas
  const renderCanvas = useCallback(() => {
    if (!canvasRef.current || !imageLoaded || !imageRef.current) return;

    const canvas = canvasRef.current;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const img = imageRef.current;
    
    // Set canvas size to image size
    canvas.width = img.width;
    canvas.height = img.height;

    // Draw image
    ctx.drawImage(img, 0, 0);

    if (!showAnnotations) {
      return;
    }

    // Draw annotations
    annotations.forEach((annotation, index) => {
      const color = annotation.color || getAnnotationColor(index);
      const { x1, y1, x2, y2, label } = annotation;
      const width = x2 - x1;
      const height = y2 - y1;

      // Draw semi-transparent fill
      ctx.fillStyle = color + "20"; // 20 = ~12% opacity in hex
      ctx.fillRect(x1, y1, width, height);

      // Draw border
      ctx.strokeStyle = color;
      ctx.lineWidth = 3;
      ctx.strokeRect(x1, y1, width, height);

      // Draw label background
      ctx.font = "bold 14px system-ui, -apple-system, sans-serif";
      const textMetrics = ctx.measureText(label);
      const textHeight = 18;
      const padding = 6;
      const labelWidth = textMetrics.width + padding * 2;
      const labelHeight = textHeight + padding;

      // Position label above the box, or inside if no room
      let labelY = y1 - labelHeight - 2;
      if (labelY < 0) {
        labelY = y1 + 2;
      }

      // Label background
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.roundRect(x1, labelY, labelWidth, labelHeight, 4);
      ctx.fill();

      // Label text
      ctx.fillStyle = "#ffffff";
      ctx.fillText(label, x1 + padding, labelY + textHeight);

      // Draw index number in corner
      const indexLabel = `${index + 1}`;
      ctx.font = "bold 12px system-ui";
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(x2 - 12, y1 + 12, 10, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "#ffffff";
      ctx.textAlign = "center";
      ctx.fillText(indexLabel, x2 - 12, y1 + 16);
      ctx.textAlign = "left";
    });

    // Generate download URL
    const dataUrl = canvas.toDataURL("image/png");
    setDownloadUrl(dataUrl);
  }, [annotations, imageLoaded, showAnnotations]);

  // Re-render when dependencies change
  useEffect(() => {
    renderCanvas();
  }, [renderCanvas]);

  // Download handler
  const handleDownload = () => {
    if (!downloadUrl) return;

    const link = document.createElement("a");
    link.download = `backtrack-annotated-${Date.now()}.png`;
    link.href = downloadUrl;
    link.click();

    onDownload?.(downloadUrl);
  };

  // Copy to clipboard
  const handleCopy = async () => {
    if (!canvasRef.current) return;

    try {
      const blob = await new Promise<Blob>((resolve, reject) => {
        canvasRef.current?.toBlob((blob) => {
          if (blob) resolve(blob);
          else reject(new Error("Failed to create blob"));
        }, "image/png");
      });

      await navigator.clipboard.write([
        new ClipboardItem({ "image/png": blob }),
      ]);

      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      console.error("Failed to copy image:", err);
    }
  };

  // Zoom controls
  const handleZoomIn = () => setZoom((z) => Math.min(z + 0.25, 3));
  const handleZoomOut = () => setZoom((z) => Math.max(z - 0.25, 0.5));
  const handleResetZoom = () => setZoom(1);

  if (!imageLoaded) {
    return (
      <div className={cn("flex items-center justify-center bg-muted/30 rounded-lg p-8", className)}>
        <div className="flex flex-col items-center gap-2">
          <div className="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin" />
          <span className="text-sm text-muted-foreground">Loading image...</span>
        </div>
      </div>
    );
  }

  return (
    <div className={cn("flex flex-col gap-3", className)}>
      {/* Header with controls */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium">{title}</span>
          <span className="text-xs text-muted-foreground">
            ({annotations.length} annotation{annotations.length !== 1 ? "s" : ""})
          </span>
        </div>
        <div className="flex items-center gap-1">
          {/* Toggle annotations */}
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setShowAnnotations(!showAnnotations)}
            className="h-7 px-2"
          >
            {showAnnotations ? (
              <Eye className="h-3.5 w-3.5" />
            ) : (
              <EyeOff className="h-3.5 w-3.5" />
            )}
          </Button>

          {/* Zoom controls */}
          <Button
            variant="ghost"
            size="sm"
            onClick={handleZoomOut}
            disabled={zoom <= 0.5}
            className="h-7 px-2"
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </Button>
          <span className="text-xs text-muted-foreground w-10 text-center">
            {Math.round(zoom * 100)}%
          </span>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleZoomIn}
            disabled={zoom >= 3}
            className="h-7 px-2"
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleResetZoom}
            className="h-7 px-2"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </Button>

          {/* Copy & Download */}
          <div className="w-px h-4 bg-border mx-1" />
          <Button
            variant="ghost"
            size="sm"
            onClick={handleCopy}
            className="h-7 px-2"
          >
            {copied ? (
              <Check className="h-3.5 w-3.5 text-green-500" />
            ) : (
              <Copy className="h-3.5 w-3.5" />
            )}
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={handleDownload}
            className="h-7 px-3 gap-1.5"
          >
            <Download className="h-3.5 w-3.5" />
            <span className="text-xs">Download PNG</span>
          </Button>
        </div>
      </div>

      {/* Canvas container */}
      <div
        ref={containerRef}
        className="relative overflow-auto rounded-lg border border-border bg-muted/20"
        style={{ maxHeight: "500px" }}
      >
        <div
          style={{
            transform: `scale(${zoom})`,
            transformOrigin: "top left",
            transition: "transform 0.2s ease",
          }}
        >
          <canvas
            ref={canvasRef}
            className="block"
            style={{
              maxWidth: zoom === 1 ? "100%" : "none",
            }}
          />
        </div>
      </div>

      {/* Annotation legend */}
      {annotations.length > 0 && showAnnotations && (
        <div className="flex flex-wrap gap-2">
          {annotations.map((annotation, index) => (
            <div
              key={annotation.id}
              className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-muted/50 text-xs"
            >
              <div
                className="w-3 h-3 rounded-sm"
                style={{ backgroundColor: annotation.color || getAnnotationColor(index) }}
              />
              <span className="text-muted-foreground">{index + 1}.</span>
              <span className="font-medium truncate max-w-[150px]">{annotation.label}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ============================================================================
// Inline Annotation Renderer (for chat messages)
// ============================================================================

interface InlineAnnotationProps {
  /** Reserved for future use - memory ID for fetching original image */
  memoryId?: string;
  coordinates: AnnotationBox[];
  onExpand?: () => void;
}

export function InlineAnnotationPreview({
  coordinates,
  onExpand,
}: InlineAnnotationProps) {
  return (
    <div className="mt-3 p-3 rounded-lg border border-border bg-muted/20">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs font-medium text-muted-foreground">
          📍 {coordinates.length} region{coordinates.length !== 1 ? "s" : ""} detected
        </span>
        <Button variant="ghost" size="sm" onClick={onExpand} className="h-6 text-xs">
          View Overlay
        </Button>
      </div>
      <div className="flex flex-wrap gap-1">
        {coordinates.map((coord, i) => (
          <span
            key={coord.id}
            className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] bg-background"
          >
            <span
              className="w-2 h-2 rounded-sm"
              style={{ backgroundColor: coord.color || getAnnotationColor(i) }}
            />
            {coord.label}
          </span>
        ))}
      </div>
    </div>
  );
}

export default ImageAnnotationOverlay;
