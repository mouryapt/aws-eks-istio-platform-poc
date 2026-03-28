"""Tests for secrets_manager/secrets_store.py"""

import pytest
from secrets_manager.secrets_store import (
    Secret,
    SecretRotationPolicy,
    SecretStatus,
    SecretsStore,
)


# ---------------------------------------------------------------------------
# Secret tests
# ---------------------------------------------------------------------------

class TestSecret:
    def test_create_valid_secret(self):
        s = Secret("db-password", "production")
        assert s.name == "db-password"
        assert s.namespace == "production"
        assert s.status == SecretStatus.ACTIVE
        assert s.version == 1

    def test_empty_name_raises(self):
        with pytest.raises(ValueError, match="name cannot be empty"):
            Secret("", "production")

    def test_empty_namespace_raises(self):
        with pytest.raises(ValueError, match="namespace cannot be empty"):
            Secret("db-password", "")

    def test_default_rotation_policy_manual(self):
        s = Secret("db-password", "production")
        assert s.rotation_policy == SecretRotationPolicy.MANUAL

    def test_rotate_increments_version(self):
        s = Secret("db-password", "production")
        s.rotate()
        assert s.version == 2

    def test_rotate_sets_rotated_status(self):
        s = Secret("db-password", "production")
        s.rotate()
        assert s.status == SecretStatus.ROTATED

    def test_rotate_multiple_times(self):
        s = Secret("db-password", "production")
        s.rotate()
        s.rotate()
        s.rotate()
        assert s.version == 4

    def test_needs_rotation_false_initially(self):
        s = Secret("db-password", "production")
        assert s.needs_rotation is False

    def test_needs_rotation_true_when_pending(self):
        s = Secret("db-password", "production", status=SecretStatus.PENDING_ROTATION)
        assert s.needs_rotation is True

    def test_secret_with_arn(self):
        s = Secret("db-password", "production", secret_arn="arn:aws:secretsmanager:eu-west-2:123:secret/db")
        assert s.secret_arn == "arn:aws:secretsmanager:eu-west-2:123:secret/db"

    def test_weekly_rotation_policy(self):
        s = Secret("api-key", "staging", rotation_policy=SecretRotationPolicy.WEEKLY)
        assert s.rotation_policy == SecretRotationPolicy.WEEKLY


# ---------------------------------------------------------------------------
# SecretsStore tests
# ---------------------------------------------------------------------------

class TestSecretsStore:
    def setup_method(self):
        self.store = SecretsStore()

    def _make_secret(self, name="db-password", namespace="production"):
        return Secret(name, namespace)

    def test_register_secret(self):
        s = self._make_secret()
        self.store.register_secret(s)
        found = self.store.get_secret("db-password", "production")
        assert found is not None

    def test_register_duplicate_raises(self):
        s1 = self._make_secret()
        s2 = self._make_secret()
        self.store.register_secret(s1)
        with pytest.raises(ValueError, match="already exists"):
            self.store.register_secret(s2)

    def test_register_same_name_different_namespace_ok(self):
        s1 = Secret("db-password", "production")
        s2 = Secret("db-password", "staging")
        self.store.register_secret(s1)
        self.store.register_secret(s2)
        assert self.store.get_secret("db-password", "production") is not None
        assert self.store.get_secret("db-password", "staging") is not None

    def test_get_secret_not_found(self):
        assert self.store.get_secret("unknown", "default") is None

    def test_rotate_secret(self):
        s = self._make_secret()
        self.store.register_secret(s)
        rotated = self.store.rotate_secret("db-password", "production")
        assert rotated.version == 2
        assert rotated.status == SecretStatus.ROTATED

    def test_rotate_nonexistent_raises(self):
        with pytest.raises(ValueError, match="not found"):
            self.store.rotate_secret("unknown", "production")

    def test_rotate_deleted_secret_raises(self):
        s = self._make_secret()
        self.store.register_secret(s)
        self.store.delete_secret("db-password", "production")
        with pytest.raises(ValueError, match="Cannot rotate deleted"):
            self.store.rotate_secret("db-password", "production")

    def test_delete_secret(self):
        s = self._make_secret()
        self.store.register_secret(s)
        self.store.delete_secret("db-password", "production")
        found = self.store.get_secret("db-password", "production")
        assert found.status == SecretStatus.DELETED

    def test_delete_nonexistent_raises(self):
        with pytest.raises(ValueError, match="not found"):
            self.store.delete_secret("unknown", "production")

    def test_get_secrets_by_namespace(self):
        self.store.register_secret(Secret("db-pass", "production"))
        self.store.register_secret(Secret("api-key", "production"))
        self.store.register_secret(Secret("db-pass", "staging"))
        prod_secrets = self.store.get_secrets_by_namespace("production")
        assert len(prod_secrets) == 2

    def test_get_secrets_by_namespace_empty(self):
        assert self.store.get_secrets_by_namespace("nonexistent") == []

    def test_set_rotation_pending(self):
        s = self._make_secret()
        self.store.register_secret(s)
        self.store.set_rotation_pending("db-password", "production")
        found = self.store.get_secret("db-password", "production")
        assert found.status == SecretStatus.PENDING_ROTATION
        assert found.needs_rotation is True

    def test_set_rotation_pending_nonexistent_raises(self):
        with pytest.raises(ValueError, match="not found"):
            self.store.set_rotation_pending("unknown", "production")

    def test_pending_rotation_count_zero(self):
        assert self.store.pending_rotation_count == 0

    def test_pending_rotation_count(self):
        s1 = Secret("s1", "ns")
        s2 = Secret("s2", "ns")
        s3 = Secret("s3", "ns")
        self.store.register_secret(s1)
        self.store.register_secret(s2)
        self.store.register_secret(s3)
        self.store.set_rotation_pending("s1", "ns")
        self.store.set_rotation_pending("s2", "ns")
        assert self.store.pending_rotation_count == 2

    def test_pending_rotation_count_after_rotation(self):
        s = Secret("s1", "ns")
        self.store.register_secret(s)
        self.store.set_rotation_pending("s1", "ns")
        assert self.store.pending_rotation_count == 1
        self.store.rotate_secret("s1", "ns")
        # After rotation, status is ROTATED not PENDING_ROTATION
        assert self.store.pending_rotation_count == 0
