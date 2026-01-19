#!/bin/bash

echo "Building distributed research collaboration system..."

echo "Building application images..."
docker-compose build

echo "Starting all services..."
docker-compose up -d

echo "Waiting for services to initialize..."
sleep 30

echo "Checking MongoDB replica set..."
docker exec mongo_node_1 mongosh --eval "rs.status()"

echo "Checking Neo4j cluster..."
docker exec neo4j_node_1 cypher-shell -u neo4j -p password123 "CALL dbms.cluster.overview()"

echo "Checking Redis..."
docker exec redis_primary redis-cli -a redispass123 ping

echo "Deployment completed!"
echo "Access points:"
echo "- Application: http://localhost"
echo "- MongoDB Primary: localhost:27017"
echo "- Neo4j Browser 1: http://localhost:7474"
echo "- Neo4j Browser 2: http://localhost:7475"
echo "- Neo4j Browser 3: http://localhost:7476"
echo "- Monitor: http://localhost:8080"