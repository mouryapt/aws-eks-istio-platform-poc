"""
GitOps Reconciler — drift detection and sync state management for GitOps applications.

Demonstrates GitOps / ArgoCD-style patterns:
- Application registration with Git repo + target revision
- Drift detection between desired state (Git) and actual state (cluster)
- ADDED / REMOVED / MODIFIED drift classification
- Reconciliation (sync) clearing drift and restoring SYNCED state
- Out-of-sync reporting across all managed applications
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class SyncStatus(Enum):
    SYNCED = "SYNCED"
    OUT_OF_SYNC = "OUT_OF_SYNC"
    PROGRESSING = "PROGRESSING"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"


class DriftType(Enum):
    ADDED = "ADDED"
    REMOVED = "REMOVED"
    MODIFIED = "MODIFIED"
    NONE = "NONE"


@dataclass
class ResourceDrift:
    resource_name: str
    resource_type: str
    drift_type: DriftType
    details: str = ""


@dataclass
class GitOpsApplication:
    name: str
    repo_url: str
    target_revision: str
    namespace: str
    sync_status: SyncStatus = SyncStatus.UNKNOWN
    drifts: List[ResourceDrift] = field(default_factory=list)

    def __post_init__(self):
        if not self.name:
            raise ValueError("GitOpsApplication name cannot be empty")
        if not self.repo_url:
            raise ValueError("GitOpsApplication repo_url cannot be empty")
        if not self.target_revision:
            raise ValueError("GitOpsApplication target_revision cannot be empty")

    def add_drift(self, drift: ResourceDrift) -> None:
        self.drifts.append(drift)

    def clear_drifts(self) -> None:
        self.drifts.clear()
        self.sync_status = SyncStatus.SYNCED

    @property
    def has_drift(self) -> bool:
        return any(d.drift_type != DriftType.NONE for d in self.drifts)

    @property
    def drift_count(self) -> int:
        return len(self.drifts)


class GitOpsReconciler:
    """Manages GitOps applications and reconciles desired vs actual state."""

    def __init__(self):
        self._applications: Dict[str, GitOpsApplication] = {}

    def register_application(self, app: GitOpsApplication) -> None:
        if app.name in self._applications:
            raise ValueError(f"Application '{app.name}' already registered")
        self._applications[app.name] = app

    def get_application(self, name: str) -> Optional[GitOpsApplication]:
        return self._applications.get(name)

    def detect_drift(
        self,
        app_name: str,
        desired_resources: List[str],
        actual_resources: List[str],
    ) -> List[ResourceDrift]:
        app = self._applications.get(app_name)
        if app is None:
            raise ValueError(f"Application '{app_name}' not found")

        desired_set = set(desired_resources)
        actual_set = set(actual_resources)

        drifts: List[ResourceDrift] = []

        # Resources in actual but not in desired → ADDED (unexpected extra resources)
        for resource in actual_set - desired_set:
            drift = ResourceDrift(
                resource_name=resource,
                resource_type="Kubernetes",
                drift_type=DriftType.ADDED,
                details=f"Resource '{resource}' exists in cluster but not in desired state",
            )
            drifts.append(drift)
            app.add_drift(drift)

        # Resources in desired but not in actual → REMOVED (missing resources)
        for resource in desired_set - actual_set:
            drift = ResourceDrift(
                resource_name=resource,
                resource_type="Kubernetes",
                drift_type=DriftType.REMOVED,
                details=f"Resource '{resource}' expected but not found in cluster",
            )
            drifts.append(drift)
            app.add_drift(drift)

        if drifts:
            app.sync_status = SyncStatus.OUT_OF_SYNC
        else:
            app.sync_status = SyncStatus.SYNCED

        return drifts

    def reconcile(self, app_name: str) -> GitOpsApplication:
        app = self._applications.get(app_name)
        if app is None:
            raise ValueError(f"Application '{app_name}' not found")
        app.clear_drifts()
        return app

    def get_sync_report(self) -> Dict:
        report = {}
        for name, app in self._applications.items():
            report[name] = {
                "sync_status": app.sync_status.value,
                "drift_count": app.drift_count,
                "has_drift": app.has_drift,
                "namespace": app.namespace,
                "repo_url": app.repo_url,
                "target_revision": app.target_revision,
            }
        return report

    @property
    def out_of_sync_count(self) -> int:
        return sum(
            1
            for app in self._applications.values()
            if app.sync_status == SyncStatus.OUT_OF_SYNC
        )
