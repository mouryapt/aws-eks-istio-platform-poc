"""
Secrets Store — manages AWS Secrets Manager integration with Kubernetes CSI driver.

Demonstrates secrets management patterns:
- Secret registration with namespace scoping
- Rotation lifecycle (PENDING_ROTATION → ROTATED) with version tracking
- Rotation policy management (MANUAL / DAILY / WEEKLY / MONTHLY)
- Soft delete with status tracking
- Kubernetes Secrets Store CSI Driver integration patterns
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple


class SecretStatus(Enum):
    ACTIVE = "ACTIVE"
    PENDING_ROTATION = "PENDING_ROTATION"
    ROTATED = "ROTATED"
    DELETED = "DELETED"


class SecretRotationPolicy(Enum):
    MANUAL = "MANUAL"
    DAILY = "DAILY"
    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"


@dataclass
class Secret:
    name: str
    namespace: str
    secret_arn: str = ""
    status: SecretStatus = SecretStatus.ACTIVE
    rotation_policy: SecretRotationPolicy = SecretRotationPolicy.MANUAL
    version: int = 1

    def __post_init__(self):
        if not self.name:
            raise ValueError("Secret name cannot be empty")
        if not self.namespace:
            raise ValueError("Secret namespace cannot be empty")

    def rotate(self) -> None:
        self.version += 1
        self.status = SecretStatus.ROTATED

    @property
    def needs_rotation(self) -> bool:
        return self.status == SecretStatus.PENDING_ROTATION


class SecretsStore:
    """Manages secrets with lifecycle and rotation tracking."""

    def __init__(self):
        # Key: (name, namespace)
        self._secrets: Dict[Tuple[str, str], Secret] = {}

    def register_secret(self, secret: Secret) -> None:
        key = (secret.name, secret.namespace)
        if key in self._secrets:
            raise ValueError(
                f"Secret '{secret.name}' already exists in namespace '{secret.namespace}'"
            )
        self._secrets[key] = secret

    def get_secret(self, name: str, namespace: str) -> Optional[Secret]:
        return self._secrets.get((name, namespace))

    def rotate_secret(self, name: str, namespace: str) -> Secret:
        key = (name, namespace)
        secret = self._secrets.get(key)
        if secret is None:
            raise ValueError(
                f"Secret '{name}' not found in namespace '{namespace}'"
            )
        if secret.status == SecretStatus.DELETED:
            raise ValueError(
                f"Cannot rotate deleted secret '{name}' in namespace '{namespace}'"
            )
        secret.rotate()
        return secret

    def delete_secret(self, name: str, namespace: str) -> Secret:
        key = (name, namespace)
        secret = self._secrets.get(key)
        if secret is None:
            raise ValueError(
                f"Secret '{name}' not found in namespace '{namespace}'"
            )
        secret.status = SecretStatus.DELETED
        return secret

    def get_secrets_by_namespace(self, namespace: str) -> List[Secret]:
        return [s for (n, ns), s in self._secrets.items() if ns == namespace]

    def set_rotation_pending(self, name: str, namespace: str) -> Secret:
        key = (name, namespace)
        secret = self._secrets.get(key)
        if secret is None:
            raise ValueError(
                f"Secret '{name}' not found in namespace '{namespace}'"
            )
        secret.status = SecretStatus.PENDING_ROTATION
        return secret

    @property
    def pending_rotation_count(self) -> int:
        return sum(
            1 for s in self._secrets.values()
            if s.status == SecretStatus.PENDING_ROTATION
        )
