import hashlib
import json
from typing import Any, Dict, List
import socket
import os


class DistributedUtils:
    @staticmethod
    def generate_request_id(node_id: str) -> str:
        """Generate unique request ID for tracing"""
        import uuid
        import time

        timestamp = int(time.time() * 1000)
        unique_id = str(uuid.uuid4())[:8]
        return f"{node_id}-{timestamp}-{unique_id}"

    @staticmethod
    def get_node_hash(data: Any) -> str:
        """Generate consistent hash for data distribution"""
        data_str = json.dumps(data, sort_keys=True)
        return hashlib.md5(data_str.encode()).hexdigest()[:8]

    @staticmethod
    def select_node_for_data(data: Any, total_nodes: int) -> int:
        """Select which node should handle this data"""
        data_hash = DistributedUtils.get_node_hash(data)
        hash_int = int(data_hash, 16)
        return hash_int % total_nodes + 1

    @staticmethod
    def get_all_nodes_info() -> List[Dict[str, Any]]:
        """Get information about all nodes in the cluster"""
        # This would typically come from service discovery or config
        # For now, using environment variables
        nodes = []

        # Try to get nodes from environment or use defaults
        total_nodes = int(os.getenv('TOTAL_NODES', 3))
        base_hostname = os.getenv('BASE_HOSTNAME', 'app')

        for i in range(1, total_nodes + 1):
            nodes.append({
                'node_id': str(i),
                'hostname': f"{base_hostname}{i}",
                'port': 5000,
                'status': 'active'  # In real system, check health
            })

        return nodes

    @staticmethod
    def is_current_node_responsible(data: Any) -> bool:
        """Check if current node should handle this data"""
        current_node = os.getenv('NODE_ID', '1')
        selected_node = DistributedUtils.select_node_for_data(data, 3)
        return str(selected_node) == current_node

    @staticmethod
    def get_network_info() -> Dict[str, Any]:
        """Get network information for the current node"""
        return {
            'hostname': socket.gethostname(),
            'ip_address': socket.gethostbyname(socket.gethostname()),
            'node_id': os.getenv('NODE_ID', 'unknown'),
            'total_nodes': os.getenv('TOTAL_NODES', '3')
        }