"use client";

import * as React from "react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ErrorFallback, EmptyState } from "@/components/error-boundary";
import { formatDate, formatRelativeTime } from "@/lib/utils";
import { useComplianceReport, useAuditLogs } from "@/lib/hooks";
import {
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Download,
  RefreshCw,
  FileText,
  Shield,
} from "lucide-react";

type ComplianceStandard = "soc2" | "gdpr" | "hipaa";

interface ComplianceControl {
  id: string;
  name: string;
  status: "passed" | "warning" | "failed";
  findings: number;
}

interface LocalComplianceReport {
  standard: string;
  status: "compliant" | "needs_attention" | "non_compliant";
  score: number;
  lastAudit: string;
  nextAudit?: string;
  controls: ComplianceControl[];
}

// Fallback data when API is unavailable
const fallbackReports: Record<ComplianceStandard, LocalComplianceReport> = {
  soc2: {
    standard: "SOC 2 Type II",
    status: "compliant",
    score: 94.5,
    lastAudit: new Date(Date.now() - 30 * 24 * 3600000).toISOString(),
    nextAudit: new Date(Date.now() + 60 * 24 * 3600000).toISOString(),
    controls: [
      { id: "CC6.1", name: "Logical Access Controls", status: "passed", findings: 0 },
      { id: "CC6.2", name: "User Registration", status: "passed", findings: 0 },
      { id: "CC6.3", name: "Access Removal", status: "passed", findings: 0 },
      { id: "CC6.6", name: "Encryption Controls", status: "passed", findings: 0 },
      { id: "CC7.1", name: "Security Event Detection", status: "warning", findings: 2 },
      { id: "CC7.2", name: "Incident Response", status: "passed", findings: 0 },
      { id: "CC8.1", name: "Change Management", status: "passed", findings: 0 },
      { id: "A1.1", name: "System Availability", status: "passed", findings: 0 },
      { id: "PI1.1", name: "Processing Integrity", status: "passed", findings: 1 },
      { id: "C1.1", name: "Confidentiality", status: "passed", findings: 0 },
    ],
  },
  gdpr: {
    standard: "GDPR",
    status: "compliant",
    score: 98.0,
    lastAudit: new Date(Date.now() - 14 * 24 * 3600000).toISOString(),
    controls: [
      { id: "Art.5", name: "Data Processing Principles", status: "passed", findings: 0 },
      { id: "Art.12", name: "Transparent Information", status: "passed", findings: 0 },
      { id: "Art.17", name: "Right to Erasure", status: "passed", findings: 0 },
      { id: "Art.32", name: "Security of Processing", status: "passed", findings: 0 },
      { id: "Art.33", name: "Breach Notification", status: "passed", findings: 0 },
    ],
  },
  hipaa: {
    standard: "HIPAA",
    status: "needs_attention",
    score: 87.5,
    lastAudit: new Date(Date.now() - 45 * 24 * 3600000).toISOString(),
    controls: [
      { id: "164.308", name: "Administrative Safeguards", status: "passed", findings: 0 },
      { id: "164.310", name: "Physical Safeguards", status: "warning", findings: 2 },
      { id: "164.312", name: "Technical Safeguards", status: "passed", findings: 1 },
      { id: "164.314", name: "Organizational Requirements", status: "passed", findings: 0 },
    ],
  },
};

export default function CompliancePage() {
  const [selectedStandard, setSelectedStandard] = React.useState<ComplianceStandard>("soc2");
  const [auditPage, setAuditPage] = React.useState(1);
  const [eventTypeFilter, setEventTypeFilter] = React.useState<string | undefined>();

  // Fetch real compliance data
  const {
    data: complianceData,
    isLoading: complianceLoading,
    error: complianceError,
    refetch: refetchCompliance,
  } = useComplianceReport({ standard: selectedStandard });

  // Fetch real audit logs
  const {
    data: auditData,
    isLoading: auditLoading,
    error: auditError,
    refetch: refetchAudit,
  } = useAuditLogs({
    page: auditPage,
    limit: 10,
    eventType: eventTypeFilter,
  });

  // Use real data if available, fallback to static data
  // Transform API response to local format if needed
  const currentReport: LocalComplianceReport = React.useMemo(() => {
    if (complianceData) {
      return {
        standard: complianceData.standard,
        status: complianceData.status,
        score: complianceData.score,
        lastAudit: complianceData.generatedAt,
        controls: complianceData.controls.map((c) => ({
          id: c.id,
          name: c.name,
          status: c.status as "passed" | "warning" | "failed",
          findings: c.findings?.length || 0,
        })),
      };
    }
    return fallbackReports[selectedStandard];
  }, [complianceData, selectedStandard]);
  const auditLogs = auditData?.logs || [];
  const auditTotalPages = auditData?.pages || 1;

  const isLoading = complianceLoading;

  const handleRefresh = () => {
    refetchCompliance();
    refetchAudit();
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case "compliant":
      case "passed":
      case "success":
        return "text-success";
      case "non_compliant":
      case "failed":
        return "text-destructive";
      case "needs_attention":
      case "warning":
        return "text-warning";
      default:
        return "text-muted-foreground";
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "compliant":
      case "passed":
        return <Badge variant="success">Passed</Badge>;
      case "non_compliant":
      case "failed":
        return <Badge variant="destructive">Failed</Badge>;
      case "needs_attention":
      case "warning":
        return <Badge variant="warning">Warning</Badge>;
      default:
        return <Badge variant="secondary">{status}</Badge>;
    }
  };

  // Handle critical error
  if (complianceError && !currentReport) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Compliance Center</h1>
          <p className="text-muted-foreground mt-1">
            Monitor compliance status and audit logs
          </p>
        </div>
        <ErrorFallback
          error={complianceError}
          title="Failed to load compliance data"
          description="Unable to fetch compliance reports. Please try again."
          onRetry={handleRefresh}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Compliance Center</h1>
          <p className="text-muted-foreground mt-1">
            Monitor compliance status and audit logs
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button 
            onClick={handleRefresh}
            disabled={complianceLoading || auditLoading}
            className="inline-flex items-center gap-2 rounded-md border px-4 py-2 text-sm hover:bg-accent transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${complianceLoading || auditLoading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <button className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90 transition-colors">
            <Download className="h-4 w-4" />
            Export Report
          </button>
        </div>
      </div>

      {/* Compliance Overview */}
      <div className="grid gap-4 md:grid-cols-3">
        {(Object.keys(fallbackReports) as ComplianceStandard[]).map((key) => {
          const fallback = fallbackReports[key];
          const isSelected = key === selectedStandard;
          const report = isSelected ? currentReport : fallback;
          return (
            <Card
              key={key}
              className={`cursor-pointer transition-all ${
                selectedStandard === key ? "ring-2 ring-primary" : "hover:shadow-medium"
              }`}
              onClick={() => setSelectedStandard(key)}
            >
              <CardContent className="p-6">
                {isLoading && key === selectedStandard ? (
                  <div className="space-y-3">
                    <Skeleton className="h-6 w-24" />
                    <Skeleton className="h-10 w-16" />
                    <Skeleton className="h-4 w-32" />
                  </div>
                ) : (
                  <>
                    <div className="flex items-center justify-between">
                      <h3 className="font-medium">{report.standard}</h3>
                      {report.status === "compliant" ? (
                        <CheckCircle2 className="h-5 w-5 text-success" />
                      ) : report.status === "needs_attention" ? (
                        <AlertTriangle className="h-5 w-5 text-warning" />
                      ) : (
                        <XCircle className="h-5 w-5 text-destructive" />
                      )}
                    </div>
                    <div className="mt-4">
                      <span className={`text-3xl font-bold ${getStatusColor(report.status)}`}>
                        {report.score}%
                      </span>
                      <p className="text-xs text-muted-foreground mt-1">
                        Last audit: {formatDate(new Date(report.lastAudit))}
                      </p>
                    </div>
                  </>
                )}
              </CardContent>
            </Card>
          );
        })}
      </div>

      {/* Detailed View */}
      <Tabs defaultValue="controls" className="space-y-4">
        <TabsList>
          <TabsTrigger value="controls">Controls</TabsTrigger>
          <TabsTrigger value="audit-logs">Audit Logs</TabsTrigger>
          <TabsTrigger value="certificates">Certificates</TabsTrigger>
        </TabsList>

        <TabsContent value="controls">
          <Card>
            <CardHeader>
              <CardTitle className="text-base font-medium flex items-center gap-2">
                <Shield className="h-5 w-5 text-primary" />
                {currentReport.standard} Controls
              </CardTitle>
              <CardDescription>
                Assessment of security and compliance controls
              </CardDescription>
            </CardHeader>
            <CardContent>
              {isLoading ? (
                <div className="space-y-3">
                  {[1, 2, 3, 4, 5].map((i) => (
                    <div key={i} className="flex items-center justify-between p-3 border rounded-lg">
                      <div className="flex items-center gap-3">
                        <Skeleton className="h-8 w-8 rounded" />
                        <div className="space-y-1">
                          <Skeleton className="h-4 w-40" />
                          <Skeleton className="h-3 w-24" />
                        </div>
                      </div>
                      <Skeleton className="h-6 w-16 rounded-full" />
                    </div>
                  ))}
                </div>
              ) : (
                <div className="space-y-2">
                  {currentReport.controls.map((control) => (
                    <div
                      key={control.id}
                      className="flex items-center justify-between p-3 border rounded-lg hover:bg-muted/30 transition-colors"
                    >
                      <div className="flex items-center gap-3">
                        <div className={`flex h-8 w-8 items-center justify-center rounded-lg ${
                          control.status === "passed"
                            ? "bg-success/10"
                            : control.status === "warning"
                            ? "bg-warning/10"
                            : "bg-destructive/10"
                        }`}>
                          {control.status === "passed" ? (
                            <CheckCircle2 className="h-4 w-4 text-success" />
                          ) : control.status === "warning" ? (
                            <AlertTriangle className="h-4 w-4 text-warning" />
                          ) : (
                            <XCircle className="h-4 w-4 text-destructive" />
                          )}
                        </div>
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-xs text-muted-foreground">
                              {control.id}
                            </span>
                            <span className="font-medium">{control.name}</span>
                          </div>
                          {control.findings > 0 && (
                            <p className="text-xs text-muted-foreground mt-0.5">
                              {control.findings} finding{control.findings > 1 ? "s" : ""} to review
                            </p>
                          )}
                        </div>
                      </div>
                      {getStatusBadge(control.status)}
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="audit-logs">
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle className="text-base font-medium">Recent Audit Logs</CardTitle>
                  <CardDescription>
                    Security events and user activities
                  </CardDescription>
                </div>
                <div className="flex items-center gap-2">
                  <select
                    value={eventTypeFilter || ""}
                    onChange={(e) => setEventTypeFilter(e.target.value || undefined)}
                    className="rounded-md border bg-background px-3 py-1.5 text-sm"
                  >
                    <option value="">All Events</option>
                    <option value="login">Login</option>
                    <option value="api_key">API Key</option>
                    <option value="memory">Memory</option>
                    <option value="config">Configuration</option>
                  </select>
                </div>
              </div>
            </CardHeader>
            <CardContent>
              {auditError ? (
                <EmptyState
                  icon={<AlertTriangle className="h-6 w-6 text-warning" />}
                  title="Unable to load audit logs"
                  description="There was an error fetching audit logs from the server."
                  action={
                    <button
                      onClick={() => refetchAudit()}
                      className="text-sm text-primary hover:underline"
                    >
                      Try again
                    </button>
                  }
                />
              ) : (
                <>
                  <div className="relative overflow-x-auto">
                    <table className="table-clean w-full">
                      <thead>
                        <tr>
                          <th>Event</th>
                          <th>User</th>
                          <th>IP Address</th>
                          <th>Time</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {auditLoading ? (
                          Array.from({ length: 5 }).map((_, i) => (
                            <tr key={i}>
                              <td><Skeleton className="h-4 w-32" /></td>
                              <td><Skeleton className="h-4 w-40" /></td>
                              <td><Skeleton className="h-4 w-24" /></td>
                              <td><Skeleton className="h-4 w-20" /></td>
                              <td><Skeleton className="h-5 w-16 rounded-full" /></td>
                            </tr>
                          ))
                        ) : auditLogs.length === 0 ? (
                          <tr>
                            <td colSpan={5} className="text-center py-8 text-muted-foreground">
                              No audit logs found
                            </td>
                          </tr>
                        ) : (
                          auditLogs.map((log) => (
                            <tr key={log.id}>
                              <td className="font-medium">{log.eventType}</td>
                              <td className="text-muted-foreground">{log.userId || "System"}</td>
                              <td className="font-mono text-xs">{(log.details as { ip?: string })?.ip || "N/A"}</td>
                              <td className="text-muted-foreground">
                                {formatRelativeTime(new Date(log.timestamp))}
                              </td>
                              <td>
                                <Badge
                                  variant={log.outcome === "success" ? "success" : "destructive"}
                                >
                                  {log.outcome}
                                </Badge>
                              </td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>

                  {/* Pagination */}
                  {auditTotalPages > 1 && (
                    <div className="flex items-center justify-center gap-2 pt-4 border-t mt-4">
                      <button
                        onClick={() => setAuditPage((p) => Math.max(1, p - 1))}
                        disabled={auditPage === 1}
                        className="rounded-md border px-3 py-1.5 text-sm disabled:opacity-50 hover:bg-accent transition-colors"
                      >
                        Previous
                      </button>
                      <span className="text-sm text-muted-foreground">
                        Page {auditPage} of {auditTotalPages}
                      </span>
                      <button
                        onClick={() => setAuditPage((p) => Math.min(auditTotalPages, p + 1))}
                        disabled={auditPage === auditTotalPages}
                        className="rounded-md border px-3 py-1.5 text-sm disabled:opacity-50 hover:bg-accent transition-colors"
                      >
                        Next
                      </button>
                    </div>
                  )}
                </>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="certificates">
          <Card>
            <CardHeader>
              <CardTitle className="text-base font-medium">Compliance Certificates</CardTitle>
              <CardDescription>
                Download official compliance documentation
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid gap-4 md:grid-cols-2">
                {[
                  { name: "SOC 2 Type II Report", date: "Dec 2025", size: "2.4 MB" },
                  { name: "GDPR Compliance Statement", date: "Jan 2026", size: "1.1 MB" },
                  { name: "Security Whitepaper", date: "Nov 2025", size: "3.2 MB" },
                  { name: "Data Processing Agreement", date: "Oct 2025", size: "845 KB" },
                ].map((cert) => (
                  <div
                    key={cert.name}
                    className="flex items-center gap-4 p-4 border rounded-lg hover:bg-muted/30 transition-colors cursor-pointer"
                  >
                    <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10">
                      <FileText className="h-5 w-5 text-primary" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <h4 className="font-medium truncate">{cert.name}</h4>
                      <p className="text-xs text-muted-foreground">
                        {cert.date} • {cert.size}
                      </p>
                    </div>
                    <button className="flex h-8 w-8 items-center justify-center rounded-md hover:bg-accent transition-colors">
                      <Download className="h-4 w-4 text-muted-foreground" />
                    </button>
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
