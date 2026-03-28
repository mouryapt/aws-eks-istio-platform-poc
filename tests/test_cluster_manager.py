"""Tests for eks_platform/cluster_manager.py"""

import pytest
from eks_platform.cluster_manager import (
    ClusterStatus,
    EKSCluster,
    EKSPlatformManager,
    NodeGroup,
    NodeGroupType,
)


# ---------------------------------------------------------------------------
# NodeGroup tests
# ---------------------------------------------------------------------------

class TestNodeGroup:
    def test_create_valid_node_group(self):
        ng = NodeGroup("workers", "t3.medium", 2, 1, 5)
        assert ng.name == "workers"
        assert ng.desired_size == 2
        assert ng.min_size == 1
        assert ng.max_size == 5

    def test_node_group_default_type_is_on_demand(self):
        ng = NodeGroup("workers", "t3.medium", 2, 1, 5)
        assert ng.node_type == NodeGroupType.ON_DEMAND

    def test_node_group_spot_type(self):
        ng = NodeGroup("spot-workers", "t3.medium", 2, 1, 5, NodeGroupType.SPOT)
        assert ng.node_type == NodeGroupType.SPOT

    def test_node_group_empty_name_raises(self):
        with pytest.raises(ValueError, match="name cannot be empty"):
            NodeGroup("", "t3.medium", 2, 1, 5)

    def test_node_group_negative_desired_raises(self):
        with pytest.raises(ValueError, match="desired_size cannot be negative"):
            NodeGroup("workers", "t3.medium", -1, 0, 5)

    def test_node_group_min_greater_than_max_raises(self):
        with pytest.raises(ValueError, match="min_size cannot be greater than max_size"):
            NodeGroup("workers", "t3.medium", 3, 5, 3)

    def test_node_group_desired_exceeds_max_raises(self):
        with pytest.raises(ValueError, match="desired_size cannot exceed max_size"):
            NodeGroup("workers", "t3.medium", 6, 1, 5)

    def test_node_group_desired_below_min_raises(self):
        with pytest.raises(ValueError, match="desired_size cannot be less than min_size"):
            NodeGroup("workers", "t3.medium", 0, 1, 5)

    def test_is_valid_scaling_true(self):
        ng = NodeGroup("workers", "t3.medium", 3, 1, 5)
        assert ng.is_valid_scaling is True

    def test_is_valid_scaling_at_min(self):
        ng = NodeGroup("workers", "t3.medium", 1, 1, 5)
        assert ng.is_valid_scaling is True

    def test_is_valid_scaling_at_max(self):
        ng = NodeGroup("workers", "t3.medium", 5, 1, 5)
        assert ng.is_valid_scaling is True

    def test_zero_desired_with_zero_min(self):
        ng = NodeGroup("workers", "t3.medium", 0, 0, 5)
        assert ng.desired_size == 0
        assert ng.is_valid_scaling is True


# ---------------------------------------------------------------------------
# EKSCluster tests
# ---------------------------------------------------------------------------

class TestEKSCluster:
    def test_create_valid_cluster(self):
        c = EKSCluster("prod", "eu-west-2", "1.28")
        assert c.name == "prod"
        assert c.status == ClusterStatus.CREATING

    def test_cluster_empty_name_raises(self):
        with pytest.raises(ValueError, match="Cluster name cannot be empty"):
            EKSCluster("", "eu-west-2", "1.28")

    def test_cluster_invalid_version_raises(self):
        with pytest.raises(ValueError, match="Invalid Kubernetes version"):
            EKSCluster("prod", "eu-west-2", "128")

    def test_cluster_version_without_dot_raises(self):
        with pytest.raises(ValueError, match="Invalid Kubernetes version"):
            EKSCluster("prod", "eu-west-2", "v1.28")

    def test_cluster_add_node_group(self):
        c = EKSCluster("prod", "eu-west-2", "1.28")
        ng = NodeGroup("workers", "t3.medium", 2, 1, 5)
        c.add_node_group(ng)
        assert len(c.node_groups) == 1
        assert c.node_groups[0].name == "workers"

    def test_cluster_total_nodes_empty(self):
        c = EKSCluster("prod", "eu-west-2", "1.28")
        assert c.total_nodes == 0

    def test_cluster_total_nodes_with_groups(self):
        c = EKSCluster("prod", "eu-west-2", "1.28")
        c.add_node_group(NodeGroup("ng1", "t3.medium", 3, 1, 5))
        c.add_node_group(NodeGroup("ng2", "t3.large", 2, 1, 5))
        assert c.total_nodes == 5

    def test_cluster_is_ready_false_on_create(self):
        c = EKSCluster("prod", "eu-west-2", "1.28")
        assert c.is_ready is False

    def test_cluster_is_ready_true_when_active(self):
        c = EKSCluster("prod", "eu-west-2", "1.28", status=ClusterStatus.ACTIVE)
        assert c.is_ready is True

    def test_register_irsa_role(self):
        c = EKSCluster("prod", "eu-west-2", "1.28")
        c.register_irsa_role("s3-reader", "arn:aws:iam::123456789:role/s3-reader")
        assert c.irsa_roles["s3-reader"] == "arn:aws:iam::123456789:role/s3-reader"

    def test_register_irsa_role_empty_service_account_raises(self):
        c = EKSCluster("prod", "eu-west-2", "1.28")
        with pytest.raises(ValueError, match="service_account cannot be empty"):
            c.register_irsa_role("", "arn:aws:iam::123456789:role/s3-reader")

    def test_register_multiple_irsa_roles(self):
        c = EKSCluster("prod", "eu-west-2", "1.28")
        c.register_irsa_role("s3-reader", "arn:aws:iam::1:role/s3")
        c.register_irsa_role("dynamo-writer", "arn:aws:iam::1:role/dynamo")
        assert len(c.irsa_roles) == 2


# ---------------------------------------------------------------------------
# EKSPlatformManager tests
# ---------------------------------------------------------------------------

class TestEKSPlatformManager:
    def setup_method(self):
        self.manager = EKSPlatformManager()

    def test_create_cluster(self):
        cluster = self.manager.create_cluster("prod", "eu-west-2", "1.28")
        assert cluster.name == "prod"
        assert self.manager.total_clusters == 1

    def test_create_duplicate_cluster_raises(self):
        self.manager.create_cluster("prod", "eu-west-2", "1.28")
        with pytest.raises(ValueError, match="already exists"):
            self.manager.create_cluster("prod", "eu-west-2", "1.28")

    def test_activate_cluster(self):
        self.manager.create_cluster("prod", "eu-west-2", "1.28")
        cluster = self.manager.activate_cluster("prod")
        assert cluster.status == ClusterStatus.ACTIVE

    def test_activate_nonexistent_cluster_raises(self):
        with pytest.raises(ValueError, match="not found"):
            self.manager.activate_cluster("nonexistent")

    def test_delete_cluster(self):
        self.manager.create_cluster("prod", "eu-west-2", "1.28")
        cluster = self.manager.delete_cluster("prod")
        assert cluster.status == ClusterStatus.DELETING

    def test_delete_nonexistent_cluster_raises(self):
        with pytest.raises(ValueError, match="not found"):
            self.manager.delete_cluster("nonexistent")

    def test_get_cluster_returns_cluster(self):
        self.manager.create_cluster("prod", "eu-west-2", "1.28")
        c = self.manager.get_cluster("prod")
        assert c is not None
        assert c.name == "prod"

    def test_get_cluster_returns_none_for_unknown(self):
        assert self.manager.get_cluster("unknown") is None

    def test_scale_node_group(self):
        self.manager.create_cluster("prod", "eu-west-2", "1.28")
        cluster = self.manager.get_cluster("prod")
        ng = NodeGroup("workers", "t3.medium", 2, 1, 5)
        cluster.add_node_group(ng)
        updated_ng = self.manager.scale_node_group("prod", "workers", 4)
        assert updated_ng.desired_size == 4

    def test_scale_node_group_exceeds_max_raises(self):
        self.manager.create_cluster("prod", "eu-west-2", "1.28")
        cluster = self.manager.get_cluster("prod")
        cluster.add_node_group(NodeGroup("workers", "t3.medium", 2, 1, 5))
        with pytest.raises(ValueError, match="exceeds max_size"):
            self.manager.scale_node_group("prod", "workers", 10)

    def test_scale_node_group_below_min_raises(self):
        self.manager.create_cluster("prod", "eu-west-2", "1.28")
        cluster = self.manager.get_cluster("prod")
        cluster.add_node_group(NodeGroup("workers", "t3.medium", 2, 1, 5))
        with pytest.raises(ValueError, match="below min_size"):
            self.manager.scale_node_group("prod", "workers", 0)

    def test_scale_nonexistent_cluster_raises(self):
        with pytest.raises(ValueError, match="not found"):
            self.manager.scale_node_group("nonexistent", "workers", 3)

    def test_scale_nonexistent_ng_raises(self):
        self.manager.create_cluster("prod", "eu-west-2", "1.28")
        with pytest.raises(ValueError, match="not found"):
            self.manager.scale_node_group("prod", "nonexistent", 3)

    def test_get_cluster_report(self):
        self.manager.create_cluster("prod", "eu-west-2", "1.28")
        self.manager.activate_cluster("prod")
        report = self.manager.get_cluster_report("prod")
        assert report["name"] == "prod"
        assert report["status"] == "ACTIVE"
        assert report["is_ready"] is True
        assert report["total_nodes"] == 0

    def test_get_cluster_report_nonexistent_raises(self):
        with pytest.raises(ValueError, match="not found"):
            self.manager.get_cluster_report("nonexistent")

    def test_total_clusters_empty(self):
        assert self.manager.total_clusters == 0

    def test_total_clusters_multiple(self):
        self.manager.create_cluster("prod", "eu-west-2", "1.28")
        self.manager.create_cluster("staging", "eu-west-1", "1.27")
        assert self.manager.total_clusters == 2
