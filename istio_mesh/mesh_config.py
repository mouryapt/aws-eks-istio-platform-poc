"""
Istio Service Mesh Configuration — manages VirtualService, DestinationRule, and PeerAuthentication.

Demonstrates Istio service mesh patterns:
- Traffic management via VirtualService routing with weighted load balancing
- Connection pool and traffic policy via DestinationRule
- Mutual TLS (mTLS) enforcement via PeerAuthentication (STRICT / PERMISSIVE / DISABLED)
- Mesh-wide vs namespace-scoped vs workload-scoped policies
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple


class TrafficPolicy(Enum):
    ROUND_ROBIN = "ROUND_ROBIN"
    LEAST_CONN = "LEAST_CONN"
    RANDOM = "RANDOM"
    PASSTHROUGH = "PASSTHROUGH"


class mTLSMode(Enum):
    STRICT = "STRICT"
    PERMISSIVE = "PERMISSIVE"
    DISABLED = "DISABLED"


@dataclass
class VirtualService:
    name: str
    host: str
    routes: List[Dict] = field(default_factory=list)
    timeout_seconds: int = 30

    def __post_init__(self):
        if not self.name:
            raise ValueError("VirtualService name cannot be empty")
        if not self.host:
            raise ValueError("VirtualService host cannot be empty")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be greater than 0")

    def add_route(self, destination: str, weight: int) -> None:
        if weight < 0:
            raise ValueError("Route weight cannot be negative")
        if weight > 100:
            raise ValueError("Route weight cannot exceed 100")
        self.routes.append({"destination": destination, "weight": weight})

    @property
    def total_weight(self) -> int:
        return sum(r.get("weight", 0) for r in self.routes)

    @property
    def is_valid(self) -> bool:
        return self.total_weight == 100 or len(self.routes) == 0


@dataclass
class DestinationRule:
    name: str
    host: str
    traffic_policy: TrafficPolicy
    connection_pool_size: int = 100

    def __post_init__(self):
        if not self.name:
            raise ValueError("DestinationRule name cannot be empty")
        if not self.host:
            raise ValueError("DestinationRule host cannot be empty")
        if self.connection_pool_size <= 0:
            raise ValueError("connection_pool_size must be greater than 0")


@dataclass
class PeerAuthentication:
    namespace: str
    mtls_mode: mTLSMode
    selector: str = ""

    def __post_init__(self):
        if not self.namespace:
            raise ValueError("PeerAuthentication namespace cannot be empty")

    @property
    def is_mesh_wide(self) -> bool:
        return self.selector == ""


class IstioMeshManager:
    """Manages Istio mesh configuration resources."""

    def __init__(self):
        self._virtual_services: Dict[str, VirtualService] = {}
        self._destination_rules: Dict[str, DestinationRule] = {}
        self._peer_authentications: Dict[Tuple[str, str], PeerAuthentication] = {}

    def apply_virtual_service(self, vs: VirtualService) -> None:
        if vs.name in self._virtual_services:
            raise ValueError(f"VirtualService '{vs.name}' already exists")
        self._virtual_services[vs.name] = vs

    def apply_destination_rule(self, dr: DestinationRule) -> None:
        if dr.name in self._destination_rules:
            raise ValueError(f"DestinationRule '{dr.name}' already exists")
        self._destination_rules[dr.name] = dr

    def apply_peer_authentication(self, pa: PeerAuthentication) -> None:
        key = (pa.namespace, pa.selector)
        if key in self._peer_authentications:
            raise ValueError(
                f"PeerAuthentication for namespace='{pa.namespace}' selector='{pa.selector}' already exists"
            )
        self._peer_authentications[key] = pa

    def get_virtual_service(self, name: str) -> Optional[VirtualService]:
        return self._virtual_services.get(name)

    def enforce_mtls(self, namespace: str) -> PeerAuthentication:
        pa = PeerAuthentication(namespace=namespace, mtls_mode=mTLSMode.STRICT)
        self.apply_peer_authentication(pa)
        return pa

    def get_mesh_summary(self) -> Dict:
        return {
            "virtual_service_count": len(self._virtual_services),
            "destination_rule_count": len(self._destination_rules),
            "peer_authentication_count": len(self._peer_authentications),
            "total_policies": self.total_policies,
            "strict_mtls_namespaces": [
                pa.namespace
                for pa in self._peer_authentications.values()
                if pa.mtls_mode == mTLSMode.STRICT
            ],
        }

    @property
    def total_policies(self) -> int:
        return (
            len(self._virtual_services)
            + len(self._destination_rules)
            + len(self._peer_authentications)
        )
