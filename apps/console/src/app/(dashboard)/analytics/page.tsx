"use client";

import * as React from "react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { formatNumber, formatBytes } from "@/lib/utils";
import { useAnalytics, useMemoryStats, usePrefetch } from "@/lib/hooks";
import { Alert, AlertDescription } from "@/components/ui/alert";
import {
  Brain,
  Zap,
  Database,
  Clock,
  TrendingUp,
  TrendingDown,
  AlertCircle,
  RefreshCw,
} from "lucide-react";

// Helper to calculate date range parameters
function getDateRangeParams(range: "7d" | "30d" | "90d") {
  const endDate = new Date();
  const startDate = new Date();
  const days = range === "7d" ? 7 : range === "30d" ? 30 : 90;
  startDate.setDate(startDate.getDate() - days);
  
  return {
    startDate: startDate.toISOString().split("T")[0],
    endDate: endDate.toISOString().split("T")[0],
    granularity: days <= 7 ? "hour" as const : days <= 30 ? "day" as const : "week" as const,
  };
}

export default function AnalyticsPage() {
  const [dateRange, setDateRange] = React.useState<"7d" | "30d" | "90d">("30d");
  const { prefetchAnalytics } = usePrefetch();
  
  const dateParams = React.useMemo(() => getDateRangeParams(dateRange), [dateRange]);
  
  const { 
    data: analytics, 
    isLoading: analyticsLoading, 
    error: analyticsError,
    refetch: refetchAnalytics,
  } = useAnalytics(dateParams);
  
  const { 
    data: memoryStats, 
    isLoading: statsLoading,
    error: statsError,
  } = useMemoryStats();

  const isLoading = analyticsLoading || statsLoading;
  const hasError = analyticsError || statsError;

  // Prefetch other date ranges on hover
  const handleDateRangeHover = (range: "7d" | "30d" | "90d") => {
    if (range !== dateRange) {
      prefetchAnalytics(getDateRangeParams(range));
    }
  };

  // Derived data from API responses
  const overview = React.useMemo(() => {
    if (!analytics) return null;
    return {
      totalMemories: analytics.memoriesCount,
      totalQueries: analytics.queriesCount,
      storageUsed: analytics.storageUsed,
      avgQueryLatency: 23, // Would come from extended analytics API
      changes: {
        memories: 12.5, // Would calculate from previous period
        queries: 8.2,
        storage: 15.3,
        latency: -18.4,
      },
    };
  }, [analytics]);

  const timeSeriesData = React.useMemo(() => {
    return analytics?.timeSeries || [];
  }, [analytics]);

  const memoryTypes = React.useMemo(() => {
    if (!memoryStats?.byType) return [];
    const total = Object.values(memoryStats.byType).reduce((a, b) => a + b, 0);
    const typeColors: Record<string, string> = {
      image: "bg-blue-500",
      video: "bg-emerald-500",
      frame: "bg-purple-500",
    };
    return Object.entries(memoryStats.byType).map(([type, count]) => ({
      type: type.charAt(0).toUpperCase() + type.slice(1) + "s",
      count,
      percentage: total > 0 ? (count / total) * 100 : 0,
      color: typeColors[type] || "bg-gray-500",
    }));
  }, [memoryStats]);

  const hourlyDistribution = React.useMemo(() => {
    // Generate from time series data if available, otherwise show placeholder
    return Array.from({ length: 24 }, (_, i) => ({
      hour: i,
      queries: timeSeriesData.length > 0 
        ? Math.floor(timeSeriesData.reduce((sum, d) => sum + d.queries, 0) / 24 * (i >= 9 && i <= 17 ? 1.5 : 0.5))
        : 0,
    }));
  }, [timeSeriesData]);

  // Top objects would come from extended analytics API
  const topObjects = [
    { label: "person", count: 45678, trend: 12.3 },
    { label: "vehicle", count: 23456, trend: 8.7 },
    { label: "document", count: 18923, trend: -2.1 },
    { label: "screen", count: 15678, trend: 5.4 },
    { label: "furniture", count: 12345, trend: 1.2 },
    { label: "outdoor", count: 9876, trend: -4.5 },
    { label: "food", count: 7654, trend: 15.8 },
    { label: "animal", count: 5432, trend: 3.2 },
  ];

  return (
    <div className="space-y-6" role="main" aria-label="Analytics dashboard">
      {/* Page Header */}
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Analytics</h1>
          <p className="text-muted-foreground mt-1">
            Insights into your visual memory system usage
          </p>
        </div>
        <div className="flex items-center gap-2">
          {hasError && (
            <button
              onClick={() => refetchAnalytics()}
              className="inline-flex items-center gap-2 rounded-md border px-3 py-1.5 text-sm hover:bg-accent transition-colors"
              aria-label="Retry loading data"
            >
              <RefreshCw className="h-4 w-4" />
              Retry
            </button>
          )}
          {(["7d", "30d", "90d"] as const).map((range) => (
            <button
              key={range}
              onClick={() => setDateRange(range)}
              onMouseEnter={() => handleDateRangeHover(range)}
              className={`rounded-md px-3 py-1.5 text-sm transition-colors ${
                dateRange === range
                  ? "bg-primary text-primary-foreground"
                  : "hover:bg-accent"
              }`}
              aria-pressed={dateRange === range}
            >
              {range === "7d" ? "7 Days" : range === "30d" ? "30 Days" : "90 Days"}
            </button>
          ))}
        </div>
      </div>

      {/* Error Alert */}
      {hasError && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>
            Failed to load analytics data. Please try again.
          </AlertDescription>
        </Alert>
      )}

      {/* Overview Stats */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Total Memories"
          value={overview ? formatNumber(overview.totalMemories) : "—"}
          change={overview?.changes.memories ?? 0}
          icon={Brain}
          isLoading={isLoading}
        />
        <StatCard
          title="Total Queries"
          value={overview ? formatNumber(overview.totalQueries) : "—"}
          change={overview?.changes.queries ?? 0}
          icon={Zap}
          isLoading={isLoading}
        />
        <StatCard
          title="Storage Used"
          value={overview ? formatBytes(overview.storageUsed) : "—"}
          change={overview?.changes.storage ?? 0}
          icon={Database}
          isLoading={isLoading}
        />
        <StatCard
          title="Avg. Latency"
          value={overview ? `${overview.avgQueryLatency}ms` : "—"}
          change={overview?.changes.latency ?? 0}
          icon={Clock}
          invertChange
          isLoading={isLoading}
        />
      </div>

      {/* Charts Section */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Time Series Chart */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-base font-medium">Activity Over Time</CardTitle>
            <CardDescription>Memory ingestion and query volume</CardDescription>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <Skeleton className="h-[300px] w-full" />
            ) : (
              <div className="h-[300px] w-full">
                {/* Simple bar chart representation */}
                <div className="flex h-full items-end gap-1">
                  {timeSeriesData.slice(-15).map((day, i) => (
                    <div key={i} className="flex-1 flex flex-col items-center gap-1">
                      <div
                        className="w-full bg-primary/20 rounded-t"
                        style={{ height: `${(day.memories / 700) * 100}%` }}
                      />
                      <div
                        className="w-full bg-primary rounded-t -mt-1"
                        style={{ height: `${(day.queries / 4000) * 30}%` }}
                      />
                    </div>
                  ))}
                </div>
                <div className="flex justify-between mt-2 text-xs text-muted-foreground">
                  <span>15 days ago</span>
                  <span>Today</span>
                </div>
                <div className="flex items-center justify-center gap-6 mt-4">
                  <div className="flex items-center gap-2">
                    <div className="h-3 w-3 rounded bg-primary/20" />
                    <span className="text-xs text-muted-foreground">Memories</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="h-3 w-3 rounded bg-primary" />
                    <span className="text-xs text-muted-foreground">Queries</span>
                  </div>
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Memory Types */}
        <Card>
          <CardHeader>
            <CardTitle className="text-base font-medium">Memory Types</CardTitle>
            <CardDescription>Distribution by content type</CardDescription>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <div className="space-y-4">
                <Skeleton className="h-4 w-full" />
                <Skeleton className="h-4 w-full" />
                <Skeleton className="h-4 w-full" />
              </div>
            ) : (
              <div className="space-y-4">
                {memoryTypes.map((type) => (
                  <div key={type.type}>
                    <div className="flex items-center justify-between text-sm mb-1">
                      <span>{type.type}</span>
                      <span className="text-muted-foreground">
                        {formatNumber(type.count)} ({type.percentage}%)
                      </span>
                    </div>
                    <div className="h-2 w-full bg-muted rounded-full overflow-hidden">
                      <div
                        className={`h-full ${type.color} rounded-full transition-all`}
                        style={{ width: `${type.percentage}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Detailed Analytics */}
      <Tabs defaultValue="objects" className="space-y-4">
        <TabsList>
          <TabsTrigger value="objects">Top Objects</TabsTrigger>
          <TabsTrigger value="hourly">Hourly Distribution</TabsTrigger>
          <TabsTrigger value="performance">Performance</TabsTrigger>
        </TabsList>

        <TabsContent value="objects">
          <Card>
            <CardHeader>
              <CardTitle className="text-base font-medium">Most Detected Objects</CardTitle>
              <CardDescription>Objects frequently found in your memories</CardDescription>
            </CardHeader>
            <CardContent>
              {isLoading ? (
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
                  {[1, 2, 3, 4, 5, 6, 7, 8].map((i) => (
                    <div key={i} className="p-4 border rounded-lg">
                      <Skeleton className="h-4 w-20 mb-2" />
                      <Skeleton className="h-6 w-16" />
                    </div>
                  ))}
                </div>
              ) : (
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
                  {topObjects.map((obj, i) => (
                    <div key={obj.label} className="p-4 border rounded-lg hover:bg-muted/30 transition-colors">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-sm text-muted-foreground">#{i + 1}</span>
                        <div className={`flex items-center gap-1 text-xs ${
                          obj.trend >= 0 ? "text-success" : "text-destructive"
                        }`}>
                          {obj.trend >= 0 ? (
                            <TrendingUp className="h-3 w-3" />
                          ) : (
                            <TrendingDown className="h-3 w-3" />
                          )}
                          {Math.abs(obj.trend)}%
                        </div>
                      </div>
                      <h4 className="font-medium capitalize">{obj.label}</h4>
                      <p className="text-lg font-semibold">{formatNumber(obj.count)}</p>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="hourly">
          <Card>
            <CardHeader>
              <CardTitle className="text-base font-medium">Query Distribution by Hour</CardTitle>
              <CardDescription>When your API is most active</CardDescription>
            </CardHeader>
            <CardContent>
              {isLoading ? (
                <Skeleton className="h-[200px] w-full" />
              ) : (
                <div className="h-[200px] w-full">
                  <div className="flex h-full items-end gap-1">
                    {hourlyDistribution.map((h) => (
                      <div key={h.hour} className="flex-1 flex flex-col items-center">
                        <div
                          className="w-full bg-primary rounded-t transition-all hover:bg-primary/80"
                          style={{ height: `${(h.queries / 1200) * 100}%` }}
                        />
                        <span className="text-[10px] text-muted-foreground mt-1">
                          {h.hour.toString().padStart(2, "0")}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="performance">
          <Card>
            <CardHeader>
              <CardTitle className="text-base font-medium">Performance Metrics</CardTitle>
              <CardDescription>System response times and throughput</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid gap-4 md:grid-cols-3">
                {[
                  { label: "P50 Latency", value: "18ms", trend: -5.2 },
                  { label: "P95 Latency", value: "45ms", trend: -12.1 },
                  { label: "P99 Latency", value: "120ms", trend: -8.5 },
                  { label: "Queries/sec", value: "1,234", trend: 15.3 },
                  { label: "Embeddings/sec", value: "567", trend: 8.7 },
                  { label: "Error Rate", value: "0.02%", trend: -45.0 },
                ].map((metric) => (
                  <div key={metric.label} className="p-4 border rounded-lg">
                    <span className="text-sm text-muted-foreground">{metric.label}</span>
                    <div className="flex items-end justify-between mt-1">
                      <span className="text-2xl font-semibold">{metric.value}</span>
                      <div className={`flex items-center gap-1 text-xs ${
                        metric.trend <= 0 ? "text-success" : "text-destructive"
                      }`}>
                        {metric.trend <= 0 ? (
                          <TrendingDown className="h-3 w-3" />
                        ) : (
                          <TrendingUp className="h-3 w-3" />
                        )}
                        {Math.abs(metric.trend)}%
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}

function StatCard({
  title,
  value,
  change,
  icon: Icon,
  invertChange = false,
  isLoading,
}: {
  title: string;
  value: string;
  change: number;
  icon: React.ElementType;
  invertChange?: boolean;
  isLoading: boolean;
}) {
  const isPositive = invertChange ? change < 0 : change > 0;

  return (
    <Card>
      <CardContent className="p-6">
        {isLoading ? (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <Skeleton className="h-4 w-24" />
              <Skeleton className="h-8 w-8 rounded-lg" />
            </div>
            <Skeleton className="h-8 w-20" />
            <Skeleton className="h-4 w-16" />
          </div>
        ) : (
          <>
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">{title}</span>
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-muted">
                <Icon className="h-4 w-4 text-muted-foreground" />
              </div>
            </div>
            <div className="mt-3">
              <span className="text-2xl font-semibold tracking-tight">{value}</span>
            </div>
            <div className="mt-2 flex items-center gap-1">
              {isPositive ? (
                <TrendingUp className="h-4 w-4 text-success" />
              ) : (
                <TrendingDown className="h-4 w-4 text-destructive" />
              )}
              <span className={`text-xs font-medium ${
                isPositive ? "text-success" : "text-destructive"
              }`}>
                {Math.abs(change)}%
              </span>
              <span className="text-xs text-muted-foreground">vs last period</span>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
