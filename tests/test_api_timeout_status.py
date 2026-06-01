"""Tests for timeout status and escalation records API."""
import os
import sys
from pathlib import Path

# Add project src to path before any imports
_project_root = Path(__file__).parent.parent
src_path = str(_project_root / "src")
if src_path not in sys.path:
    sys.path.insert(0, src_path)

# Clear cached modules that might conflict
for mod in list(sys.modules.keys()):
    if any(m in mod for m in ['src.', 'engine.', 'api.', 'audit.']):
        del sys.modules[mod]

import pytest
from starlette.testclient import TestClient

from api.main import app

client = TestClient(app)


class TestTimeoutStatusAPI:
    """Test timeout status query endpoints."""

    def test_get_timeout_orders_empty(self):
        """Test get timeout orders when queue is empty."""
        response = client.get("/api/v1/timeout-orders")
        assert response.status_code == 200
        data = response.json()
        assert "total" in data
        assert "items" in data
        assert "page" in data
        assert "page_size" in data

    def test_get_timeout_orders_pagination(self):
        """Test pagination parameters."""
        response = client.get("/api/v1/timeout-orders?page=1&page_size=10")
        assert response.status_code == 200
        data = response.json()
        assert data["page"] == 1
        assert data["page_size"] == 10

    def test_get_timeout_orders_filters(self):
        """Test filtering parameters."""
        response = client.get("/api/v1/timeout-orders?dept=icu&risk_level=high&action=suspend&escalated=true")
        assert response.status_code == 200

    def test_get_timeout_stats(self):
        """Test timeout statistics endpoint."""
        response = client.get("/api/v1/timeout-orders/stats")
        assert response.status_code == 200
        data = response.json()
        assert "total_pending" in data
        assert "by_dept" in data
        assert "by_risk_level" in data
        assert "escalated_count" in data


class TestEscalationRecordsAPI:
    """Test escalation records query endpoints."""

    def test_get_escalation_records_empty(self):
        """Test get escalation records when no escalations."""
        response = client.get("/api/v1/escalation-records")
        assert response.status_code == 200
        data = response.json()
        assert "total" in data
        assert "items" in data

    def test_get_escalation_records_filters(self):
        """Test filtering parameters."""
        response = client.get("/api/v1/escalation-records?order_id=ORD001&level=L2&status_filter=pending")
        assert response.status_code == 200

    def test_get_escalation_records_pagination(self):
        """Test pagination."""
        response = client.get("/api/v1/escalation-records?page=1&page_size=20")
        assert response.status_code == 200

    def test_get_escalation_stats(self):
        """Test escalation statistics endpoint."""
        response = client.get("/api/v1/escalation-records/stats")
        assert response.status_code == 200
        data = response.json()
        assert "total_escalations" in data
        assert "pending_count" in data
        assert "completed_count" in data

    def test_get_pending_escalations(self):
        """Test pending escalations convenience endpoint."""
        response = client.get("/api/v1/escalation-records/pending")
        assert response.status_code == 200


class TestOrderDetailAPI:
    """Test order detail query endpoints."""

    def test_get_order_detail_not_found(self):
        """Test get order detail for non-existent order."""
        response = client.get("/api/v1/order-detail/NONEXISTENT")
        assert response.status_code == 200  # Returns empty audit chain
        data = response.json()
        assert data["order_id"] == "NONEXISTENT"
        assert data["complete"] == False

    def test_list_orders_empty(self):
        """Test list orders when no orders."""
        response = client.get("/api/v1/order-detail?page=1&page_size=20")
        assert response.status_code == 200
        data = response.json()
        assert "total" in data
        assert "orders" in data

    def test_list_orders_filters(self):
        """Test filtering parameters."""
        response = client.get("/api/v1/order-detail?dept=icu&has_timeout=true&has_escalation=true")
        assert response.status_code == 200


if __name__ == "__main__":
    pytest.main([__file__, "-v"])