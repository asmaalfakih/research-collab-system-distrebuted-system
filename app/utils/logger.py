import socket
from datetime import datetime
import logging



def setup_logger(name):
    """Setup logger with console handler"""
    logger = logging.getLogger(name)

    if not logger.handlers:
        logger.setLevel(logging.INFO)

        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)

        # Formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        console_handler.setFormatter(formatter)

        logger.addHandler(console_handler)

    return logger

def get_node_info() -> dict:
    """Get information about the current node"""
    import os

    node_id = os.getenv('NODE_ID', 'unknown')
    node_name = os.getenv('NODE_NAME', socket.gethostname())

    return {
        'node_id': node_id,
        'node_name': node_name,
        'timestamp': datetime.utcnow().isoformat(),
        'hostname': socket.gethostname()
    }


class DistributedLogger:
    def __init__(self, name):
        self.logger = setup_logger(name)
        self.node_info = get_node_info()

    def info(self, message, **kwargs):
        """Log info message with node context"""
        context = {**self.node_info, **kwargs}
        self.logger.info(f"[Node {self.node_info['node_id']}] {message}", extra=context)

    def error(self, message, **kwargs):
        """Log error message with node context"""
        context = {**self.node_info, **kwargs}
        self.logger.error(f"[Node {self.node_info['node_id']}] {message}", extra=context)

    def warning(self, message, **kwargs):
        """Log warning message with node context"""
        context = {**self.node_info, **kwargs}
        self.logger.warning(f"[Node {self.node_info['node_id']}] {message}", extra=context)


# Create distributed logger instances
def create_distributed_logger(name: str) -> DistributedLogger:
    return DistributedLogger(name)