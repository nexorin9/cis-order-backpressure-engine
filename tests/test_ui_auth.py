"""Tests for UI role-based access control."""
import pytest
from fastapi.testclient import TestClient

from src.ui.main import app
from src.ui.auth import (
    ROLE_INFO_TECH,
    ROLE_MEDICAL_AFFAIRS,
    ROLE_PHARMACIST,
)


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def info_tech_headers():
    """Headers for info tech user."""
    return {"X-User-Role": ROLE_INFO_TECH}


@pytest.fixture
def medical_affairs_headers():
    """Headers for medical affairs user."""
    return {"X-User-Role": ROLE_MEDICAL_AFFAIRS}


@pytest.fixture
def pharmacist_headers():
    """Headers for pharmacist user."""
    return {"X-User-Role": ROLE_PHARMACIST}


class TestPolicyEditPage:
    """Tests for policy edit page access control."""

    def test_info_tech_can_access_edit(self, client, info_tech_headers):
        """Info tech role should access edit page."""
        response = client.get("/ui/policies/edit", headers=info_tech_headers)
        assert response.status_code == 200
        assert "编辑策略" in response.text

    def test_medical_affairs_cannot_access_edit(self, client, medical_affairs_headers):
        """Medical affairs role should see no-access notice on edit page."""
        response = client.get("/ui/policies/edit", headers=medical_affairs_headers)
        assert response.status_code == 200
        assert "无权限" in response.text or "信息科" in response.text

    def test_pharmacist_cannot_access_edit(self, client, pharmacist_headers):
        """Pharmacist role should see no-access notice on edit page."""
        response = client.get("/ui/policies/edit", headers=pharmacist_headers)
        assert response.status_code == 200
        assert "无权限" in response.text or "信息科" in response.text


class TestPolicyViewPage:
    """Tests for policy view page access control."""

    def test_info_tech_can_access_view(self, client, info_tech_headers):
        """Info tech role should access view page."""
        response = client.get("/ui/policies/view", headers=info_tech_headers)
        assert response.status_code == 200
        assert "策略查看" in response.text

    def test_medical_affairs_can_access_view(self, client, medical_affairs_headers):
        """Medical affairs role should access view page."""
        response = client.get("/ui/policies/view", headers=medical_affairs_headers)
        assert response.status_code == 200
        assert "策略查看" in response.text

    def test_pharmacist_cannot_access_view(self, client, pharmacist_headers):
        """Pharmacist role should see no-access notice on view page."""
        response = client.get("/ui/policies/view", headers=pharmacist_headers)
        assert response.status_code == 200
        # Should show access denied - either via redirect content or error page
        assert "权限" in response.text or "无权限" in response.text or "无权" in response.text


class TestPoliciesRedirect:
    """Tests for policies redirect based on role."""

    def test_info_tech_sees_edit_link(self, client, info_tech_headers):
        """Info tech should see edit link on policies page."""
        response = client.get("/ui/policies", headers=info_tech_headers)
        assert response.status_code == 200
        # Should show edit button for info tech
        assert "编辑" in response.text

    def test_medical_affairs_sees_view_only(self, client, medical_affairs_headers):
        """Medical affairs should see view-only content on policies page."""
        response = client.get("/ui/policies", headers=medical_affairs_headers)
        assert response.status_code == 200
        # Should show role notice for medical affairs
        assert "医务部" in response.text or "策略查看" in response.text


class TestRoleErrorPage:
    """Tests for role error page."""

    def test_unauthenticated_shows_access_denied(self, client):
        """Unauthenticated user should see access denied content."""
        response = client.get("/ui/policies/edit")
        assert response.status_code == 200
        # Should show permission denied content
        assert "权限" in response.text or "无权" in response.text or "错误" in response.text or "error" in response.text.lower()