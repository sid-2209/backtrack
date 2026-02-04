"use client";

import React, { useState, useEffect } from "react";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { 
  ImageAnnotationOverlay, 
  parseCoordinatesFromText,
  type AnnotationBox 
} from "./image-annotation-overlay";
import { playgroundAPI } from "@/lib/playground-api";

// ============================================================================
// Types
// ============================================================================

export interface AnnotationModalProps {
  isOpen: boolean;
  onClose: () => void;
  annotations: AnnotationBox[];
  title?: string;
  /** Memory ID to fetch image from - mutually exclusive with imageUrl */
  memoryId?: string;
  /** Direct image URL - mutually exclusive with memoryId */
  imageUrl?: string;
  /** VLM response text to parse for annotations (alternative to annotations prop) */
  responseText?: string;
  /** Filter keywords to show only matching annotations */
  filterKeywords?: string[];
}

// ============================================================================
// Annotation Modal
// ============================================================================

export function AnnotationModal({
  isOpen,
  onClose,
  memoryId,
  imageUrl,
  annotations: propAnnotations,
  responseText,
  title = "Image Annotation",
  filterKeywords,
}: AnnotationModalProps) {
  const [imageBase64, setImageBase64] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Parse annotations from responseText if not provided directly
  // Apply keyword filtering if filterKeywords provided
  const annotations = propAnnotations?.length 
    ? propAnnotations 
    : (responseText ? parseCoordinatesFromText(responseText, filterKeywords) : []);

  // Fetch memory image when modal opens (if memoryId provided)
  useEffect(() => {
    if (!isOpen) return;

    // If direct imageUrl provided, use it
    if (imageUrl) {
      setImageBase64(imageUrl);
      return;
    }

    // Otherwise, fetch from memoryId
    if (!memoryId) return;

    const fetchImage = async () => {
      setIsLoading(true);
      setError(null);

      try {
        // Get the full resolution image
        const response = await playgroundAPI.getMemoryImageBase64(memoryId, "full");
        setImageBase64(response.data_uri);
      } catch (err) {
        console.error("Failed to fetch memory image:", err);
        setError("Failed to load image. Please try again.");
      } finally {
        setIsLoading(false);
      }
    };

    fetchImage();
  }, [isOpen, memoryId, imageUrl]);

  // Close on escape
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };

    if (isOpen) {
      window.addEventListener("keydown", handleKeyDown);
      document.body.style.overflow = "hidden";
    }

    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = "";
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div 
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className={cn(
          "relative w-[90vw] max-w-4xl max-h-[90vh] rounded-xl border border-border/50 bg-background shadow-2xl overflow-hidden",
          "animate-in fade-in-0 zoom-in-95 duration-200"
        )}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-4 py-3 border-b border-border/50">
          <div className="flex items-center gap-2">
            <h2 className="text-sm font-medium">{title}</h2>
            {annotations.length > 0 && (
              <span className="text-xs px-2 py-0.5 rounded-full bg-primary/10 text-primary">
                {annotations.length} annotation{annotations.length !== 1 ? 's' : ''}
              </span>
            )}
          </div>
          <Button variant="ghost" size="sm" onClick={onClose} className="h-7 w-7 p-0">
            <X className="h-4 w-4" />
          </Button>
        </div>

        {/* Content */}
        <div className="p-4 overflow-auto max-h-[calc(90vh-60px)]">
          {isLoading ? (
            <div className="flex items-center justify-center py-12">
              <div className="flex flex-col items-center gap-3">
                <div className="w-10 h-10 border-2 border-primary border-t-transparent rounded-full animate-spin" />
                <span className="text-sm text-muted-foreground">Loading image...</span>
              </div>
            </div>
          ) : error ? (
            <div className="flex items-center justify-center py-12">
              <div className="text-center">
                <p className="text-sm text-destructive mb-2">{error}</p>
                <Button variant="outline" size="sm" onClick={onClose}>
                  Close
                </Button>
              </div>
            </div>
          ) : imageBase64 ? (
            <ImageAnnotationOverlay
              imageUrl=""
              imageBase64={imageBase64}
              annotations={annotations}
              title={memoryId ? `Memory: ${memoryId.slice(0, 8)}...` : title}
            />
          ) : null}
        </div>
      </div>
    </div>
  );
}

// ============================================================================
// Hook for Detecting Annotation Requests in Messages
// ============================================================================

interface AnnotationRequest {
  hasCoordinates: boolean;
  hasOverlayRequest: boolean;
  coordinates: AnnotationBox[];
}

export function useAnnotationDetection(messageContent: string): AnnotationRequest {
  const coordinates = parseCoordinatesFromText(messageContent);
  
  // Check if message contains overlay request keywords
  const overlayKeywords = [
    "overlay",
    "annotate",
    "highlight",
    "mark on image",
    "draw on image",
    "show on image",
    "visualize on",
    "bounding box",
    "download overlay",
    "download image",
  ];
  
  const hasOverlayRequest = overlayKeywords.some((keyword) =>
    messageContent.toLowerCase().includes(keyword)
  );

  return {
    hasCoordinates: coordinates.length > 0,
    hasOverlayRequest,
    coordinates,
  };
}

// ============================================================================
// Extract Memory ID from Message Context
// ============================================================================

export function extractMemoryIdFromContext(
  messages: Array<{ role: string; content: string }>
): string | null {
  // Look for memory ID patterns in recent messages
  const memoryIdPattern = /memory[_\s]?id[:\s]*([a-f0-9-]{36})/i;
  const atMemPattern = /@mem:([a-f0-9-]{36})/i;
  const shortIdPattern = /([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})/i;

  // Search from most recent to oldest
  for (let i = messages.length - 1; i >= 0; i--) {
    const content = messages[i].content;
    
    let match = content.match(memoryIdPattern);
    if (match) return match[1];
    
    match = content.match(atMemPattern);
    if (match) return match[1];
    
    match = content.match(shortIdPattern);
    if (match) return match[1];
  }

  return null;
}

export default AnnotationModal;
