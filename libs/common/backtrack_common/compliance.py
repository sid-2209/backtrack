"""
SOC 2 Compliance Reporting

Automated compliance report generation for audits.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Optional, Literal
from enum import Enum
import json

from .audit import AuditLogger, AuditEventType, AuditSeverity
from .audit_postgres import PostgresAuditStorage


class ComplianceStandard(str, Enum):
    """Supported compliance standards."""
    SOC2_TYPE1 = "soc2_type1"
    SOC2_TYPE2 = "soc2_type2"
    GDPR = "gdpr"
    HIPAA = "hipaa"
    CCPA = "ccpa"
    ISO27001 = "iso27001"


@dataclass
class ControlEvidence:
    """Evidence for a compliance control."""
    control_id: str
    control_name: str
    description: str
    status: Literal["passed", "failed", "warning", "not_applicable"]
    evidence_count: int
    sample_events: list[dict] = field(default_factory=list)
    findings: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)


@dataclass
class ComplianceReport:
    """A complete compliance report."""
    report_id: str
    standard: ComplianceStandard
    tenant_id: str
    generated_at: datetime
    period_start: datetime
    period_end: datetime
    
    # Overall status
    overall_status: Literal["compliant", "non_compliant", "needs_attention"]
    compliance_score: float  # 0-100
    
    # Control details
    controls: list[ControlEvidence] = field(default_factory=list)
    
    # Summary statistics
    total_controls: int = 0
    passed_controls: int = 0
    failed_controls: int = 0
    warning_controls: int = 0
    
    # Metadata
    auditor_notes: str = ""
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "report_id": self.report_id,
            "standard": self.standard.value,
            "tenant_id": self.tenant_id,
            "generated_at": self.generated_at.isoformat(),
            "period_start": self.period_start.isoformat(),
            "period_end": self.period_end.isoformat(),
            "overall_status": self.overall_status,
            "compliance_score": self.compliance_score,
            "controls": [
                {
                    "control_id": c.control_id,
                    "control_name": c.control_name,
                    "description": c.description,
                    "status": c.status,
                    "evidence_count": c.evidence_count,
                    "sample_events": c.sample_events,
                    "findings": c.findings,
                    "recommendations": c.recommendations,
                }
                for c in self.controls
            ],
            "total_controls": self.total_controls,
            "passed_controls": self.passed_controls,
            "failed_controls": self.failed_controls,
            "warning_controls": self.warning_controls,
            "auditor_notes": self.auditor_notes,
        }
    
    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), indent=2)


# SOC 2 Trust Service Criteria mapping
SOC2_CONTROLS = {
    # Security (CC)
    "CC1.1": {
        "name": "COSO Principle 1: Demonstrates Commitment to Integrity and Ethical Values",
        "description": "The organization demonstrates a commitment to integrity and ethical values.",
        "event_types": [AuditEventType.ADMIN_CONFIG_CHANGED, AuditEventType.SECURITY_ALERT],
    },
    "CC2.1": {
        "name": "COSO Principle 13: Uses Relevant Information",
        "description": "Information regarding access and changes is communicated.",
        "event_types": [AuditEventType.AUTH_LOGIN, AuditEventType.AUTH_LOGOUT],
    },
    "CC3.1": {
        "name": "Risk Assessment",
        "description": "Organization identifies and assesses risks.",
        "event_types": [AuditEventType.SECURITY_SUSPICIOUS_ACTIVITY, AuditEventType.SECURITY_ALERT],
    },
    "CC4.1": {
        "name": "Monitoring Activities",
        "description": "Organization monitors security controls.",
        "event_types": [AuditEventType.API_REQUEST, AuditEventType.SECURITY_ALERT],
    },
    "CC5.1": {
        "name": "Control Activities",
        "description": "Control activities mitigate risks.",
        "event_types": [AuditEventType.AUTHZ_ACCESS_GRANTED, AuditEventType.AUTHZ_ACCESS_DENIED],
    },
    "CC6.1": {
        "name": "Logical and Physical Access Controls",
        "description": "Access to data is protected.",
        "event_types": [
            AuditEventType.AUTH_LOGIN,
            AuditEventType.AUTH_LOGIN_FAILED,
            AuditEventType.AUTHZ_ACCESS_GRANTED,
            AuditEventType.AUTHZ_ACCESS_DENIED,
        ],
    },
    "CC6.2": {
        "name": "User Registration and Authorization",
        "description": "Users are properly registered and authorized.",
        "event_types": [
            AuditEventType.ADMIN_USER_CREATED,
            AuditEventType.AUTHZ_ROLE_ASSIGNED,
            AuditEventType.AUTHZ_PERMISSION_CHANGED,
        ],
    },
    "CC6.3": {
        "name": "User Access Removal",
        "description": "Access is removed when no longer needed.",
        "event_types": [
            AuditEventType.ADMIN_USER_DELETED,
            AuditEventType.AUTHZ_ROLE_REMOVED,
            AuditEventType.API_KEY_REVOKED,
        ],
    },
    "CC6.6": {
        "name": "Encryption",
        "description": "Data is encrypted in transit and at rest.",
        "event_types": [
            AuditEventType.SECURITY_KEY_CREATED,
            AuditEventType.SECURITY_KEY_ROTATED,
            AuditEventType.SECURITY_ENCRYPTION_ENABLED,
        ],
    },
    "CC7.1": {
        "name": "Detection of Security Events",
        "description": "Security events are detected and reported.",
        "event_types": [
            AuditEventType.SECURITY_ALERT,
            AuditEventType.SECURITY_SUSPICIOUS_ACTIVITY,
            AuditEventType.AUTH_LOGIN_FAILED,
        ],
    },
    "CC7.2": {
        "name": "Response to Security Incidents",
        "description": "Security incidents are responded to appropriately.",
        "event_types": [
            AuditEventType.SECURITY_ALERT,
            AuditEventType.API_KEY_REVOKED,
            AuditEventType.AUTH_TOKEN_REVOKED,
        ],
    },
    "CC8.1": {
        "name": "Change Management",
        "description": "Changes to system are managed appropriately.",
        "event_types": [
            AuditEventType.ADMIN_CONFIG_CHANGED,
            AuditEventType.SYSTEM_STARTUP,
            AuditEventType.SYSTEM_SHUTDOWN,
        ],
    },
    
    # Availability (A)
    "A1.1": {
        "name": "System Availability",
        "description": "System is available for operation.",
        "event_types": [
            AuditEventType.SYSTEM_STARTUP,
            AuditEventType.SYSTEM_SHUTDOWN,
            AuditEventType.SYSTEM_ERROR,
        ],
    },
    "A1.2": {
        "name": "Environmental Controls",
        "description": "Environmental protections are in place.",
        "event_types": [AuditEventType.SYSTEM_BACKUP, AuditEventType.SYSTEM_RESTORE],
    },
    
    # Processing Integrity (PI)
    "PI1.1": {
        "name": "Data Processing Integrity",
        "description": "Data processing is complete and accurate.",
        "event_types": [
            AuditEventType.DATA_CREATE,
            AuditEventType.DATA_UPDATE,
            AuditEventType.DATA_DELETE,
        ],
    },
    
    # Confidentiality (C)
    "C1.1": {
        "name": "Confidential Information Protection",
        "description": "Confidential information is protected.",
        "event_types": [
            AuditEventType.DATA_READ,
            AuditEventType.DATA_EXPORT,
            AuditEventType.MEMORY_QUERY,
        ],
    },
    
    # Privacy (P)
    "P1.1": {
        "name": "Privacy Notice",
        "description": "Privacy practices are communicated.",
        "event_types": [
            AuditEventType.COMPLIANCE_GDPR_REQUEST,
            AuditEventType.COMPLIANCE_CCPA_REQUEST,
        ],
    },
    "P3.1": {
        "name": "Collection Limitation",
        "description": "Personal information collection is limited.",
        "event_types": [AuditEventType.MEMORY_STORE, AuditEventType.DATA_CREATE],
    },
    "P4.1": {
        "name": "Use, Retention, and Disposal",
        "description": "Personal information is used, retained, and disposed of appropriately.",
        "event_types": [
            AuditEventType.DATA_DELETE,
            AuditEventType.MEMORY_DELETE,
            AuditEventType.COMPLIANCE_DATA_RETENTION,
        ],
    },
    "P6.1": {
        "name": "Data Subject Rights",
        "description": "Data subject rights are supported.",
        "event_types": [
            AuditEventType.COMPLIANCE_GDPR_REQUEST,
            AuditEventType.COMPLIANCE_GDPR_COMPLETED,
            AuditEventType.COMPLIANCE_CCPA_REQUEST,
        ],
    },
}


class ComplianceReporter:
    """
    Generate compliance reports for SOC 2 and other standards.
    
    Example:
        reporter = ComplianceReporter(audit_storage)
        report = await reporter.generate_soc2_report(
            tenant_id="tenant_123",
            period_start=datetime(2024, 1, 1),
            period_end=datetime(2024, 12, 31),
        )
        print(report.to_json())
    """
    
    def __init__(self, storage: PostgresAuditStorage):
        self._storage = storage
    
    async def generate_soc2_report(
        self,
        tenant_id: str,
        period_start: datetime,
        period_end: datetime,
        report_type: Literal["type1", "type2"] = "type2",
    ) -> ComplianceReport:
        """
        Generate a SOC 2 compliance report.
        
        Type 1: Point-in-time assessment of control design
        Type 2: Assessment of control operating effectiveness over time
        """
        import uuid
        
        controls = []
        
        for control_id, control_info in SOC2_CONTROLS.items():
            evidence = await self._evaluate_control(
                tenant_id=tenant_id,
                control_id=control_id,
                control_info=control_info,
                period_start=period_start,
                period_end=period_end,
            )
            controls.append(evidence)
        
        # Calculate summary
        total = len(controls)
        passed = sum(1 for c in controls if c.status == "passed")
        failed = sum(1 for c in controls if c.status == "failed")
        warning = sum(1 for c in controls if c.status == "warning")
        
        # Determine overall status
        if failed > 0:
            overall_status = "non_compliant"
        elif warning > 0:
            overall_status = "needs_attention"
        else:
            overall_status = "compliant"
        
        # Calculate score (exclude not_applicable)
        applicable = total - sum(1 for c in controls if c.status == "not_applicable")
        score = (passed / applicable * 100) if applicable > 0 else 100.0
        
        return ComplianceReport(
            report_id=str(uuid.uuid4()),
            standard=ComplianceStandard.SOC2_TYPE2 if report_type == "type2" else ComplianceStandard.SOC2_TYPE1,
            tenant_id=tenant_id,
            generated_at=datetime.now(timezone.utc),
            period_start=period_start,
            period_end=period_end,
            overall_status=overall_status,
            compliance_score=round(score, 2),
            controls=controls,
            total_controls=total,
            passed_controls=passed,
            failed_controls=failed,
            warning_controls=warning,
        )
    
    async def _evaluate_control(
        self,
        tenant_id: str,
        control_id: str,
        control_info: dict,
        period_start: datetime,
        period_end: datetime,
    ) -> ControlEvidence:
        """Evaluate a single control."""
        event_types = control_info.get("event_types", [])
        
        # Query relevant events
        events = await self._storage.query(
            tenant_id=tenant_id,
            start_time=period_start,
            end_time=period_end,
            event_types=event_types,
            limit=1000,
        )
        
        # Get sample events (last 5)
        sample_events = [e.to_dict() for e in events[:5]]
        
        # Evaluate based on control type
        findings = []
        recommendations = []
        
        if len(events) == 0:
            # No evidence - warning for most controls
            status = "warning"
            findings.append(f"No events found for control {control_id}")
            recommendations.append("Ensure logging is enabled for relevant activities")
        else:
            # Check for failures
            failure_count = sum(1 for e in events if e.outcome == "failure")
            failure_rate = failure_count / len(events) if events else 0
            
            if control_id.startswith("CC6") or control_id.startswith("CC7"):
                # Access controls - some failures expected
                if failure_rate > 0.3:  # More than 30% failures
                    status = "warning"
                    findings.append(f"High failure rate: {failure_rate:.1%}")
                    recommendations.append("Review access control policies")
                else:
                    status = "passed"
            elif control_id.startswith("A1"):
                # Availability - check for system errors
                error_events = [e for e in events if e.event_type == AuditEventType.SYSTEM_ERROR]
                if len(error_events) > 10:
                    status = "warning"
                    findings.append(f"Multiple system errors detected: {len(error_events)}")
                    recommendations.append("Review system stability and error handling")
                else:
                    status = "passed"
            else:
                # Generic evaluation
                if failure_rate > 0.1:  # More than 10% failures
                    status = "warning"
                    findings.append(f"Failure rate: {failure_rate:.1%}")
                else:
                    status = "passed"
        
        return ControlEvidence(
            control_id=control_id,
            control_name=control_info["name"],
            description=control_info["description"],
            status=status,
            evidence_count=len(events),
            sample_events=sample_events,
            findings=findings,
            recommendations=recommendations,
        )
    
    async def generate_gdpr_report(
        self,
        tenant_id: str,
        period_start: datetime,
        period_end: datetime,
    ) -> ComplianceReport:
        """Generate a GDPR compliance report."""
        import uuid
        
        # GDPR specific controls
        gdpr_controls = [
            {
                "control_id": "GDPR-5.1",
                "name": "Lawfulness of Processing",
                "description": "Data processing must have a lawful basis",
                "event_types": [AuditEventType.DATA_CREATE, AuditEventType.MEMORY_STORE],
            },
            {
                "control_id": "GDPR-12.1",
                "name": "Data Subject Access Requests",
                "description": "Respond to data subject requests within 30 days",
                "event_types": [
                    AuditEventType.COMPLIANCE_GDPR_REQUEST,
                    AuditEventType.COMPLIANCE_GDPR_COMPLETED,
                ],
            },
            {
                "control_id": "GDPR-17.1",
                "name": "Right to Erasure",
                "description": "Support data deletion requests",
                "event_types": [AuditEventType.DATA_DELETE, AuditEventType.MEMORY_DELETE],
            },
            {
                "control_id": "GDPR-32.1",
                "name": "Security of Processing",
                "description": "Implement appropriate security measures",
                "event_types": [
                    AuditEventType.SECURITY_KEY_ROTATED,
                    AuditEventType.SECURITY_ENCRYPTION_ENABLED,
                ],
            },
            {
                "control_id": "GDPR-33.1",
                "name": "Breach Notification",
                "description": "Report breaches within 72 hours",
                "event_types": [AuditEventType.SECURITY_ALERT],
            },
        ]
        
        controls = []
        for control_info in gdpr_controls:
            evidence = await self._evaluate_control(
                tenant_id=tenant_id,
                control_id=control_info["control_id"],
                control_info=control_info,
                period_start=period_start,
                period_end=period_end,
            )
            controls.append(evidence)
        
        # Calculate summary
        total = len(controls)
        passed = sum(1 for c in controls if c.status == "passed")
        failed = sum(1 for c in controls if c.status == "failed")
        warning = sum(1 for c in controls if c.status == "warning")
        
        overall_status = "non_compliant" if failed > 0 else ("needs_attention" if warning > 0 else "compliant")
        applicable = total - sum(1 for c in controls if c.status == "not_applicable")
        score = (passed / applicable * 100) if applicable > 0 else 100.0
        
        return ComplianceReport(
            report_id=str(uuid.uuid4()),
            standard=ComplianceStandard.GDPR,
            tenant_id=tenant_id,
            generated_at=datetime.now(timezone.utc),
            period_start=period_start,
            period_end=period_end,
            overall_status=overall_status,
            compliance_score=round(score, 2),
            controls=controls,
            total_controls=total,
            passed_controls=passed,
            failed_controls=failed,
            warning_controls=warning,
        )
    
    async def get_executive_summary(
        self,
        tenant_id: str,
        period_start: datetime,
        period_end: datetime,
    ) -> dict:
        """Generate an executive summary of compliance status."""
        
        # Get basic stats
        summary = await self._storage.get_compliance_summary(
            tenant_id=tenant_id,
            start_date=period_start,
            end_date=period_end,
        )
        
        # Verify chain integrity
        integrity = await self._storage.verify_chain(
            tenant_id=tenant_id,
            start_time=period_start,
            end_time=period_end,
        )
        
        # Generate SOC 2 report for scoring
        soc2_report = await self.generate_soc2_report(
            tenant_id=tenant_id,
            period_start=period_start,
            period_end=period_end,
        )
        
        return {
            "tenant_id": tenant_id,
            "period": {
                "start": period_start.isoformat(),
                "end": period_end.isoformat(),
            },
            "compliance_score": soc2_report.compliance_score,
            "overall_status": soc2_report.overall_status,
            "audit_log_integrity": "verified" if integrity["verified"] else "compromised",
            "total_events": summary["total_events"],
            "success_rate": f"{summary['success_rate']:.1%}",
            "controls_summary": {
                "total": soc2_report.total_controls,
                "passed": soc2_report.passed_controls,
                "failed": soc2_report.failed_controls,
                "warnings": soc2_report.warning_controls,
            },
            "key_findings": [
                finding
                for control in soc2_report.controls
                for finding in control.findings
            ][:10],  # Top 10 findings
            "recommendations": [
                rec
                for control in soc2_report.controls
                for rec in control.recommendations
            ][:10],  # Top 10 recommendations
        }
