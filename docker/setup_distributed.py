import subprocess
import time
import sys
import os


def run_command(cmd):
    """Run shell command"""
    print(f"Running: {cmd}")
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"Error: {result.stderr}")
    else:
        print(f"Output: {result.stdout}")
    return result.returncode


def setup_distributed_system():
    """Setup the distributed system"""
    print("=" * 50)
    print("Setting up Distributed Research Collaboration System")
    print("=" * 50)

    print("\n1. Building Docker images...")
    if run_command("docker-compose build") != 0:
        print("Failed to build images")
        return False

    print("\n2. Starting services...")
    if run_command("docker-compose up -d") != 0:
        print("Failed to start services")
        return False

    print("\n3. Waiting for services to initialize (30 seconds)...")
    time.sleep(30)

    print("\n4. Initializing MongoDB replica set...")
    init_script = """
    docker exec mongo_node_1 mongosh --eval "
    rs.initiate({
        _id: 'rs0',
        members: [
            {_id: 0, host: 'mongo1:27017'},
            {_id: 1, host: 'mongo2:27018'},
            {_id: 2, host: 'mongo3:27019'}
        ]
    })
    "
    """

    if run_command(init_script) != 0:
        print("Failed to initialize MongoDB replica set")

    # Step 5: Wait for replica set to stabilize
    print("\n5. Waiting for replica set stabilization (15 seconds)...")
    time.sleep(15)

    print("\n6. Checking MongoDB status...")
    run_command("docker exec mongo_node_1 mongosh --eval 'rs.status()'")

    print("\n7. Checking Neo4j cluster...")
    neo4j_check = """
    docker exec neo4j_node_1 cypher-shell -u neo4j -p password123 "CALL dbms.cluster.overview()"
    """
    run_command(neo4j_check)

    print("\n8. Checking Redis...")
    run_command("docker exec redis_primary redis-cli -a redispass123 ping")

    print("\n9. Checking application nodes...")
    for i in range(1, 4):
        run_command(f"curl -f http://localhost/health || echo 'Node {i} check failed'")
        time.sleep(2)

    print("\n" + "=" * 50)
    print("Setup complete!")
    print("=" * 50)
    print("\nAccess points:")
    print("- Application: http://localhost")
    print("- MongoDB Primary: localhost:27017")
    print("- Neo4j Browser 1: http://localhost:7474")
    print("- Neo4j Browser 2: http://localhost:7475")
    print("- Neo4j Browser 3: http://localhost:7476")
    print("- Monitor: http://localhost:8080")
    print("\nTo view logs: docker-compose logs -f")
    print("To stop: docker-compose down")

    return True


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

    success = setup_distributed_system()
    sys.exit(0 if success else 1)