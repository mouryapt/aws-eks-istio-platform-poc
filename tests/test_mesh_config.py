"""Tests for istio_mesh/mesh_config.py"""

import pytest
from istio_mesh.mesh_config import (
    DestinationRule,
    IstioMeshManager,
    PeerAuthentication,
    TrafficPolicy,
    VirtualService,
    mTLSMode,
)


# ---------------------------------------------------------------------------
# VirtualService tests
# ---------------------------------------------------------------------------

class TestVirtualService:
    def test_create_valid_virtual_service(self):
        vs = VirtualService("reviews-vs", "reviews.default.svc.cluster.local")
        assert vs.name == "reviews-vs"
        assert vs.host == "reviews.default.svc.cluster.local"
        assert vs.timeout_seconds == 30

    def test_virtual_service_custom_timeout(self):
        vs = VirtualService("reviews-vs", "reviews.svc", timeout_seconds=60)
        assert vs.timeout_seconds == 60

    def test_empty_name_raises(self):
        with pytest.raises(ValueError, match="name cannot be empty"):
            VirtualService("", "reviews.svc")

    def test_empty_host_raises(self):
        with pytest.raises(ValueError, match="host cannot be empty"):
            VirtualService("reviews-vs", "")

    def test_zero_timeout_raises(self):
        with pytest.raises(ValueError, match="timeout_seconds must be greater than 0"):
            VirtualService("vs", "host.svc", timeout_seconds=0)

    def test_negative_timeout_raises(self):
        with pytest.raises(ValueError, match="timeout_seconds must be greater than 0"):
            VirtualService("vs", "host.svc", timeout_seconds=-5)

    def test_add_route(self):
        vs = VirtualService("reviews-vs", "reviews.svc")
        vs.add_route("reviews-v1", 80)
        vs.add_route("reviews-v2", 20)
        assert len(vs.routes) == 2

    def test_total_weight(self):
        vs = VirtualService("reviews-vs", "reviews.svc")
        vs.add_route("reviews-v1", 80)
        vs.add_route("reviews-v2", 20)
        assert vs.total_weight == 100

    def test_is_valid_with_100_weight(self):
        vs = VirtualService("reviews-vs", "reviews.svc")
        vs.add_route("reviews-v1", 100)
        assert vs.is_valid is True

    def test_is_valid_with_zero_routes(self):
        vs = VirtualService("reviews-vs", "reviews.svc")
        assert vs.is_valid is True

    def test_is_invalid_with_partial_weight(self):
        vs = VirtualService("reviews-vs", "reviews.svc")
        vs.add_route("reviews-v1", 50)
        assert vs.is_valid is False

    def test_add_route_negative_weight_raises(self):
        vs = VirtualService("reviews-vs", "reviews.svc")
        with pytest.raises(ValueError, match="weight cannot be negative"):
            vs.add_route("reviews-v1", -10)

    def test_add_route_weight_over_100_raises(self):
        vs = VirtualService("reviews-vs", "reviews.svc")
        with pytest.raises(ValueError, match="weight cannot exceed 100"):
            vs.add_route("reviews-v1", 110)

    def test_add_route_zero_weight_allowed(self):
        vs = VirtualService("reviews-vs", "reviews.svc")
        vs.add_route("reviews-v1", 0)
        assert vs.total_weight == 0


# ---------------------------------------------------------------------------
# DestinationRule tests
# ---------------------------------------------------------------------------

class TestDestinationRule:
    def test_create_valid_destination_rule(self):
        dr = DestinationRule("reviews-dr", "reviews.svc", TrafficPolicy.ROUND_ROBIN)
        assert dr.name == "reviews-dr"
        assert dr.traffic_policy == TrafficPolicy.ROUND_ROBIN
        assert dr.connection_pool_size == 100

    def test_empty_name_raises(self):
        with pytest.raises(ValueError, match="name cannot be empty"):
            DestinationRule("", "reviews.svc", TrafficPolicy.ROUND_ROBIN)

    def test_empty_host_raises(self):
        with pytest.raises(ValueError, match="host cannot be empty"):
            DestinationRule("reviews-dr", "", TrafficPolicy.ROUND_ROBIN)

    def test_zero_connection_pool_raises(self):
        with pytest.raises(ValueError, match="connection_pool_size must be greater than 0"):
            DestinationRule("reviews-dr", "reviews.svc", TrafficPolicy.ROUND_ROBIN, connection_pool_size=0)

    def test_negative_connection_pool_raises(self):
        with pytest.raises(ValueError, match="connection_pool_size must be greater than 0"):
            DestinationRule("reviews-dr", "reviews.svc", TrafficPolicy.ROUND_ROBIN, connection_pool_size=-1)

    def test_least_conn_policy(self):
        dr = DestinationRule("reviews-dr", "reviews.svc", TrafficPolicy.LEAST_CONN)
        assert dr.traffic_policy == TrafficPolicy.LEAST_CONN


# ---------------------------------------------------------------------------
# PeerAuthentication tests
# ---------------------------------------------------------------------------

class TestPeerAuthentication:
    def test_create_valid_peer_authentication(self):
        pa = PeerAuthentication("default", mTLSMode.STRICT)
        assert pa.namespace == "default"
        assert pa.mtls_mode == mTLSMode.STRICT

    def test_empty_namespace_raises(self):
        with pytest.raises(ValueError, match="namespace cannot be empty"):
            PeerAuthentication("", mTLSMode.STRICT)

    def test_is_mesh_wide_no_selector(self):
        pa = PeerAuthentication("default", mTLSMode.STRICT)
        assert pa.is_mesh_wide is True

    def test_is_not_mesh_wide_with_selector(self):
        pa = PeerAuthentication("default", mTLSMode.STRICT, selector="app=reviews")
        assert pa.is_mesh_wide is False

    def test_permissive_mode(self):
        pa = PeerAuthentication("default", mTLSMode.PERMISSIVE)
        assert pa.mtls_mode == mTLSMode.PERMISSIVE

    def test_disabled_mode(self):
        pa = PeerAuthentication("default", mTLSMode.DISABLED)
        assert pa.mtls_mode == mTLSMode.DISABLED


# ---------------------------------------------------------------------------
# IstioMeshManager tests
# ---------------------------------------------------------------------------

class TestIstioMeshManager:
    def setup_method(self):
        self.manager = IstioMeshManager()

    def test_apply_virtual_service(self):
        vs = VirtualService("reviews-vs", "reviews.svc")
        self.manager.apply_virtual_service(vs)
        assert self.manager.get_virtual_service("reviews-vs") is not None

    def test_apply_duplicate_virtual_service_raises(self):
        vs = VirtualService("reviews-vs", "reviews.svc")
        self.manager.apply_virtual_service(vs)
        with pytest.raises(ValueError, match="already exists"):
            self.manager.apply_virtual_service(vs)

    def test_get_virtual_service_not_found(self):
        assert self.manager.get_virtual_service("nonexistent") is None

    def test_apply_destination_rule(self):
        dr = DestinationRule("reviews-dr", "reviews.svc", TrafficPolicy.ROUND_ROBIN)
        self.manager.apply_destination_rule(dr)
        assert self.manager.total_policies == 1

    def test_apply_duplicate_destination_rule_raises(self):
        dr = DestinationRule("reviews-dr", "reviews.svc", TrafficPolicy.ROUND_ROBIN)
        self.manager.apply_destination_rule(dr)
        with pytest.raises(ValueError, match="already exists"):
            self.manager.apply_destination_rule(dr)

    def test_apply_peer_authentication(self):
        pa = PeerAuthentication("default", mTLSMode.STRICT)
        self.manager.apply_peer_authentication(pa)
        assert self.manager.total_policies == 1

    def test_apply_duplicate_peer_authentication_raises(self):
        pa = PeerAuthentication("default", mTLSMode.STRICT)
        self.manager.apply_peer_authentication(pa)
        with pytest.raises(ValueError, match="already exists"):
            self.manager.apply_peer_authentication(pa)

    def test_apply_pa_different_namespace_ok(self):
        pa1 = PeerAuthentication("default", mTLSMode.STRICT)
        pa2 = PeerAuthentication("kube-system", mTLSMode.STRICT)
        self.manager.apply_peer_authentication(pa1)
        self.manager.apply_peer_authentication(pa2)
        assert self.manager.total_policies == 2

    def test_enforce_mtls_creates_strict_pa(self):
        pa = self.manager.enforce_mtls("production")
        assert pa.mtls_mode == mTLSMode.STRICT
        assert pa.namespace == "production"
        assert pa.is_mesh_wide is True

    def test_enforce_mtls_duplicate_raises(self):
        self.manager.enforce_mtls("production")
        with pytest.raises(ValueError, match="already exists"):
            self.manager.enforce_mtls("production")

    def test_total_policies_combined(self):
        self.manager.apply_virtual_service(VirtualService("vs1", "svc1.ns"))
        self.manager.apply_destination_rule(DestinationRule("dr1", "svc1.ns", TrafficPolicy.RANDOM))
        self.manager.apply_peer_authentication(PeerAuthentication("default", mTLSMode.STRICT))
        assert self.manager.total_policies == 3

    def test_get_mesh_summary(self):
        self.manager.apply_virtual_service(VirtualService("vs1", "svc1.ns"))
        self.manager.enforce_mtls("production")
        summary = self.manager.get_mesh_summary()
        assert summary["virtual_service_count"] == 1
        assert summary["peer_authentication_count"] == 1
        assert "production" in summary["strict_mtls_namespaces"]
