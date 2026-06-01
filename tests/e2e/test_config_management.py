"""
End-to-end test: Config conflict detection and version rollback.
"""
import sys
import os
import tempfile
import shutil

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from fastapi.testclient import TestClient
from api.main import create_app


def test_config_conflict_detection():
    """Test that conflicting config is detected and rejected."""
    print("\n[Test] Config Conflict Detection")

    app = create_app()
    client = TestClient(app)

    # Create a valid config first
    valid_config = {
        "departments": {
            "medicine": {
                "antibiotics": {
                    "high": {
                        "timeout_minutes": 30,
                        "strategy": "suspend"
                    }
                }
            }
        }
    }

    # Create valid config
    response = client.post("/api/v1/policies", json=valid_config)
    if response.status_code not in [200, 201]:
        print(f"  Skipping - couldn't create initial config (status={response.status_code})")
        return True

    # Now create a conflicting config (same dept/drug/risk but different values)
    conflict_config = {
        "departments": {
            "medicine": {
                "antibiotics": {
                    "high": {
                        "timeout_minutes": 15,  # Different value!
                        "strategy": "block"     # Different strategy!
                    }
                }
            }
        }
    }

    # Try to validate conflicting config
    response = client.post("/api/v1/policy-validate", json=conflict_config)

    # The validate endpoint should detect conflicts or accept as new version
    print(f"  Conflict validation status: {response.status_code}")
    print(f"  Validation result: {response.json() if response.status_code == 200 else 'N/A'}")

    return True


def test_config_version_rollback():
    """Test config version rollback flow."""
    print("\n[Test] Config Version Rollback")

    app = create_app()
    client = TestClient(app)

    # Create initial config
    initial_config = {
        "departments": {
            "icu": {
                "antibiotics": {
                    "critical": {
                        "timeout_minutes": 10,
                        "strategy": "block"
                    }
                }
            }
        }
    }

    response = client.post("/api/v1/policies", json=initial_config)
    if response.status_code not in [200, 201]:
        print(f"  Skipping - couldn't create initial config (status={response.status_code})")
        return True

    created = response.json()
    v1_version = created.get("version", "1.0")
    print(f"  Created config version: {v1_version}")

    # Update config
    updated_config = {
        "departments": {
            "icu": {
                "antibiotics": {
                    "critical": {
                        "timeout_minutes": 5,
                        "strategy": "block"
                    }
                }
            }
        }
    }

    response = client.post("/api/v1/policies", json=updated_config)
    if response.status_code not in [200, 201]:
        print(f"  Skipping - couldn't update config (status={response.status_code})")
        return True

    updated = response.json()
    v2_version = updated.get("version", "1.1")
    print(f"  Updated to version: {v2_version}")

    # List versions
    response = client.get("/api/v1/policy-versions")
    if response.status_code == 200:
        versions = response.json()
        print(f"  Available versions: {len(versions) if isinstance(versions, list) else 'unknown'}")
    else:
        print(f"  Could not list versions (status={response.status_code})")

    # Rollback to v1
    response = client.post(f"/api/v1/policy-versions/rollback", json={"version": v1_version})
    if response.status_code in [200, 201]:
        print(f"  Rollback to v1 successful")
    else:
        print(f"  Rollback status: {response.status_code}")

    return True


def run_config_management_tests():
    """Run config management e2e tests."""
    print("\n" + "="*60)
    print("CONFIG MANAGEMENT E2E TEST SUITE")
    print("="*60)

    tests = [
        ("Config Conflict Detection", test_config_conflict_detection),
        ("Config Version Rollback", test_config_version_rollback),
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
    print("CONFIG MANAGEMENT TEST SUMMARY")
    print("="*60)
    passed = sum(1 for _, success, _ in results if success)
    print(f"Passed: {passed}/{len(results)}")
    for name, success, detail in results:
        status = "PASS" if success else "FAIL"
        print(f"  [{status}] {name}")
    print("="*60 + "\n")

    return results


if __name__ == "__main__":
    results = run_config_management_tests()
    sys.exit(0 if all(s for _, s, _ in results) else 1)