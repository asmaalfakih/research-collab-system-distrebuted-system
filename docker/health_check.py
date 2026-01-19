import time
import requests
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class HealthMonitor:
    def __init__(self, nodes):
        self.nodes = nodes
        self.healthy_nodes = set()

    def check_node(self, node_url):
        try:
            response = requests.get(f"{node_url}/health", timeout=5)
            if response.status_code == 200:
                return True
        except requests.RequestException as e:
            logger.error(f"Node {node_url} is down: {e}")
        return False

    def monitor(self):
        while True:
            logger.info(f"Health check at {datetime.now()}")
            for node in self.nodes:
                if self.check_node(node):
                    self.healthy_nodes.add(node)
                    logger.info(f"Node {node} is UP")
                else:
                    if node in self.healthy_nodes:
                        logger.warning(f"Node {node} just went DOWN!")
                    self.healthy_nodes.discard(node)

            logger.info(f"Healthy nodes: {len(self.healthy_nodes)}/{len(self.nodes)}")
            time.sleep(30)


if __name__ == "__main__":
    nodes = [
        "http://app1:5000",
        "http://app2:5000",
        "http://app3:5000"
    ]

    monitor = HealthMonitor(nodes)
    monitor.monitor()