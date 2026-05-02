# Synergy Channel Service

A robust, Go-based channel service for real-time message delivery and message persistence.

## Features
- Real-time message delivery using WebSocket (`/ws/channels/{id}`)
- REST endpoints for creating and querying messages (`sendMessage`, `getMessages`, `getThreads`)
- Persistent storage using Google Cloud Spanner
- Pub/Sub events for the `work-graph-events` topic
- Presence tracking via Memorystore Redis (30-second TTL)

## Setup and Running

```bash
# Set environment variables
export PORT=8081
export PROJECT_ID=antigravity-495105
export SPANNER_INSTANCE=synergy-instance
export SPANNER_DATABASE=synergy-work-graph
export REDIS_ADDR=localhost:6379

# Run tests
go test ./...

# Start the service
go run main.go
```

## REST Endpoints
- **POST `/channels/{id}/messages`**: Send a new message.
- **GET `/channels/{id}/messages`**: Get a list of messages with cursor pagination.
- **GET `/threads`**: Fetch all messages in a thread.
- **GET `/ws/channels/{id}`**: Open a WebSocket for receiving real-time messages.
