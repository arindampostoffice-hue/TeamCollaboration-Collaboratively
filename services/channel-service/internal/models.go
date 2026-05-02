package internal

import "time"

type Message struct {
	WorkspaceID  string    `json:"workspace_id" spanner:"workspace_id" validate:"required"`
	ChannelID    string    `json:"channel_id" spanner:"channel_id" validate:"required"`
	MessageID    string    `json:"message_id" spanner:"message_id"`
	AuthorID     string    `json:"author_id" spanner:"author_id" validate:"required"`
	Body         string    `json:"body" spanner:"body" validate:"required"`
	ThreadRootID *string   `json:"thread_root_id,omitempty" spanner:"thread_root_id"`
	CreatedAt    time.Time `json:"created_at" spanner:"created_at"`
	UpdatedAt    time.Time `json:"updated_at" spanner:"updated_at"`
}

type SendMessageRequest struct {
	WorkspaceID  string  `json:"workspace_id" validate:"required"`
	AuthorID     string  `json:"author_id" validate:"required"`
	Body         string  `json:"body" validate:"required"`
	ThreadRootID *string `json:"thread_root_id,omitempty"`
}

type MessagesResponse struct {
	Messages   []Message `json:"messages"`
	NextCursor string    `json:"next_cursor,omitempty"`
}
