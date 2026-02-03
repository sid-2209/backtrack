"use client";

import * as React from "react";
import { useVirtualizer } from "@tanstack/react-virtual";

interface VirtualizedListProps<T> {
  items: T[];
  renderItem: (item: T, index: number) => React.ReactNode;
  estimateSize: number;
  overscan?: number;
  className?: string;
  gap?: number;
  direction?: "vertical" | "horizontal";
}

export function VirtualizedList<T>({
  items,
  renderItem,
  estimateSize,
  overscan = 5,
  className = "",
  gap = 0,
  direction = "vertical",
}: VirtualizedListProps<T>) {
  const parentRef = React.useRef<HTMLDivElement>(null);

  const virtualizer = useVirtualizer({
    count: items.length,
    getScrollElement: () => parentRef.current,
    estimateSize: () => estimateSize,
    overscan,
    gap,
    horizontal: direction === "horizontal",
  });

  const virtualItems = virtualizer.getVirtualItems();

  return (
    <div
      ref={parentRef}
      className={`overflow-auto ${className}`}
      style={{
        contain: "strict",
      }}
    >
      <div
        style={{
          height: direction === "vertical" ? `${virtualizer.getTotalSize()}px` : "100%",
          width: direction === "horizontal" ? `${virtualizer.getTotalSize()}px` : "100%",
          position: "relative",
        }}
      >
        {virtualItems.map((virtualItem) => (
          <div
            key={virtualItem.key}
            data-index={virtualItem.index}
            ref={virtualizer.measureElement}
            style={{
              position: "absolute",
              top: direction === "vertical" ? 0 : undefined,
              left: direction === "horizontal" ? 0 : undefined,
              width: direction === "vertical" ? "100%" : undefined,
              height: direction === "horizontal" ? "100%" : undefined,
              transform:
                direction === "vertical"
                  ? `translateY(${virtualItem.start}px)`
                  : `translateX(${virtualItem.start}px)`,
            }}
          >
            {renderItem(items[virtualItem.index], virtualItem.index)}
          </div>
        ))}
      </div>
    </div>
  );
}

// Grid virtualization for memory cards
interface VirtualizedGridProps<T> {
  items: T[];
  renderItem: (item: T, index: number) => React.ReactNode;
  columns: number;
  rowHeight: number;
  gap?: number;
  className?: string;
  overscan?: number;
}

export function VirtualizedGrid<T>({
  items,
  renderItem,
  columns,
  rowHeight,
  gap = 16,
  className = "",
  overscan = 3,
}: VirtualizedGridProps<T>) {
  const parentRef = React.useRef<HTMLDivElement>(null);
  const rowCount = Math.ceil(items.length / columns);

  const rowVirtualizer = useVirtualizer({
    count: rowCount,
    getScrollElement: () => parentRef.current,
    estimateSize: () => rowHeight + gap,
    overscan,
  });

  const virtualRows = rowVirtualizer.getVirtualItems();

  return (
    <div
      ref={parentRef}
      className={`overflow-auto ${className}`}
      style={{ contain: "strict" }}
    >
      <div
        style={{
          height: `${rowVirtualizer.getTotalSize()}px`,
          width: "100%",
          position: "relative",
        }}
      >
        {virtualRows.map((virtualRow) => {
          const rowStartIndex = virtualRow.index * columns;
          const rowItems = items.slice(rowStartIndex, rowStartIndex + columns);

          return (
            <div
              key={virtualRow.key}
              style={{
                position: "absolute",
                top: 0,
                left: 0,
                width: "100%",
                height: `${rowHeight}px`,
                transform: `translateY(${virtualRow.start}px)`,
              }}
            >
              <div
                className="grid"
                style={{
                  gridTemplateColumns: `repeat(${columns}, 1fr)`,
                  gap: `${gap}px`,
                }}
              >
                {rowItems.map((item, colIndex) => (
                  <div key={rowStartIndex + colIndex}>
                    {renderItem(item, rowStartIndex + colIndex)}
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// Infinite scroll wrapper
interface InfiniteScrollProps {
  children: React.ReactNode;
  onLoadMore: () => void;
  hasMore: boolean;
  isLoading: boolean;
  threshold?: number;
  className?: string;
  loadingIndicator?: React.ReactNode;
}

export function InfiniteScroll({
  children,
  onLoadMore,
  hasMore,
  isLoading,
  threshold = 200,
  className = "",
  loadingIndicator,
}: InfiniteScrollProps) {
  const containerRef = React.useRef<HTMLDivElement>(null);
  const loadingRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    const container = containerRef.current;
    const loading = loadingRef.current;

    if (!container || !loading || !hasMore) return;

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting && !isLoading && hasMore) {
          onLoadMore();
        }
      },
      {
        root: container,
        rootMargin: `${threshold}px`,
        threshold: 0,
      }
    );

    observer.observe(loading);

    return () => observer.disconnect();
  }, [hasMore, isLoading, onLoadMore, threshold]);

  return (
    <div ref={containerRef} className={`overflow-auto ${className}`}>
      {children}

      {/* Loading trigger */}
      <div ref={loadingRef} className="h-1" />

      {/* Loading indicator */}
      {isLoading && (
        <div className="flex items-center justify-center py-4">
          {loadingIndicator || (
            <div className="h-6 w-6 animate-spin rounded-full border-2 border-primary border-t-transparent" />
          )}
        </div>
      )}

      {/* End of list */}
      {!hasMore && !isLoading && (
        <div className="py-4 text-center text-sm text-muted-foreground">
          No more items to load
        </div>
      )}
    </div>
  );
}

// Export hook for manual control
export function useInfiniteScroll(options: {
  hasMore: boolean;
  isLoading: boolean;
  onLoadMore: () => void;
  threshold?: number;
}) {
  const { hasMore, isLoading, onLoadMore, threshold = 200 } = options;
  const observerRef = React.useRef<IntersectionObserver | null>(null);

  const lastElementRef = React.useCallback(
    (node: HTMLElement | null) => {
      if (isLoading) return;
      if (observerRef.current) observerRef.current.disconnect();

      observerRef.current = new IntersectionObserver(
        (entries) => {
          if (entries[0].isIntersecting && hasMore) {
            onLoadMore();
          }
        },
        {
          rootMargin: `${threshold}px`,
        }
      );

      if (node) observerRef.current.observe(node);
    },
    [isLoading, hasMore, onLoadMore, threshold]
  );

  return { lastElementRef };
}
