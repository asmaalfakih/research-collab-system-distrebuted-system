import requests
import time
import json


def test_health_endpoints():
    """Test health endpoints on all nodes"""
    print("Testing health endpoints...")

    endpoints = [
        "http://localhost/health",
        "http://localhost/health/detailed",
        "http://localhost/health/ping"
    ]

    for endpoint in endpoints:
        try:
            response = requests.get(endpoint, timeout=5)
            print(f"{endpoint}: {response.status_code}")
            if response.status_code == 200:
                data = response.json()
                print(f"  Node: {data.get('node_id', 'unknown')}")
                print(f"  Status: {data.get('overall_status', 'unknown')}")
        except requests.exceptions.RequestException as e:
            print(f"{endpoint}: ERROR - {e}")


def test_load_balancing():
    """Test if load balancing is working"""
    print("\nTesting load balancing...")

    node_responses = {}
    for i in range(10):
        try:
            response = requests.get("http://localhost/health/ping", timeout=2)
            if response.status_code == 200:
                node_id = response.json().get('node_id', 'unknown')
                node_responses[node_id] = node_responses.get(node_id, 0) + 1
            time.sleep(0.5)
        except:
            pass

    print("Request distribution:")
    for node_id, count in node_responses.items():
        print(f"  Node {node_id}: {count} requests")


def test_fault_tolerance():
    """Test fault tolerance by stopping one node"""
    print("\nTesting fault tolerance...")

    print("Initial status:")
    test_health_endpoints()

    print("\nSimulating node failure (you can manually stop app1)...")
    print("The system should continue working with remaining nodes")

    for i in range(5):
        try:
            response = requests.get("http://localhost/health/ping", timeout=2)
            print(f"Request {i + 1}: Status {response.status_code}")
        except:
            print(f"Request {i + 1}: Failed")
        time.sleep(1)


def test_database_connections():
    """Test database connections through the application"""
    print("\nTesting database connections...")

    try:
        response = requests.get("http://localhost/health/detailed", timeout=10)
        if response.status_code == 200:
            data = response.json()

            print("Database Status:")
            for service in ['mongodb', 'neo4j', 'redis']:
                status = data.get(service, {})
                print(f"  {service}: {status.get('status', 'unknown')}")

    except requests.exceptions.RequestException as e:
        print(f"Database test failed: {e}")


if __name__ == "__main__":
    print("=" * 50)
    print("Distributed System Test Suite")
    print("=" * 50)

    # Wait for system to be ready
    print("Waiting for system to be ready...")
    time.sleep(10)

    # Run tests
    test_health_endpoints()
    test_load_balancing()
    test_database_connections()
    test_fault_tolerance()

    print("\n" + "=" * 50)
    print("Test complete!")
    print("=" * 50)