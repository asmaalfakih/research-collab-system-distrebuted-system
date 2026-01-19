import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import time
from typing import List, Optional
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
from neo4j import GraphDatabase
from neo4j.exceptions import ServiceUnavailable
import redis
from redis.sentinel import Sentinel
import random
import logging

# Add project path to sys.path
sys.path.append(str(Path(__file__).parent.parent.parent))

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DatabaseConfig:
    """Database settings from .env file"""

    @staticmethod
    def get_mongodb_config():
        return {
            'uri': os.getenv('MONGODB_URI', 'mongodb://localhost:27017'),
            'db_name': os.getenv('MONGODB_DB_NAME', 'research_collab_db'),
            'timeout': 5000
        }

    @staticmethod
    def get_neo4j_config():
        return {
            'uri': os.getenv('NEO4J_URI', 'bolt://localhost:7687'),
            'username': os.getenv('NEO4J_USERNAME', 'neo4j'),
            'password': os.getenv('NEO4J_PASSWORD', 'research123'),
            'database': os.getenv('NEO4J_DATABASE', 'neo4j')
        }

    @staticmethod
    def get_redis_config():
        return {
            'host': os.getenv('REDIS_HOST', 'localhost'),
            'port': int(os.getenv('REDIS_PORT', 6379)),
            'password': os.getenv('REDIS_PASSWORD'),
            'username': os.getenv('REDIS_USERNAME', 'default'),
            'ssl': os.getenv('REDIS_SSL', 'False').lower() == 'true',
            'decode_responses': True
        }


class DistributedConnectionManager:
    def __init__(self, mode='standalone'):
        """
        Initialize distributed connection manager
        mode: 'standalone' or 'distributed'
        """
        self.mode = mode
        self.mongo_nodes = []
        self.neo4j_nodes = []
        self.redis_nodes = []
        self.current_mongo_node = None
        self.current_neo4j_node = None
        self.current_redis_node = None

        if mode == 'distributed':
            self._initialize_distributed_nodes()
        else:
            self._initialize_standalone_nodes()

    def _initialize_distributed_nodes(self):
        """Initialize node lists for distributed mode"""
        # MongoDB nodes for distributed mode
        primary = os.getenv('MONGO_PRIMARY_HOST', 'mongodb-primary')
        secondary1 = os.getenv('MONGO_SECONDARY1_HOST', 'mongodb-secondary1')
        secondary2 = os.getenv('MONGO_SECONDARY2_HOST', 'mongodb-secondary2')

        self.mongo_nodes = [
            f"{primary}:27017",
            f"{secondary1}:27017",
            f"{secondary2}:27017"
        ]

        # Neo4j nodes for distributed mode
        core1 = os.getenv('NEO4J_CORE1_HOST', 'neo4j-core1')
        core2 = os.getenv('NEO4J_CORE2_HOST', 'neo4j-core2')

        self.neo4j_nodes = [
            f"bolt://{core1}:7687",
            f"bolt://{core2}:7688"
        ]

        # Redis nodes for distributed mode
        master = os.getenv('REDIS_MASTER_HOST', 'redis-master')
        slave1 = os.getenv('REDIS_SLAVE1_HOST', 'redis-slave1')
        slave2 = os.getenv('REDIS_SLAVE2_HOST', 'redis-slave2')

        self.redis_nodes = [
            (master, 6379),
            (slave1, 6380),
            (slave2, 6381)
        ]

        logger.info(f"Initialized distributed mode with:")
        logger.info(f"MongoDB nodes: {self.mongo_nodes}")
        logger.info(f"Neo4j nodes: {self.neo4j_nodes}")
        logger.info(f"Redis nodes: {self.redis_nodes}")

    def _initialize_standalone_nodes(self):
        """Initialize standalone mode (original configuration)"""
        config = DatabaseConfig()
        mongo_config = config.get_mongodb_config()
        neo4j_config = config.get_neo4j_config()
        redis_config = config.get_redis_config()

        self.mongo_nodes = [mongo_config['uri']]
        self.neo4j_nodes = [neo4j_config['uri']]
        self.redis_nodes = [(redis_config['host'], redis_config['port'])]

        logger.info("Initialized standalone mode")

    def get_mongo_client_with_fallback(self) -> MongoClient:
        """Get MongoDB client with automatic failover"""
        if self.mode == 'standalone':
            # Use original connection string for standalone
            config = DatabaseConfig.get_mongodb_config()
            return MongoClient(config['uri'], serverSelectionTimeoutMS=5000)

        # Distributed mode with failover
        replica_set = os.getenv('MONGO_REPLICA_SET', 'rs0')

        for attempt in range(3):  # Try 3 times
            for i, host in enumerate(self.mongo_nodes):
                try:
                    connection_string = f"mongodb://{host}/?replicaSet={replica_set}"
                    client = MongoClient(
                        connection_string,
                        serverSelectionTimeoutMS=5000,
                        connectTimeoutMS=5000
                    )
                    # Test connection
                    client.admin.command('ping')
                    self.current_mongo_node = host
                    logger.info(f"Connected to MongoDB node: {host}")
                    return client
                except Exception as e:
                    logger.warning(f"MongoDB node {host} failed: {e}")
                    continue

            # If all nodes failed, wait and retry
            if attempt < 2:
                time.sleep(2)
                logger.info(f"Retrying MongoDB connection... Attempt {attempt + 1}")

        # Fallback to standalone if all distributed nodes fail
        logger.error("All distributed MongoDB nodes failed, falling back to standalone")
        config = DatabaseConfig.get_mongodb_config()
        return MongoClient(config['uri'], serverSelectionTimeoutMS=5000)

    def get_neo4j_driver_with_fallback(self):
        """Get Neo4j driver with automatic failover"""
        if self.mode == 'standalone':
            # Use original configuration for standalone
            config = DatabaseConfig.get_neo4j_config()
            return GraphDatabase.driver(
                config['uri'],
                auth=(config['username'], config['password'])
            )

        # Distributed mode with failover
        username = os.getenv('NEO4J_USERNAME', 'neo4j')
        password = os.getenv('NEO4J_PASSWORD', 'password123')

        for attempt in range(3):
            for uri in self.neo4j_nodes:
                try:
                    driver = GraphDatabase.driver(
                        uri,
                        auth=(username, password),
                        connection_timeout=5
                    )
                    # Test connection
                    with driver.session() as session:
                        session.run("RETURN 1")
                    self.current_neo4j_node = uri
                    logger.info(f"Connected to Neo4j node: {uri}")
                    return driver
                except Exception as e:
                    logger.warning(f"Neo4j node {uri} failed: {e}")
                    continue

            if attempt < 2:
                time.sleep(2)
                logger.info(f"Retrying Neo4j connection... Attempt {attempt + 1}")

        # Fallback to standalone
        logger.error("All distributed Neo4j nodes failed, falling back to standalone")
        config = DatabaseConfig.get_neo4j_config()
        return GraphDatabase.driver(
            config['uri'],
            auth=(config['username'], config['password'])
        )

    def get_redis_connection_with_fallback(self):
        """Get Redis connection with automatic failover"""
        if self.mode == 'standalone':
            # Use original configuration for standalone
            config = DatabaseConfig.get_redis_config()
            return redis.Redis(
                host=config['host'],
                port=config['port'],
                password=config['password'],
                decode_responses=True
            )

        # Distributed mode with Redis Sentinel
        redis_password = os.getenv('REDIS_PASSWORD', 'redispassword')

        # Try to use Sentinel for high availability
        sentinel_hosts = [
            (os.getenv('REDIS_SENTINEL1', 'localhost'), 26379),
            (os.getenv('REDIS_SENTINEL2', 'localhost'), 26380),
            (os.getenv('REDIS_SENTINEL3', 'localhost'), 26381)
        ]

        try:
            sentinel = Sentinel(
                sentinel_hosts,
                socket_timeout=0.5,
                password=redis_password
            )

            # Get master connection
            master = sentinel.master_for(
                'mymaster',
                socket_timeout=0.5,
                password=redis_password
            )

            # Test connection
            master.ping()
            self.current_redis_node = 'sentinel-master'
            logger.info("Connected to Redis via Sentinel")
            return master

        except Exception as e:
            logger.warning(f"Redis Sentinel failed: {e}")
            # Fallback to direct connections

        # Try direct connections to nodes
        for attempt in range(3):
            for host, port in self.redis_nodes:
                try:
                    connection = redis.Redis(
                        host=host,
                        port=port,
                        password=redis_password,
                        socket_timeout=5,
                        decode_responses=True
                    )
                    # Test connection
                    connection.ping()
                    self.current_redis_node = f"{host}:{port}"
                    logger.info(f"Connected to Redis node: {host}:{port}")
                    return connection
                except Exception as e:
                    logger.warning(f"Redis node {host}:{port} failed: {e}")
                    continue

            if attempt < 2:
                time.sleep(2)
                logger.info(f"Retrying Redis connection... Attempt {attempt + 1}")

        # Fallback to standalone
        logger.error("All distributed Redis nodes failed, falling back to standalone")
        config = DatabaseConfig.get_redis_config()
        return redis.Redis(
            host=config['host'],
            port=config['port'],
            password=config['password'],
            decode_responses=True
        )


# Original ConnectionManager class (modified for compatibility)
class ConnectionManager:
    def __init__(self, mode=None):
        """
        Initialize connection manager
        If mode is not specified, use environment variable
        """
        if mode is None:
            mode = os.getenv('APP_MODE', 'standalone')

        self.mode = mode
        self.distributed_manager = DistributedConnectionManager(mode)

        # Original connections for backward compatibility
        self.mongo_client = None
        self.neo4j_driver = None
        self.redis_client = None

        logger.info(f"ConnectionManager initialized in {mode} mode")

    def connect_mongodb(self):
        """Connect to MongoDB"""
        try:
            self.mongo_client = self.distributed_manager.get_mongo_client_with_fallback()
            logger.info("MongoDB connected successfully")
            return self.mongo_client
        except Exception as e:
            logger.error(f"MongoDB connection failed: {e}")
            raise

    def connect_neo4j(self):
        """Connect to Neo4j"""
        try:
            self.neo4j_driver = self.distributed_manager.get_neo4j_driver_with_fallback()
            logger.info("Neo4j connected successfully")
            return self.neo4j_driver
        except Exception as e:
            logger.error(f"Neo4j connection failed: {e}")
            raise

    def connect_redis(self):
        """Connect to Redis"""
        try:
            self.redis_client = self.distributed_manager.get_redis_connection_with_fallback()
            logger.info("Redis connected successfully")
            return self.redis_client
        except Exception as e:
            logger.error(f"Redis connection failed: {e}")
            raise

    def get_mongodb_connection(self):
        """Get MongoDB connection"""
        if self.mongo_client is None:
            self.connect_mongodb()
        return self.mongo_client

    def get_neo4j_connection(self):
        """Get Neo4j connection"""
        if self.neo4j_driver is None:
            self.connect_neo4j()
        return self.neo4j_driver

    def get_redis_connection(self):
        """Get Redis connection"""
        if self.redis_client is None:
            self.connect_redis()
        return self.redis_client

    def check_all_connections(self):
        """Check all database connections - for compatibility"""
        results = {}

        try:
            # Check MongoDB
            mongo_client = self.get_mongodb_connection()
            mongo_client.admin.command('ping')
            results['mongodb'] = {
                'status': 'connected',
                'database': mongo_client[self.db.db.name].name if hasattr(self, 'db') else 'unknown'
            }
        except Exception as e:
            results['mongodb'] = {
                'status': 'disconnected',
                'error': str(e)
            }

        try:
            # Check Neo4j
            neo4j_driver = self.get_neo4j_connection()
            with neo4j_driver.session() as session:
                session.run("RETURN 1")
            results['neo4j'] = {
                'status': 'connected'
            }
        except Exception as e:
            results['neo4j'] = {
                'status': 'disconnected',
                'error': str(e)
            }

        try:
            # Check Redis
            redis_client = self.get_redis_connection()
            redis_client.ping()
            results['redis'] = {
                'status': 'connected'
            }
        except Exception as e:
            results['redis'] = {
                'status': 'disconnected',
                'error': str(e)
            }

        return results

    def close_all(self):
        """Close all connections"""
        try:
            if self.mongo_client:
                self.mongo_client.close()
                logger.info("MongoDB connection closed")

            if self.neo4j_driver:
                self.neo4j_driver.close()
                logger.info("Neo4j connection closed")

            if self.redis_client:
                self.redis_client.close()
                logger.info("Redis connection closed")

        except Exception as e:
            logger.error(f"Error closing connections: {e}")


# Global connection manager instance
connection_manager = None


def get_connection_manager() -> ConnectionManager:
    """Get or create global connection manager"""
    global connection_manager
    if connection_manager is None:
        connection_manager = ConnectionManager()
    return connection_manager


# Health check functions
def check_database_health():
    """Check health of all database connections"""
    manager = get_connection_manager()
    results = {
        'mongodb': {'status': 'unknown', 'node': None},
        'neo4j': {'status': 'unknown', 'node': None},
        'redis': {'status': 'unknown', 'node': None}
    }

    try:
        # Check MongoDB
        mongo_client = manager.get_mongodb_connection()
        mongo_client.admin.command('ping')
        results['mongodb']['status'] = 'healthy'
        results['mongodb']['node'] = manager.distributed_manager.current_mongo_node
    except Exception as e:
        results['mongodb']['status'] = f'unhealthy: {str(e)}'

    try:
        # Check Neo4j
        neo4j_driver = manager.get_neo4j_connection()
        with neo4j_driver.session() as session:
            session.run("RETURN 1")
        results['neo4j']['status'] = 'healthy'
        results['neo4j']['node'] = manager.distributed_manager.current_neo4j_node
    except Exception as e:
        results['neo4j']['status'] = f'unhealthy: {str(e)}'

    try:
        # Check Redis
        redis_client = manager.get_redis_connection()
        redis_client.ping()
        results['redis']['status'] = 'healthy'
        results['redis']['node'] = manager.distributed_manager.current_redis_node
    except Exception as e:
        results['redis']['status'] = f'unhealthy: {str(e)}'

    return results


# Add missing functions for health_service.py
def get_mongo_client():
    """Get MongoDB client - for health_service compatibility"""
    try:
        from app.database.mongodb import mongodb
        return mongodb.client
    except Exception as e:
        print(f"Warning: Could not import mongodb: {e}")
        # Fallback to connection manager
        manager = get_connection_manager()
        return manager.get_mongodb_connection()


def get_neo4j_driver():
    """Get Neo4j driver - for health_service compatibility"""
    try:
        from app.database.neo4j import neo4j
        return neo4j.driver
    except Exception as e:
        print(f"Warning: Could not import neo4j: {e}")
        # Fallback to connection manager
        manager = get_connection_manager()
        return manager.get_neo4j_connection()


def get_redis_client():
    """Get Redis client - for health_service compatibility"""
    try:
        from app.database.redis import redis_manager
        return redis_manager.client
    except Exception as e:
        print(f"Warning: Could not import redis_manager: {e}")
        # Fallback to connection manager
        manager = get_connection_manager()
        return manager.get_redis_connection()


# Keep this line at the end
db_manager = ConnectionManager()