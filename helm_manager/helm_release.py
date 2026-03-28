"""
Helm Release Manager — manages Helm chart releases across Kubernetes namespaces.

Demonstrates Helm-based platform engineering patterns:
- Release lifecycle management (install, upgrade, uninstall)
- Chart validation (naming conventions, semantic versioning)
- Multi-environment promotion via namespace-scoped releases
- Values management across environments
"""

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple


class HelmReleaseStatus(Enum):
    PENDING = "PENDING"
    DEPLOYED = "DEPLOYED"
    FAILED = "FAILED"
    SUPERSEDED = "SUPERSEDED"
    UNINSTALLING = "UNINSTALLING"


@dataclass
class HelmRelease:
    name: str
    chart: str
    namespace: str
    version: str
    values: Dict = field(default_factory=dict)
    status: HelmReleaseStatus = HelmReleaseStatus.PENDING

    def __post_init__(self):
        if not self.name:
            raise ValueError("HelmRelease name cannot be empty")
        if not self.chart:
            raise ValueError("HelmRelease chart cannot be empty")
        if not self.namespace:
            raise ValueError("HelmRelease namespace cannot be empty")
        if not re.match(r"^\d+\.\d+\.\d+$", self.version):
            raise ValueError(
                f"Invalid chart version '{self.version}'. Expected format: X.Y.Z (e.g. 1.2.3)"
            )
        if self.values is None:
            self.values = {}

    def upgrade(self, new_version: str, new_values: Dict) -> None:
        if not re.match(r"^\d+\.\d+\.\d+$", new_version):
            raise ValueError(
                f"Invalid chart version '{new_version}'. Expected format: X.Y.Z"
            )
        self.version = new_version
        self.values = new_values
        self.status = HelmReleaseStatus.DEPLOYED

    @property
    def is_deployed(self) -> bool:
        return self.status == HelmReleaseStatus.DEPLOYED


class HelmChartValidator:
    """Validates Helm chart names, versions, and values."""

    def validate_chart_name(self, name: str) -> None:
        if not name:
            raise ValueError("Chart name cannot be empty")
        if not re.match(r"^[a-zA-Z0-9\-]+$", name):
            raise ValueError(
                f"Chart name '{name}' contains invalid characters. Only alphanumeric and hyphens are allowed."
            )

    def validate_values(self, values_dict) -> None:
        if values_dict is None:
            raise ValueError("values_dict cannot be None")

    def validate_version(self, version: str) -> None:
        if not re.match(r"^\d+\.\d+\.\d+$", version):
            raise ValueError(
                f"Invalid chart version '{version}'. Expected format: X.Y.Z (e.g. 1.2.3)"
            )


class HelmReleaseManager:
    """Manages Helm releases across multiple Kubernetes namespaces."""

    def __init__(self):
        # Key: (name, namespace)
        self._releases: Dict[Tuple[str, str], HelmRelease] = {}

    def install(self, release: HelmRelease) -> HelmRelease:
        key = (release.name, release.namespace)
        if key in self._releases:
            raise ValueError(
                f"Release '{release.name}' already exists in namespace '{release.namespace}'"
            )
        release.status = HelmReleaseStatus.DEPLOYED
        self._releases[key] = release
        return release

    def uninstall(self, name: str, namespace: str) -> HelmRelease:
        key = (name, namespace)
        release = self._releases.get(key)
        if release is None:
            raise ValueError(
                f"Release '{name}' not found in namespace '{namespace}'"
            )
        release.status = HelmReleaseStatus.UNINSTALLING
        return release

    def upgrade(
        self, name: str, namespace: str, new_version: str, new_values: Dict
    ) -> HelmRelease:
        key = (name, namespace)
        release = self._releases.get(key)
        if release is None:
            raise ValueError(
                f"Release '{name}' not found in namespace '{namespace}'"
            )
        release.upgrade(new_version, new_values)
        return release

    def get_release(self, name: str, namespace: str) -> Optional[HelmRelease]:
        return self._releases.get((name, namespace))

    def list_releases(self, namespace: str) -> List[HelmRelease]:
        return [
            r for (n, ns), r in self._releases.items() if ns == namespace
        ]

    @property
    def total_releases(self) -> int:
        return len(self._releases)
