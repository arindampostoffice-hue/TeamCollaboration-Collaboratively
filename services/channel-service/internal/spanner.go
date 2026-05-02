package internal

import (
	"context"
	"fmt"
	"time"

	"cloud.google.com/go/spanner"
	"google.golang.org/api/iterator"
)

type SpannerStore struct {
	client *spanner.Client
}

func NewSpannerStore(client *spanner.Client) *SpannerStore {
	return &SpannerStore{client: client}
}

func (s *SpannerStore) CreateMessage(ctx context.Context, msg *Message) error {
	_, err := s.client.ReadWriteTransaction(ctx, func(ctx context.Context, txn *spanner.ReadWriteTransaction) error {
		m := spanner.Insert("Messages", []string{
			"workspace_id",
			"channel_id",
			"message_id",
			"author_id",
			"body",
			"thread_root_id",
			"created_at",
			"updated_at",
		}, []interface{}{
			msg.WorkspaceID,
			msg.ChannelID,
			msg.MessageID,
			msg.AuthorID,
			msg.Body,
			msg.ThreadRootID,
			spanner.CommitTimestamp,
			spanner.CommitTimestamp,
		})
		return txn.BufferWrite([]*spanner.Mutation{m})
	})
	if err != nil {
		return fmt.Errorf("spanner create message: %w", err)
	}

	// Read commit timestamp to update message object
	stmt := spanner.Statement{
		SQL: `SELECT created_at, updated_at FROM Messages 
		      WHERE workspace_id = @workspace_id AND channel_id = @channel_id AND message_id = @message_id`,
		Params: map[string]interface{}{
			"workspace_id": msg.WorkspaceID,
			"channel_id":   msg.ChannelID,
			"message_id":   msg.MessageID,
		},
	}
	iter := s.client.Single().Query(ctx, stmt)
	defer iter.Stop()

	row, err := iter.Next()
	if err != nil {
		return err
	}
	return row.Columns(&msg.CreatedAt, &msg.UpdatedAt)
}

func (s *SpannerStore) GetMessages(ctx context.Context, workspaceID, channelID, cursor string, limit int) ([]Message, string, error) {
	if limit <= 0 || limit > 50 {
		limit = 50
	}

	sql := `SELECT workspace_id, channel_id, message_id, author_id, body, thread_root_id, created_at, updated_at 
	        FROM Messages 
	        WHERE workspace_id = @workspace_id AND channel_id = @channel_id`
	
	params := map[string]interface{}{
		"workspace_id": workspaceID,
		"channel_id":   channelID,
		"limit":        int64(limit),
	}

	if cursor != "" {
		t, err := time.Parse(time.RFC3339Nano, cursor)
		if err == nil {
			sql += " AND created_at < @cursor"
			params["cursor"] = t
		}
	}

	sql += " ORDER BY created_at DESC LIMIT @limit"

	stmt := spanner.Statement{
		SQL:    sql,
		Params: params,
	}

	iter := s.client.Single().Query(ctx, stmt)
	defer iter.Stop()

	var msgs []Message
	for {
		row, err := iter.Next()
		if err == iterator.Done {
			break
		}
		if err != nil {
			return nil, "", fmt.Errorf("spanner get messages: %w", err)
		}

		var m Message
		if err := row.ToStruct(&m); err != nil {
			return nil, "", err
		}
		msgs = append(msgs, m)
	}

	var nextCursor string
	if len(msgs) > 0 {
		nextCursor = msgs[len(msgs)-1].CreatedAt.Format(time.RFC3339Nano)
	}

	return msgs, nextCursor, nil
}

func (s *SpannerStore) GetThreads(ctx context.Context, workspaceID, channelID, threadRootID string) ([]Message, error) {
	stmt := spanner.Statement{
		SQL: `SELECT workspace_id, channel_id, message_id, author_id, body, thread_root_id, created_at, updated_at 
		      FROM Messages 
		      WHERE workspace_id = @workspace_id AND channel_id = @channel_id AND thread_root_id = @thread_root_id 
		      ORDER BY created_at ASC`,
		Params: map[string]interface{}{
			"workspace_id":   workspaceID,
			"channel_id":     channelID,
			"thread_root_id": threadRootID,
		},
	}

	iter := s.client.Single().Query(ctx, stmt)
	defer iter.Stop()

	var msgs []Message
	for {
		row, err := iter.Next()
		if err == iterator.Done {
			break
		}
		if err != nil {
			return nil, fmt.Errorf("spanner get threads: %w", err)
		}

		var m Message
		if err := row.ToStruct(&m); err != nil {
			return nil, err
		}
		msgs = append(msgs, m)
	}

	return msgs, nil
}
