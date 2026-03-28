"""Tests for gitops/reconciler.py"""

import pytest
from gitops.reconciler import (
    DriftType,
    GitOpsApplication,
    GitOpsReconciler,
    ResourceDrift,
    SyncStatus,
)


# ---------------------------------------------------------------------------
# ResourceDrift tests
# ---------------------------------------------------------------------------

class TestResourceDrift:
    def test_create_drift(self):
        d = ResourceDrift("deployment/nginx", "Deployment", DriftType.MODIFIED)
        assert d.resource_name == "deployment/nginx"
        assert d.drift_type == DriftType.MODIFIED
        assert d.details == ""

    def test_drift_with_details(self):
        d = ResourceDrift("deployment/nginx", "Deployment", DriftType.ADDED, "Image tag changed")
        assert d.details == "Image tag changed"

    def test_drift_type_none(self):
        d = ResourceDrift("deployment/nginx", "Deployment", DriftType.NONE)
        assert d.drift_type == DriftType.NONE


# ---------------------------------------------------------------------------
# GitOpsApplication tests
# ---------------------------------------------------------------------------

class TestGitOpsApplication:
    def test_create_valid_application(self):
        app = GitOpsApplication(
            "my-app", "https://github.com/org/repo", "main", "production"
        )
        assert app.name == "my-app"
        assert app.sync_status == SyncStatus.UNKNOWN

    def test_empty_name_raises(self):
        with pytest.raises(ValueError, match="name cannot be empty"):
            GitOpsApplication("", "https://github.com/org/repo", "main", "production")

    def test_empty_repo_url_raises(self):
        with pytest.raises(ValueError, match="repo_url cannot be empty"):
            GitOpsApplication("app", "", "main", "production")

    def test_empty_target_revision_raises(self):
        with pytest.raises(ValueError, match="target_revision cannot be empty"):
            GitOpsApplication("app", "https://github.com/org/repo", "", "production")

    def test_add_drift(self):
        app = GitOpsApplication("app", "https://github.com/org/repo", "main", "production")
        d = ResourceDrift("deploy/nginx", "Deployment", DriftType.MODIFIED)
        app.add_drift(d)
        assert app.drift_count == 1

    def test_clear_drifts(self):
        app = GitOpsApplication("app", "https://github.com/org/repo", "main", "production")
        app.add_drift(ResourceDrift("deploy/nginx", "Deployment", DriftType.MODIFIED))
        app.clear_drifts()
        assert app.drift_count == 0
        assert app.sync_status == SyncStatus.SYNCED

    def test_has_drift_false_when_empty(self):
        app = GitOpsApplication("app", "https://github.com/org/repo", "main", "production")
        assert app.has_drift is False

    def test_has_drift_true_when_modified(self):
        app = GitOpsApplication("app", "https://github.com/org/repo", "main", "production")
        app.add_drift(ResourceDrift("deploy/nginx", "Deployment", DriftType.MODIFIED))
        assert app.has_drift is True

    def test_has_drift_false_with_none_type(self):
        app = GitOpsApplication("app", "https://github.com/org/repo", "main", "production")
        app.add_drift(ResourceDrift("deploy/nginx", "Deployment", DriftType.NONE))
        assert app.has_drift is False

    def test_drift_count(self):
        app = GitOpsApplication("app", "https://github.com/org/repo", "main", "production")
        app.add_drift(ResourceDrift("r1", "Deployment", DriftType.ADDED))
        app.add_drift(ResourceDrift("r2", "Service", DriftType.REMOVED))
        assert app.drift_count == 2


# ---------------------------------------------------------------------------
# GitOpsReconciler tests
# ---------------------------------------------------------------------------

class TestGitOpsReconciler:
    def setup_method(self):
        self.reconciler = GitOpsReconciler()

    def _make_app(self, name="my-app", namespace="production"):
        return GitOpsApplication(
            name, "https://github.com/org/repo", "main", namespace
        )

    def test_register_application(self):
        app = self._make_app()
        self.reconciler.register_application(app)
        assert self.reconciler.get_application("my-app") is not None

    def test_register_duplicate_raises(self):
        app = self._make_app()
        self.reconciler.register_application(app)
        with pytest.raises(ValueError, match="already registered"):
            self.reconciler.register_application(self._make_app())

    def test_get_application_not_found(self):
        assert self.reconciler.get_application("nonexistent") is None

    def test_detect_drift_no_drift(self):
        app = self._make_app()
        self.reconciler.register_application(app)
        drifts = self.reconciler.detect_drift(
            "my-app",
            ["deployment/nginx", "service/nginx"],
            ["deployment/nginx", "service/nginx"],
        )
        assert len(drifts) == 0
        assert app.sync_status == SyncStatus.SYNCED

    def test_detect_drift_removed_resource(self):
        app = self._make_app()
        self.reconciler.register_application(app)
        drifts = self.reconciler.detect_drift(
            "my-app",
            ["deployment/nginx", "service/nginx"],
            ["deployment/nginx"],
        )
        removed = [d for d in drifts if d.drift_type == DriftType.REMOVED]
        assert len(removed) == 1
        assert removed[0].resource_name == "service/nginx"

    def test_detect_drift_added_resource(self):
        app = self._make_app()
        self.reconciler.register_application(app)
        drifts = self.reconciler.detect_drift(
            "my-app",
            ["deployment/nginx"],
            ["deployment/nginx", "service/nginx"],
        )
        added = [d for d in drifts if d.drift_type == DriftType.ADDED]
        assert len(added) == 1
        assert added[0].resource_name == "service/nginx"

    def test_detect_drift_sets_out_of_sync(self):
        app = self._make_app()
        self.reconciler.register_application(app)
        self.reconciler.detect_drift(
            "my-app",
            ["deployment/nginx"],
            ["deployment/redis"],
        )
        assert app.sync_status == SyncStatus.OUT_OF_SYNC

    def test_detect_drift_nonexistent_app_raises(self):
        with pytest.raises(ValueError, match="not found"):
            self.reconciler.detect_drift("nonexistent", [], [])

    def test_detect_drift_both_added_and_removed(self):
        app = self._make_app()
        self.reconciler.register_application(app)
        drifts = self.reconciler.detect_drift(
            "my-app",
            ["deployment/nginx", "service/nginx"],
            ["deployment/nginx", "configmap/extra"],
        )
        assert len(drifts) == 2
        drift_types = {d.drift_type for d in drifts}
        assert DriftType.ADDED in drift_types
        assert DriftType.REMOVED in drift_types

    def test_reconcile_clears_drifts(self):
        app = self._make_app()
        self.reconciler.register_application(app)
        self.reconciler.detect_drift("my-app", ["r1"], ["r1", "r2"])
        assert app.sync_status == SyncStatus.OUT_OF_SYNC
        self.reconciler.reconcile("my-app")
        assert app.drift_count == 0
        assert app.sync_status == SyncStatus.SYNCED

    def test_reconcile_nonexistent_raises(self):
        with pytest.raises(ValueError, match="not found"):
            self.reconciler.reconcile("nonexistent")

    def test_out_of_sync_count_zero(self):
        assert self.reconciler.out_of_sync_count == 0

    def test_out_of_sync_count(self):
        app1 = self._make_app("app1")
        app2 = self._make_app("app2")
        app3 = self._make_app("app3")
        self.reconciler.register_application(app1)
        self.reconciler.register_application(app2)
        self.reconciler.register_application(app3)
        self.reconciler.detect_drift("app1", ["r1"], ["r2"])  # out-of-sync
        self.reconciler.detect_drift("app2", ["r1"], ["r1"])  # synced
        self.reconciler.detect_drift("app3", ["r1"], ["r1", "r2"])  # out-of-sync
        assert self.reconciler.out_of_sync_count == 2

    def test_get_sync_report(self):
        app = self._make_app()
        self.reconciler.register_application(app)
        report = self.reconciler.get_sync_report()
        assert "my-app" in report
        assert report["my-app"]["sync_status"] == "UNKNOWN"
        assert report["my-app"]["namespace"] == "production"

    def test_get_sync_report_after_drift_detection(self):
        app = self._make_app()
        self.reconciler.register_application(app)
        self.reconciler.detect_drift("my-app", ["r1"], ["r2"])
        report = self.reconciler.get_sync_report()
        assert report["my-app"]["sync_status"] == "OUT_OF_SYNC"
        assert report["my-app"]["drift_count"] >= 1

    def test_detect_drift_empty_both(self):
        app = self._make_app()
        self.reconciler.register_application(app)
        drifts = self.reconciler.detect_drift("my-app", [], [])
        assert len(drifts) == 0
        assert app.sync_status == SyncStatus.SYNCED
