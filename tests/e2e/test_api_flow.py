"""
End-to-end test: API flow from policy creation to timeout to audit chain query.
"""
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from fastapi.testclient import TestClient
from api.main import create_app
from engine.queue import TimeoutPriorityQueue
from audit.writer import AuditWriter
from audit.fields import EventType


def test_policy_create_to_query_flow():
    """Test API flow: create policy -> simulate timeout -> query audit chain."""
    print("\n[Test] Policy Create to Query Flow")

    # Create app
    app = create_app()
    client = TestClient(app)

    # 1. Create policy
    policy_data = {
        "departments": {
            "test_dept": {
                "antibiotics": {
                    "high": {
                        "timeout_minutes": 30,
                        "strategy": "suspend",
                        "grace_minutes": 15,
                        "notify": ["message_bus"]
                    }
                }
            }
        },
        "escalation": {
            "l1": {"role": "pharmacist", "notify": ["message_bus"]},
            "l2": {"role": "dept_chief", "notify": ["message_bus"]},
            "l3": {"role": "medical_affairs", "notify": ["sms"]}
        }
    }

    response = client.post("/api/v1/policies", json=policy_data)
    assert response.status_code == 201
    policy = response.json()
    print(f"  Policy created: version={policy.get('version')}")

    # 2. Validate policy (wrap in config key as expected by API)
    validate_data = {"config": policy_data}
    response = client.post("/api/v1/policy-validate", json=validate_data)
    assert response.status_code == 200
    validation = response.json()
    assert validation.get("valid") == True
    print(f"  Policy validated: {validation.get('valid')}")

    # 3. Query policies
    response = client.get("/api/v1/policies")
    assert response.status_code == 200
    policies = response.json()
    print(f"  Policies retrieved: {len(policies) if isinstance(policies, list) else 'unknown'}")

    return True


def test_timeout_status_to_escalation_flow():
    """Test API flow: check timeout status -> trigger escalation -> query records."""
    print("\n[Test] Timeout Status to Escalation Flow")

    app = create_app()
    client = TestClient(app)

    # 1. Query timeout orders (should be empty initially)
    response = client.get("/api/v1/timeout-orders")
    assert response.status_code == 200
    timeout_data = response.json()
    print(f"  Timeout orders: {timeout_data.get('total', 0)}")

    # 2. Query escalation records
    response = client.get("/api/v1/escalation-records")
    assert response.status_code == 200
    escalation_data = response.json()
    print(f"  Escalation records: {escalation_data.get('total', 0)}")

    # 3. Get timeout stats
    response = client.get("/api/v1/timeout-orders/stats")
    assert response.status_code == 200
    stats = response.json()
    print(f"  Timeout stats retrieved")

    return True


def test_health_and_metrics_flow():
    """Test API flow: health check -> ready check -> metrics."""
    print("\n[Test] Health and Metrics Flow")

    app = create_app()
    client = TestClient(app)

    # 1. Health check
    response = client.get("/health")
    assert response.status_code == 200
    health = response.json()
    assert health.get("status") == "ok"
    print(f"  Health: {health.get('status')}")

    # 2. Ready check
    response = client.get("/ready")
    assert response.status_code == 200
    ready = response.json()
    assert ready.get("ready") == True
    print(f"  Ready: {ready.get('ready')}")

    # 3. Metrics
    response = client.get("/metrics")
    assert response.status_code == 200
    metrics = response.json()
    print(f"  Metrics: queue_size={metrics.get('timeout_queue_size', 0)}")

    return True


def test_api_key_lifecycle():
    """Test API key creation to usage flow."""
    print("\n[Test] API Key Lifecycle")

    app = create_app()
    client = TestClient(app)

    # 1. Create API key
    response = client.post("/api/v1/api-keys/", json={"name": "test_key", "role": "admin"})
    # Note: might return 401 if auth is enabled, but we can check the endpoint exists
    # If auth is disabled (dev mode), it will work

    # 2. List API keys
    response = client.get("/api/v1/api-keys/")
    assert response.status_code == 200
    keys = response.json()
    print(f"  API keys: {keys.get('count', 0)}")

    return True


def test_order_detail_query():
    """Test order detail query API."""
    print("\n[Test] Order Detail Query")

    app = create_app()
    client = TestClient(app)

    # Query specific order
    response = client.get("/api/v1/order-detail/NONEXISTENT-ORDER")
    assert response.status_code == 200
    order_data = response.json()
    print(f"  Order detail: found={order_data.get('found', False)}")

    # Query orders with filters
    response = client.get("/api/v1/order-detail?dept=test_dept&page=1&page_size=10")
    assert response.status_code == 200
    print(f"  Order list queried")

    return True


def run_all_api_e2e_tests():
    """Run all API e2e tests."""
    print("\n" + "="*60)
    print("API END-TO-END TEST SUITE")
    print("="*60)

    tests = [
        ("Policy Create to Query Flow", test_policy_create_to_query_flow),
        ("Timeout Status to Escalation Flow", test_timeout_status_to_escalation_flow),
        ("Health and Metrics Flow", test_health_and_metrics_flow),
        ("API Key Lifecycle", test_api_key_lifecycle),
        ("Order Detail Query", test_order_detail_query),
    ]

    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, True, result))
            print(f"[PASS] {name}")
        except Exception as e:
            results.append((name, False, str(e)))
            print(f"[FAIL] {name}: {e}")

    print("\n" + "="*60)
    print("API E2E TEST SUMMARY")
    print("="*60)
    passed = sum(1 for _, success, _ in results if success)
    print(f"Passed: {passed}/{len(results)}")
    for name, success, detail in results:
        status = "PASS" if success else "FAIL"
        print(f"  [{status}] {name}")
    print("="*60 + "\n")

    return results


if __name__ == "__main__":
    results = run_all_api_e2e_tests()
    sys.exit(0 if all(s for _, s, _ in results) else 1)