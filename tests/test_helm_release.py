"""Tests for helm_manager/helm_release.py"""

import pytest
from helm_manager.helm_release import (
    HelmChartValidator,
    HelmRelease,
    HelmReleaseManager,
    HelmReleaseStatus,
)


# ---------------------------------------------------------------------------
# HelmRelease tests
# ---------------------------------------------------------------------------

class TestHelmRelease:
    def test_create_valid_release(self):
        r = HelmRelease("nginx", "stable/nginx", "default", "1.2.3")
        assert r.name == "nginx"
        assert r.chart == "stable/nginx"
        assert r.namespace == "default"
        assert r.version == "1.2.3"
        assert r.status == HelmReleaseStatus.PENDING

    def test_release_default_values_empty_dict(self):
        r = HelmRelease("nginx", "stable/nginx", "default", "1.2.3")
        assert r.values == {}

    def test_empty_name_raises(self):
        with pytest.raises(ValueError, match="name cannot be empty"):
            HelmRelease("", "stable/nginx", "default", "1.2.3")

    def test_empty_chart_raises(self):
        with pytest.raises(ValueError, match="chart cannot be empty"):
            HelmRelease("nginx", "", "default", "1.2.3")

    def test_empty_namespace_raises(self):
        with pytest.raises(ValueError, match="namespace cannot be empty"):
            HelmRelease("nginx", "stable/nginx", "", "1.2.3")

    def test_invalid_version_raises(self):
        with pytest.raises(ValueError, match="Invalid chart version"):
            HelmRelease("nginx", "stable/nginx", "default", "1.2")

    def test_version_with_prefix_raises(self):
        with pytest.raises(ValueError, match="Invalid chart version"):
            HelmRelease("nginx", "stable/nginx", "default", "v1.2.3")

    def test_is_deployed_false_initially(self):
        r = HelmRelease("nginx", "stable/nginx", "default", "1.2.3")
        assert r.is_deployed is False

    def test_upgrade_changes_version_and_values(self):
        r = HelmRelease("nginx", "stable/nginx", "default", "1.2.3")
        r.upgrade("1.3.0", {"replicaCount": 3})
        assert r.version == "1.3.0"
        assert r.values == {"replicaCount": 3}
        assert r.status == HelmReleaseStatus.DEPLOYED

    def test_upgrade_sets_deployed(self):
        r = HelmRelease("nginx", "stable/nginx", "default", "1.2.3")
        r.upgrade("2.0.0", {})
        assert r.is_deployed is True

    def test_upgrade_invalid_version_raises(self):
        r = HelmRelease("nginx", "stable/nginx", "default", "1.2.3")
        with pytest.raises(ValueError, match="Invalid chart version"):
            r.upgrade("bad-version", {})

    def test_none_values_normalized_to_dict(self):
        r = HelmRelease("nginx", "stable/nginx", "default", "1.2.3", values=None)
        assert r.values == {}


# ---------------------------------------------------------------------------
# HelmChartValidator tests
# ---------------------------------------------------------------------------

class TestHelmChartValidator:
    def setup_method(self):
        self.validator = HelmChartValidator()

    def test_valid_chart_name(self):
        self.validator.validate_chart_name("my-chart-name")  # no exception

    def test_valid_chart_name_alphanumeric(self):
        self.validator.validate_chart_name("nginx123")  # no exception

    def test_chart_name_with_spaces_raises(self):
        with pytest.raises(ValueError, match="invalid characters"):
            self.validator.validate_chart_name("my chart")

    def test_chart_name_with_underscore_raises(self):
        with pytest.raises(ValueError, match="invalid characters"):
            self.validator.validate_chart_name("my_chart")

    def test_empty_chart_name_raises(self):
        with pytest.raises(ValueError, match="cannot be empty"):
            self.validator.validate_chart_name("")

    def test_valid_values_dict(self):
        self.validator.validate_values({"replicaCount": 2})  # no exception

    def test_none_values_raises(self):
        with pytest.raises(ValueError, match="cannot be None"):
            self.validator.validate_values(None)

    def test_empty_values_dict_ok(self):
        self.validator.validate_values({})  # no exception

    def test_valid_version(self):
        self.validator.validate_version("1.2.3")  # no exception

    def test_invalid_version_two_parts_raises(self):
        with pytest.raises(ValueError, match="Invalid chart version"):
            self.validator.validate_version("1.2")

    def test_invalid_version_with_letter_raises(self):
        with pytest.raises(ValueError, match="Invalid chart version"):
            self.validator.validate_version("v1.2.3")


# ---------------------------------------------------------------------------
# HelmReleaseManager tests
# ---------------------------------------------------------------------------

class TestHelmReleaseManager:
    def setup_method(self):
        self.manager = HelmReleaseManager()

    def _make_release(self, name="nginx", namespace="default", version="1.0.0"):
        return HelmRelease(name, "stable/nginx", namespace, version)

    def test_install_release(self):
        r = self._make_release()
        self.manager.install(r)
        assert r.is_deployed is True
        assert self.manager.total_releases == 1

    def test_install_duplicate_raises(self):
        r1 = self._make_release()
        r2 = self._make_release()
        self.manager.install(r1)
        with pytest.raises(ValueError, match="already exists"):
            self.manager.install(r2)

    def test_install_same_name_different_namespace_ok(self):
        r1 = self._make_release(namespace="default")
        r2 = self._make_release(namespace="staging")
        self.manager.install(r1)
        self.manager.install(r2)
        assert self.manager.total_releases == 2

    def test_uninstall_release(self):
        r = self._make_release()
        self.manager.install(r)
        self.manager.uninstall("nginx", "default")
        assert r.status == HelmReleaseStatus.UNINSTALLING

    def test_uninstall_nonexistent_raises(self):
        with pytest.raises(ValueError, match="not found"):
            self.manager.uninstall("nginx", "default")

    def test_upgrade_release(self):
        r = self._make_release()
        self.manager.install(r)
        self.manager.upgrade("nginx", "default", "2.0.0", {"replicaCount": 3})
        upgraded = self.manager.get_release("nginx", "default")
        assert upgraded.version == "2.0.0"
        assert upgraded.values == {"replicaCount": 3}

    def test_upgrade_nonexistent_raises(self):
        with pytest.raises(ValueError, match="not found"):
            self.manager.upgrade("nginx", "default", "2.0.0", {})

    def test_get_release_found(self):
        r = self._make_release()
        self.manager.install(r)
        found = self.manager.get_release("nginx", "default")
        assert found is not None
        assert found.name == "nginx"

    def test_get_release_not_found(self):
        assert self.manager.get_release("unknown", "default") is None

    def test_list_releases_by_namespace(self):
        self.manager.install(self._make_release(name="nginx", namespace="prod"))
        self.manager.install(self._make_release(name="redis", namespace="prod"))
        self.manager.install(self._make_release(name="nginx", namespace="staging"))
        prod_releases = self.manager.list_releases("prod")
        assert len(prod_releases) == 2

    def test_list_releases_empty_namespace(self):
        assert self.manager.list_releases("nonexistent") == []

    def test_total_releases_zero(self):
        assert self.manager.total_releases == 0

    def test_total_releases_cross_namespace(self):
        self.manager.install(self._make_release(name="nginx", namespace="dev"))
        self.manager.install(self._make_release(name="nginx", namespace="prod"))
        assert self.manager.total_releases == 2
