"use client";

import * as React from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Check, X, Pencil } from "lucide-react";

interface InlineEditProps {
  value: string;
  onSave: (value: string) => Promise<void>;
  placeholder?: string;
  className?: string;
  inputClassName?: string;
  maxLength?: number;
  multiline?: boolean;
}

export function InlineEdit({
  value,
  onSave,
  placeholder = "Click to edit...",
  className = "",
  inputClassName = "",
  maxLength = 500,
  multiline = false,
}: InlineEditProps) {
  const [isEditing, setIsEditing] = React.useState(false);
  const [editValue, setEditValue] = React.useState(value);
  const [isSaving, setIsSaving] = React.useState(false);
  const inputRef = React.useRef<HTMLInputElement | HTMLTextAreaElement>(null);

  React.useEffect(() => {
    setEditValue(value);
  }, [value]);

  React.useEffect(() => {
    if (isEditing && inputRef.current) {
      inputRef.current.focus();
      inputRef.current.select();
    }
  }, [isEditing]);

  const handleSave = async () => {
    if (editValue.trim() === value.trim()) {
      setIsEditing(false);
      return;
    }

    setIsSaving(true);
    try {
      await onSave(editValue.trim());
      setIsEditing(false);
    } catch {
      // Reset to original value on error
      setEditValue(value);
    } finally {
      setIsSaving(false);
    }
  };

  const handleCancel = () => {
    setEditValue(value);
    setIsEditing(false);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !multiline) {
      e.preventDefault();
      handleSave();
    } else if (e.key === "Enter" && multiline && (e.metaKey || e.ctrlKey)) {
      e.preventDefault();
      handleSave();
    } else if (e.key === "Escape") {
      handleCancel();
    }
  };

  if (isEditing) {
    return (
      <div className={`relative ${className}`}>
        {multiline ? (
          <textarea
            ref={inputRef as React.RefObject<HTMLTextAreaElement>}
            value={editValue}
            onChange={(e) => setEditValue(e.target.value)}
            onKeyDown={handleKeyDown}
            onBlur={handleSave}
            maxLength={maxLength}
            className={`w-full rounded-md border bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary resize-none ${inputClassName}`}
            rows={3}
            disabled={isSaving}
          />
        ) : (
          <input
            ref={inputRef as React.RefObject<HTMLInputElement>}
            type="text"
            value={editValue}
            onChange={(e) => setEditValue(e.target.value)}
            onKeyDown={handleKeyDown}
            onBlur={handleSave}
            maxLength={maxLength}
            className={`w-full rounded-md border bg-background px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary ${inputClassName}`}
            disabled={isSaving}
          />
        )}

        {/* Actions */}
        <div className="absolute right-2 top-1/2 -translate-y-1/2 flex items-center gap-1">
          <button
            onClick={handleSave}
            disabled={isSaving}
            className="rounded p-1 text-success hover:bg-success/10 transition-colors"
            aria-label="Save"
          >
            {isSaving ? (
              <span className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
            ) : (
              <Check className="h-4 w-4" />
            )}
          </button>
          <button
            onClick={handleCancel}
            disabled={isSaving}
            className="rounded p-1 text-muted-foreground hover:bg-muted hover:text-foreground transition-colors"
            aria-label="Cancel"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Character count */}
        {maxLength && (
          <div className="absolute -bottom-5 right-0 text-[10px] text-muted-foreground">
            {editValue.length}/{maxLength}
          </div>
        )}
      </div>
    );
  }

  return (
    <button
      onClick={() => setIsEditing(true)}
      className={`group flex items-center gap-2 text-left hover:bg-accent/50 rounded-md px-2 py-1 -mx-2 -my-1 transition-colors ${className}`}
    >
      <span className={value ? "" : "text-muted-foreground italic"}>
        {value || placeholder}
      </span>
      <Pencil className="h-3 w-3 opacity-0 group-hover:opacity-100 text-muted-foreground transition-opacity" />
    </button>
  );
}

// Tag editor with inline add/remove
interface TagEditorProps {
  tags: string[];
  onSave: (tags: string[]) => Promise<void>;
  maxTags?: number;
  suggestions?: string[];
}

export function TagEditor({
  tags,
  onSave,
  maxTags = 10,
  suggestions = [],
}: TagEditorProps) {
  const [isEditing, setIsEditing] = React.useState(false);
  const [newTag, setNewTag] = React.useState("");
  const [localTags, setLocalTags] = React.useState(tags);
  const [isSaving, setIsSaving] = React.useState(false);
  const inputRef = React.useRef<HTMLInputElement>(null);

  React.useEffect(() => {
    setLocalTags(tags);
  }, [tags]);

  const handleAddTag = async () => {
    const trimmed = newTag.trim().toLowerCase();
    if (!trimmed || localTags.includes(trimmed) || localTags.length >= maxTags) {
      return;
    }

    const newTags = [...localTags, trimmed];
    setLocalTags(newTags);
    setNewTag("");
    
    setIsSaving(true);
    try {
      await onSave(newTags);
    } catch {
      setLocalTags(tags);
    } finally {
      setIsSaving(false);
    }
  };

  const handleRemoveTag = async (tagToRemove: string) => {
    const newTags = localTags.filter((t) => t !== tagToRemove);
    setLocalTags(newTags);

    setIsSaving(true);
    try {
      await onSave(newTags);
    } catch {
      setLocalTags(tags);
    } finally {
      setIsSaving(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter") {
      e.preventDefault();
      handleAddTag();
    } else if (e.key === "Escape") {
      setIsEditing(false);
      setNewTag("");
    }
  };

  return (
    <div className="space-y-2">
      {/* Tags display */}
      <div className="flex flex-wrap gap-1.5">
        <AnimatePresence mode="popLayout">
          {localTags.map((tag) => (
            <motion.span
              key={tag}
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.8 }}
              className="group inline-flex items-center gap-1 rounded-full bg-secondary px-2.5 py-0.5 text-xs"
            >
              {tag}
              <button
                onClick={() => handleRemoveTag(tag)}
                disabled={isSaving}
                className="rounded-full p-0.5 opacity-0 group-hover:opacity-100 hover:bg-destructive/20 hover:text-destructive transition-all"
                aria-label={`Remove ${tag}`}
              >
                <X className="h-3 w-3" />
              </button>
            </motion.span>
          ))}
        </AnimatePresence>

        {/* Add tag button/input */}
        {isEditing ? (
          <div className="relative">
            <input
              ref={inputRef}
              type="text"
              value={newTag}
              onChange={(e) => setNewTag(e.target.value)}
              onKeyDown={handleKeyDown}
              onBlur={() => {
                if (!newTag) setIsEditing(false);
              }}
              placeholder="Add tag..."
              className="h-6 w-24 rounded-full border bg-background px-2.5 text-xs focus:outline-none focus:ring-1 focus:ring-primary"
              disabled={isSaving}
              autoFocus
            />
          </div>
        ) : localTags.length < maxTags ? (
          <button
            onClick={() => setIsEditing(true)}
            className="inline-flex items-center gap-1 rounded-full border border-dashed px-2.5 py-0.5 text-xs text-muted-foreground hover:border-primary hover:text-primary transition-colors"
          >
            + Add tag
          </button>
        ) : null}
      </div>

      {/* Suggestions */}
      {isEditing && suggestions.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {suggestions
            .filter((s) => !localTags.includes(s))
            .slice(0, 5)
            .map((suggestion) => (
              <button
                key={suggestion}
                onClick={() => {
                  setNewTag(suggestion);
                  handleAddTag();
                }}
                className="text-[10px] text-muted-foreground hover:text-primary transition-colors"
              >
                +{suggestion}
              </button>
            ))}
        </div>
      )}
    </div>
  );
}
