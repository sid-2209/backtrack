"use client";

import * as React from "react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { formatRelativeTime, formatDate } from "@/lib/utils";
import { useApiKeys, useCreateApiKey, useDeleteApiKey } from "@/lib/hooks";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { toast } from "sonner";
import {
  Key,
  Plus,
  Copy,
  Trash2,
  Check,
  AlertTriangle,
  RefreshCw,
  MoreHorizontal,
  AlertCircle,
} from "lucide-react";

export default function ApiKeysPage() {
  const [showCreateDialog, setShowCreateDialog] = React.useState(false);
  const [copiedKey, setCopiedKey] = React.useState<string | null>(null);
  const [newKeyName, setNewKeyName] = React.useState("");
  const [selectedPermissions, setSelectedPermissions] = React.useState<string[]>(["read"]);
  const [newlyCreatedKey, setNewlyCreatedKey] = React.useState<string | null>(null);

  // React Query hooks for real API data
  const { 
    data: apiKeys, 
    isLoading, 
    error,
    refetch,
  } = useApiKeys();
  
  const createApiKeyMutation = useCreateApiKey();
  const deleteApiKeyMutation = useDeleteApiKey();

  const handleCopy = async (key: string) => {
    try {
      await navigator.clipboard.writeText(key);
      setCopiedKey(key);
      toast.success("API key copied to clipboard");
      setTimeout(() => setCopiedKey(null), 2000);
    } catch {
      toast.error("Failed to copy to clipboard");
    }
  };

  const togglePermission = (perm: string) => {
    setSelectedPermissions((prev) =>
      prev.includes(perm) ? prev.filter((p) => p !== perm) : [...prev, perm]
    );
  };

  const handleCreateKey = async () => {
    if (!newKeyName.trim()) return;
    
    try {
      const result = await createApiKeyMutation.mutateAsync({
        name: newKeyName,
        permissions: selectedPermissions,
      });
      
      // Store the newly created key to show it once
      setNewlyCreatedKey(`bt_${result.keyPrefix || 'key'}_${'*'.repeat(20)}${result.id.slice(-4)}`);
      toast.success("API key created successfully");
      setNewKeyName("");
      setSelectedPermissions(["read"]);
    } catch {
      toast.error("Failed to create API key");
    }
  };

  const handleDeleteKey = async (id: string, name: string) => {
    if (!confirm(`Are you sure you want to delete the API key "${name}"? This action cannot be undone.`)) {
      return;
    }
    
    try {
      await deleteApiKeyMutation.mutateAsync(id);
      toast.success("API key deleted");
    } catch {
      toast.error("Failed to delete API key");
    }
  };

  const handleCloseDialog = () => {
    setShowCreateDialog(false);
    setNewlyCreatedKey(null);
    setNewKeyName("");
    setSelectedPermissions(["read"]);
  };

  // Calculate stats from real data
  const stats = React.useMemo(() => {
    if (!apiKeys) return { active: 0, total: 0 };
    return {
      active: apiKeys.filter(k => !k.lastUsed || new Date(k.lastUsed) > new Date(Date.now() - 30 * 24 * 3600000)).length,
      total: apiKeys.length,
    };
  }, [apiKeys]);

  return (
    <div className="space-y-6" role="main" aria-label="API Keys management">
      {/* Page Header */}
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">API Keys</h1>
          <p className="text-muted-foreground mt-1">
            Manage API keys for accessing Backtrack services
          </p>
        </div>
        <div className="flex items-center gap-2">
          {error && (
            <button
              onClick={() => refetch()}
              className="inline-flex items-center gap-2 rounded-md border px-3 py-1.5 text-sm hover:bg-accent transition-colors"
              aria-label="Retry loading"
            >
              <RefreshCw className="h-4 w-4" />
              Retry
            </button>
          )}
          <button
            onClick={() => setShowCreateDialog(true)}
            className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90 transition-colors"
          >
            <Plus className="h-4 w-4" />
            Create API Key
          </button>
        </div>
      </div>

      {/* Error Alert */}
      {error && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>
            Failed to load API keys. Please try again.
          </AlertDescription>
        </Alert>
      )}

      {/* Stats */}
      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardContent className="p-6">
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">Active Keys</span>
              <Key className="h-5 w-5 text-muted-foreground" />
            </div>
            <p className="mt-2 text-2xl font-semibold">
              {isLoading ? <Skeleton className="h-8 w-8 inline-block" /> : stats.active}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-6">
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">Total Keys</span>
              <Key className="h-5 w-5 text-muted-foreground" />
            </div>
            <p className="mt-2 text-2xl font-semibold">
              {isLoading ? <Skeleton className="h-8 w-8 inline-block" /> : stats.total}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-6">
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">API Requests Today</span>
              <RefreshCw className="h-5 w-5 text-muted-foreground" />
            </div>
            <p className="mt-2 text-2xl font-semibold">—</p>
          </CardContent>
        </Card>
      </div>

      {/* API Keys List */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base font-medium">Your API Keys</CardTitle>
          <CardDescription>
            API keys allow external applications to access your Backtrack data
          </CardDescription>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <div className="space-y-4">
              {[1, 2, 3].map((i) => (
                <div key={i} className="flex items-center gap-4 p-4 border rounded-lg">
                  <Skeleton className="h-10 w-10 rounded-lg" />
                  <div className="flex-1 space-y-2">
                    <Skeleton className="h-4 w-40" />
                    <Skeleton className="h-3 w-60" />
                  </div>
                  <Skeleton className="h-8 w-20" />
                </div>
              ))}
            </div>
          ) : !apiKeys || apiKeys.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 text-center">
              <Key className="h-12 w-12 text-muted-foreground/30" />
              <h3 className="mt-4 font-medium">No API keys yet</h3>
              <p className="mt-1 text-sm text-muted-foreground">
                Create your first API key to start using the Backtrack API.
              </p>
              <button
                onClick={() => setShowCreateDialog(true)}
                className="mt-4 inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90 transition-colors"
              >
                <Plus className="h-4 w-4" />
                Create API Key
              </button>
            </div>
          ) : (
            <div className="space-y-3" role="list" aria-label="API keys list">
              {apiKeys.map((apiKey) => {
                const isActive = !apiKey.lastUsed || 
                  new Date(apiKey.lastUsed) > new Date(Date.now() - 30 * 24 * 3600000);
                const maskedKey = `${apiKey.keyPrefix || 'bt_'}${'*'.repeat(20)}${apiKey.id.slice(-4)}`;
                
                return (
                  <div
                    key={apiKey.id}
                    className="flex flex-col md:flex-row md:items-center gap-4 p-4 border rounded-lg hover:bg-muted/30 transition-colors"
                    role="listitem"
                  >
                    {/* Icon and Name */}
                    <div className="flex items-center gap-3 flex-1 min-w-0">
                      <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg ${
                        isActive ? "bg-success/10" : "bg-muted"
                      }`}>
                        <Key className={`h-5 w-5 ${
                          isActive ? "text-success" : "text-muted-foreground"
                        }`} />
                      </div>
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <h3 className="font-medium truncate">{apiKey.name}</h3>
                          <Badge variant={isActive ? "success" : "secondary"}>
                            {isActive ? "active" : "inactive"}
                          </Badge>
                        </div>
                        <p className="text-xs text-muted-foreground mt-0.5">
                          Created {formatDate(new Date(apiKey.createdAt))} 
                          {apiKey.lastUsed && ` • Last used ${formatRelativeTime(new Date(apiKey.lastUsed))}`}
                        </p>
                      </div>
                    </div>

                    {/* Key Preview */}
                    <div className="flex items-center gap-2 bg-muted rounded-md px-3 py-2">
                      <code className="text-xs font-mono">{maskedKey}</code>
                      <button
                        onClick={() => handleCopy(maskedKey)}
                        className="flex h-6 w-6 items-center justify-center rounded hover:bg-background transition-colors"
                        title="Copy key"
                        aria-label={`Copy ${apiKey.name}`}
                      >
                        {copiedKey === maskedKey ? (
                          <Check className="h-3 w-3 text-success" />
                        ) : (
                          <Copy className="h-3 w-3 text-muted-foreground" />
                        )}
                      </button>
                    </div>

                    {/* Permissions */}
                    <div className="flex items-center gap-1">
                      {apiKey.permissions.map((perm) => (
                        <Badge key={perm} variant="outline" className="text-[10px]">
                          {perm}
                        </Badge>
                      ))}
                    </div>

                    {/* Actions */}
                    <div className="flex items-center gap-1">
                      <button
                        onClick={() => handleDeleteKey(apiKey.id, apiKey.name)}
                        disabled={deleteApiKeyMutation.isPending}
                        className="flex h-8 w-8 items-center justify-center rounded-md hover:bg-accent transition-colors disabled:opacity-50"
                        title="Delete key"
                        aria-label={`Delete ${apiKey.name}`}
                      >
                        <Trash2 className="h-4 w-4 text-destructive" />
                      </button>
                      <button
                        className="flex h-8 w-8 items-center justify-center rounded-md hover:bg-accent transition-colors"
                        title="More options"
                        aria-label={`More options for ${apiKey.name}`}
                      >
                        <MoreHorizontal className="h-4 w-4 text-muted-foreground" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Create Dialog */}
      {showCreateDialog && (
        <div className="fixed inset-0 z-50 flex items-center justify-center" role="dialog" aria-modal="true" aria-labelledby="create-key-title">
          <div
            className="absolute inset-0 bg-background/80 backdrop-blur-sm"
            onClick={handleCloseDialog}
            aria-hidden="true"
          />
          <div className="relative w-full max-w-md rounded-xl border bg-card p-6 shadow-lg animate-slide-in-from-bottom">
            <h2 id="create-key-title" className="text-lg font-semibold">
              {newlyCreatedKey ? "API Key Created" : "Create API Key"}
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              {newlyCreatedKey 
                ? "Your API key has been created. Copy it now - you won't see it again!"
                : "Generate a new API key for your application"
              }
            </p>

            {newlyCreatedKey ? (
              <div className="mt-6 space-y-4">
                <div className="flex items-center gap-2 bg-muted rounded-md p-3">
                  <code className="flex-1 text-sm font-mono break-all">{newlyCreatedKey}</code>
                  <button
                    onClick={() => handleCopy(newlyCreatedKey)}
                    className="flex h-8 w-8 shrink-0 items-center justify-center rounded hover:bg-background transition-colors"
                    aria-label="Copy API key"
                  >
                    {copiedKey === newlyCreatedKey ? (
                      <Check className="h-4 w-4 text-success" />
                    ) : (
                      <Copy className="h-4 w-4 text-muted-foreground" />
                    )}
                  </button>
                </div>
                <div className="flex items-start gap-2 rounded-lg bg-warning/10 p-3">
                  <AlertTriangle className="h-5 w-5 shrink-0 text-warning" />
                  <p className="text-xs text-warning">
                    Make sure to copy your API key now. You won&apos;t be able to see it again!
                  </p>
                </div>
                <div className="flex justify-end">
                  <button
                    onClick={handleCloseDialog}
                    className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90 transition-colors"
                  >
                    Done
                  </button>
                </div>
              </div>
            ) : (
              <>
                <div className="mt-6 space-y-4">
                  <div>
                    <label htmlFor="key-name" className="text-sm font-medium">Name</label>
                    <Input
                      id="key-name"
                      value={newKeyName}
                      onChange={(e) => setNewKeyName(e.target.value)}
                      placeholder="My API Key"
                      className="mt-1.5"
                      aria-describedby="key-name-hint"
                    />
                    <p id="key-name-hint" className="mt-1 text-xs text-muted-foreground">
                      A descriptive name to identify this key
                    </p>
                  </div>

                  <div>
                    <label className="text-sm font-medium">Permissions</label>
                    <div className="mt-2 flex flex-wrap gap-2" role="group" aria-label="Permission options">
                      {["read", "write", "delete", "admin"].map((perm) => (
                        <button
                          key={perm}
                          onClick={() => togglePermission(perm)}
                          className={`rounded-md border px-3 py-1.5 text-sm transition-colors ${
                            selectedPermissions.includes(perm)
                              ? "bg-primary text-primary-foreground border-primary"
                              : "hover:bg-accent"
                          }`}
                          aria-pressed={selectedPermissions.includes(perm)}
                        >
                          {perm}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="flex items-start gap-2 rounded-lg bg-warning/10 p-3">
                    <AlertTriangle className="h-5 w-5 shrink-0 text-warning" />
                    <p className="text-xs text-warning">
                      Make sure to copy your API key after creation. You won&apos;t be able to see it again!
                    </p>
                  </div>
                </div>

                <div className="mt-6 flex justify-end gap-3">
                  <button
                    onClick={handleCloseDialog}
                    className="rounded-md border px-4 py-2 text-sm hover:bg-accent transition-colors"
                  >
                    Cancel
                  </button>
                  <button
                    onClick={handleCreateKey}
                    disabled={!newKeyName.trim() || createApiKeyMutation.isPending}
                    className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90 transition-colors disabled:opacity-50"
                  >
                    {createApiKeyMutation.isPending ? "Creating..." : "Create Key"}
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
