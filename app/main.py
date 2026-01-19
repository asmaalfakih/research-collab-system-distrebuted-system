import os
from flask import Flask
from app.services.health_service import health_bp


def create_app():
    app = Flask(__name__)

    # Register health check blueprint
    app.register_blueprint(health_bp)

    # Get node information
    node_id = os.getenv('NODE_ID', '1')
    print(f"Starting Research Collaboration System - Node {node_id}")

    return app


# Update the main execution
if __name__ == "__main__":
    app = create_app()

    # Add any additional setup here

    # Get port from environment or use default
    port = int(os.getenv('PORT', 5000))

    print(f"Node {os.getenv('NODE_ID', '1')} running on port {port}")
    app.run(host='0.0.0.0', port=port, debug=False)