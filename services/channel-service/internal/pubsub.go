package internal

import (
	"context"
	"encoding/json"
	"fmt"
	"log/slog"
	"time"

	"cloud.google.com/go/pubsub"
)

type PubSubPublisher struct {
	client *pubsub.Client
	topic  *pubsub.Topic
}

type Event struct {
	EventType   string      `json:"event_type"`
	WorkspaceID string      `json:"workspace_id"`
	EntityID    string      `json:"entity_id"`
	ActorID     string      `json:"actor_id"`
	Timestamp   time.Time   `json:"timestamp"`
	Payload     interface{} `json:"payload"`
}

func NewPubSubPublisher(ctx context.Context, projectID, topicID string) (*PubSubPublisher, error) {
	client, err := pubsub.NewClient(ctx, projectID)
	if err != nil {
		return nil, fmt.Errorf("pubsub client: %w", err)
	}

	topic := client.Topic(topicID)
	return &PubSubPublisher{client: client, topic: topic}, nil
}

func (p *PubSubPublisher) PublishEvent(ctx context.Context, eventType string, msg Message) error {
	evt := Event{
		EventType:   eventType,
		WorkspaceID: msg.WorkspaceID,
		EntityID:    msg.MessageID,
		ActorID:     msg.AuthorID,
		Timestamp:   time.Now(),
		Payload:     msg,
	}

	data, err := json.Marshal(evt)
	if err != nil {
		return fmt.Errorf("marshal event: %w", err)
	}

	res := p.topic.Publish(ctx, &pubsub.Message{
		Data: data,
	})

	id, err := res.Get(ctx)
	if err != nil {
		return fmt.Errorf("publish message get id: %w", err)
	}

	slog.Info("event published successfully", "id", id, "eventType", eventType)
	return nil
}
