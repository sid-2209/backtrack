"use client";

import * as React from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useBulkSelectionStore } from "@/lib/store";
import { Button } from "@/components/ui/button";
import {
  Trash2,
  Download,
  Tag,
  FolderPlus,
  X,
  CheckSquare,
  Square,
  AlertTriangle,
} from "lucide-react";

interface BulkOperationsBarProps {
  totalCount: number;
  onDelete?: () => Promise<void>;
  onExport?: () => Promise<void>;
  onTag?: (tags: string[]) => Promise<void>;
  onMove?: (folderId: string) => Promise<void>;
  isDeleting?: boolean;
}

export function BulkOperationsBar({
  totalCount,
  onDelete,
  onExport,
  onTag,
  onMove,
  isDeleting = false,
}: BulkOperationsBarProps) {
  const { selectedIds, clearSelection, setSelecting, isSelecting } =
    useBulkSelectionStore();
  const [showDeleteConfirm, setShowDeleteConfirm] = React.useState(false);

  const selectedCount = selectedIds.size;
  const hasSelection = selectedCount > 0;
  const allSelected = selectedCount === totalCount && totalCount > 0;

  const handleSelectAll = () => {
    if (allSelected) {
      clearSelection();
    } else {
      // Trigger selection mode - parent should provide IDs
      setSelecting(true);
    }
  };

  const handleDelete = async () => {
    if (onDelete) {
      await onDelete();
      setShowDeleteConfirm(false);
      clearSelection();
    }
  };

  return (
    <>
      {/* Selection Mode Bar */}
      <AnimatePresence>
        {(isSelecting || hasSelection) && (
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            className="sticky top-0 z-40 -mx-6 mb-4 border-b bg-accent/50 backdrop-blur-sm px-6 py-3"
          >
            <div className="flex items-center justify-between">
              {/* Left: Selection info */}
              <div className="flex items-center gap-4">
                <button
                  onClick={handleSelectAll}
                  className="flex items-center gap-2 text-sm"
                >
                  {allSelected ? (
                    <CheckSquare className="h-4 w-4 text-primary" />
                  ) : (
                    <Square className="h-4 w-4" />
                  )}
                  {allSelected ? "Deselect all" : "Select all"}
                </button>
                <span className="text-sm text-muted-foreground">
                  {selectedCount} of {totalCount} selected
                </span>
              </div>

              {/* Right: Actions */}
              <div className="flex items-center gap-2">
                {onExport && (
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={!hasSelection}
                    onClick={onExport}
                    className="gap-2"
                  >
                    <Download className="h-4 w-4" />
                    Export
                  </Button>
                )}

                {onTag && (
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={!hasSelection}
                    onClick={() => onTag([])}
                    className="gap-2"
                  >
                    <Tag className="h-4 w-4" />
                    Tag
                  </Button>
                )}

                {onMove && (
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={!hasSelection}
                    onClick={() => onMove("")}
                    className="gap-2"
                  >
                    <FolderPlus className="h-4 w-4" />
                    Move
                  </Button>
                )}

                {onDelete && (
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={!hasSelection}
                    onClick={() => setShowDeleteConfirm(true)}
                    className="gap-2 text-destructive hover:text-destructive hover:bg-destructive/10"
                  >
                    <Trash2 className="h-4 w-4" />
                    Delete
                  </Button>
                )}

                <div className="mx-2 h-4 w-px bg-border" />

                <Button
                  variant="ghost"
                  size="sm"
                  onClick={clearSelection}
                  className="gap-2"
                >
                  <X className="h-4 w-4" />
                  Cancel
                </Button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Delete Confirmation Modal */}
      <AnimatePresence>
        {showDeleteConfirm && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 z-50 bg-background/80 backdrop-blur-sm"
              onClick={() => setShowDeleteConfirm(false)}
            />
            <motion.div
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.95 }}
              className="fixed left-1/2 top-1/2 z-50 w-full max-w-md -translate-x-1/2 -translate-y-1/2"
            >
              <div className="rounded-lg border bg-card p-6 shadow-lg">
                <div className="flex items-start gap-4">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-destructive/10">
                    <AlertTriangle className="h-5 w-5 text-destructive" />
                  </div>
                  <div className="flex-1">
                    <h3 className="text-lg font-semibold">Delete Memories</h3>
                    <p className="mt-1 text-sm text-muted-foreground">
                      Are you sure you want to delete {selectedCount} {selectedCount === 1 ? "memory" : "memories"}? 
                      This action cannot be undone.
                    </p>
                  </div>
                </div>

                <div className="mt-6 flex justify-end gap-3">
                  <Button
                    variant="outline"
                    onClick={() => setShowDeleteConfirm(false)}
                    disabled={isDeleting}
                  >
                    Cancel
                  </Button>
                  <Button
                    variant="destructive"
                    onClick={handleDelete}
                    disabled={isDeleting}
                    className="gap-2"
                  >
                    {isDeleting ? (
                      <>
                        <span className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
                        Deleting...
                      </>
                    ) : (
                      <>
                        <Trash2 className="h-4 w-4" />
                        Delete {selectedCount} {selectedCount === 1 ? "memory" : "memories"}
                      </>
                    )}
                  </Button>
                </div>
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </>
  );
}
