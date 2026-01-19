from flask import Flask, jsonify, Blueprint
import redis
from pymongo import MongoClient
from neo4j import GraphDatabase
import socket
import os
import time
from datetime import datetime

health_bp = Blueprint('health', __name__)


class HealthChecker:
    def __init__(self):
        self.node_id = os.getenv('NODE_ID', 'unknown')
        self.start_time = datetime.now()

    def check_mongodb(self):
        """Check MongoDB connection"""
        try:
            from app.database.connection import get_mongo_client
            client = get_mongo_client()
            client.admin.command('ping')
            return {'status': 'healthy', 'service': 'mongodb'}
        except Exception as e:
            return {'status': 'unhealthy', 'service': 'mongodb', 'error': str(e)}

    def check_neo4j(self):
        """Check Neo4j connection"""
        try:
            from app.database.connection import get_neo4j_driver
            driver = get_neo4j_driver()
            with driver.session() as session:
                result = session.run("RETURN 1")
                result.single()
            return {'status': 'healthy', 'service': 'neo4j'}
        except Exception as e:
            return {'status': 'unhealthy', 'service': 'neo4j', 'error': str(e)}

    def check_redis(self):
        """Check Redis connection"""
        try:
            from app.database.connection import get_redis_client
            redis_client = get_redis_client()
            redis_client.ping()
            return {'status': 'healthy', 'service': 'redis'}
        except Exception as e:
            return {'status': 'unhealthy', 'service': 'redis', 'error': str(e)}

    def get_system_info(self):
        """Get system information"""
        return {
            'node_id': self.node_id,
            'hostname': socket.gethostname(),
            'uptime': str(datetime.now() - self.start_time),
            'timestamp': datetime.now().isoformat(),
            'environment': os.getenv('APP_ENV', 'development')
        }

    def check_all(self):
        """Check all services"""
        checks = {
            'mongodb': self.check_mongodb(),
            'neo4j': self.check_neo4j(),
            'redis': self.check_redis(),
            'system': self.get_system_info()
        }

        all_healthy = all(
            check['status'] == 'healthy'
            for check in [checks['mongodb'], checks['neo4j'], checks['redis']]
        )

        checks['overall_status'] = 'healthy' if all_healthy else 'unhealthy'
        return checks


health_checker = HealthChecker()


@health_bp.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    health_status = health_checker.check_all()
    status_code = 200 if health_status['overall_status'] == 'healthy' else 503
    return jsonify(health_status), status_code


@health_bp.route('/health/detailed', methods=['GET'])
def detailed_health_check():
    """Detailed health check endpoint"""
    return jsonify(health_checker.check_all()), 200


@health_bp.route('/health/ping', methods=['GET'])
def ping():
    """Simple ping endpoint"""
    return jsonify({
        'status': 'ok',
        'message': 'pong',
        'node_id': health_checker.node_id,
        'timestamp': datetime.now().isoformat()
    }), 200