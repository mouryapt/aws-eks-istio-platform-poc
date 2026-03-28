"""
EKS Cluster Manager — manages EKS cluster lifecycle, node groups, and IRSA roles.

Demonstrates AWS EKS platform engineering patterns:
- Cluster lifecycle management (create, activate, delete)
- Node group configuration with scaling validation
- IAM Roles for Service Accounts (IRSA) registration
- Multi-cluster management with status tracking
"""

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class NodeGroupType(Enum):
    ON_DEMAND = "ON_DEMAND"
    SPOT = "SPOT"
    FARGATE = "FARGATE"


class ClusterStatus(Enum):
    CREATING = "CREATING"
    ACTIVE = "ACTIVE"
    UPDATING = "UPDATING"
    DELETING = "DELETING"
    FAILED = "FAILED"


@dataclass
class NodeGroup:
    name: str
    instance_type: str
    desired_size: int
    min_size: int
    max_size: int
    node_type: NodeGroupType = NodeGroupType.ON_DEMAND

    def __post_init__(self):
        if not self.name:
            raise ValueError("NodeGroup name cannot be empty")
        if self.desired_size < 0:
            raise ValueError("desired_size cannot be negative")
        if self.min_size > self.max_size:
            raise ValueError("min_size cannot be greater than max_size")
        if self.desired_size > self.max_size:
            raise ValueError("desired_size cannot exceed max_size")
        if self.desired_size < self.min_size:
            raise ValueError("desired_size cannot be less than min_size")

    @property
    def is_valid_scaling(self) -> bool:
        return self.min_size <= self.desired_size <= self.max_size


@dataclass
class EKSCluster:
    name: str
    region: str
    version: str
    status: ClusterStatus = ClusterStatus.CREATING
    node_groups: List[NodeGroup] = field(default_factory=list)
    irsa_roles: Dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        if not self.name:
            raise ValueError("Cluster name cannot be empty")
        if not re.match(r"^\d+\.\d+$", self.version):
            raise ValueError(
                f"Invalid Kubernetes version '{self.version}'. Expected format: X.XX (e.g. 1.28)"
            )

    def add_node_group(self, ng: NodeGroup) -> None:
        self.node_groups.append(ng)

    def register_irsa_role(self, service_account: str, role_arn: str) -> None:
        if not service_account:
            raise ValueError("service_account cannot be empty")
        self.irsa_roles[service_account] = role_arn

    @property
    def total_nodes(self) -> int:
        return sum(ng.desired_size for ng in self.node_groups)

    @property
    def is_ready(self) -> bool:
        return self.status == ClusterStatus.ACTIVE


class EKSPlatformManager:
    """Manages multiple EKS clusters across regions."""

    def __init__(self):
        self._clusters: Dict[str, EKSCluster] = {}

    def create_cluster(self, name: str, region: str, version: str) -> EKSCluster:
        if name in self._clusters:
            raise ValueError(f"Cluster '{name}' already exists")
        cluster = EKSCluster(name=name, region=region, version=version)
        self._clusters[name] = cluster
        return cluster

    def activate_cluster(self, name: str) -> EKSCluster:
        cluster = self._clusters.get(name)
        if cluster is None:
            raise ValueError(f"Cluster '{name}' not found")
        cluster.status = ClusterStatus.ACTIVE
        return cluster

    def delete_cluster(self, name: str) -> EKSCluster:
        cluster = self._clusters.get(name)
        if cluster is None:
            raise ValueError(f"Cluster '{name}' not found")
        cluster.status = ClusterStatus.DELETING
        return cluster

    def get_cluster(self, name: str) -> Optional[EKSCluster]:
        return self._clusters.get(name)

    def scale_node_group(
        self, cluster_name: str, ng_name: str, desired: int
    ) -> NodeGroup:
        cluster = self._clusters.get(cluster_name)
        if cluster is None:
            raise ValueError(f"Cluster '{cluster_name}' not found")
        ng = next((g for g in cluster.node_groups if g.name == ng_name), None)
        if ng is None:
            raise ValueError(
                f"NodeGroup '{ng_name}' not found in cluster '{cluster_name}'"
            )
        if desired > ng.max_size:
            raise ValueError(
                f"desired_size {desired} exceeds max_size {ng.max_size} for node group '{ng_name}'"
            )
        if desired < ng.min_size:
            raise ValueError(
                f"desired_size {desired} is below min_size {ng.min_size} for node group '{ng_name}'"
            )
        ng.desired_size = desired
        return ng

    def get_cluster_report(self, cluster_name: str) -> Dict:
        cluster = self._clusters.get(cluster_name)
        if cluster is None:
            raise ValueError(f"Cluster '{cluster_name}' not found")
        return {
            "name": cluster.name,
            "region": cluster.region,
            "version": cluster.version,
            "status": cluster.status.value,
            "total_nodes": cluster.total_nodes,
            "node_group_count": len(cluster.node_groups),
            "irsa_role_count": len(cluster.irsa_roles),
            "is_ready": cluster.is_ready,
        }

    @property
    def total_clusters(self) -> int:
        return len(self._clusters)
