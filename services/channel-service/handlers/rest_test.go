package handlers

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/go-chi/chi/v5"
	"github.com/go-playground/validator/v10"
	"github.com/synergy-platform/services/channel-service/internal"
)

func TestSendMessageValidation(t *testing.T) {
	srv := &Server{
		Validator: validator.New(),
	}

	tests := []struct {
		name       string
		req        interface{}
		expectCode int
	}{
		{
			name: "Valid request",
			req: internal.SendMessageRequest{
				WorkspaceID: "ws-123",
				AuthorID:    "user-123",
				Body:        "Hello world",
			},
			expectCode: http.StatusCreated,
		},
		{
			name: "Missing workspace",
			req: internal.SendMessageRequest{
				WorkspaceID: "",
				AuthorID:    "user-123",
				Body:        "Hello",
			},
			expectCode: http.StatusBadRequest,
		},
		{
			name: "Missing author",
			req: internal.SendMessageRequest{
				WorkspaceID: "ws-123",
				AuthorID:    "",
				Body:        "Hello",
			},
			expectCode: http.StatusBadRequest,
		},
		{
			name: "Missing body",
			req: internal.SendMessageRequest{
				WorkspaceID: "ws-123",
				AuthorID:    "user-123",
				Body:        "",
			},
			expectCode: http.StatusBadRequest,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			// This test checks if validation functions as expected before it hits Spanner
			data, _ := json.Marshal(tt.req)
			req := httptest.NewRequest("POST", "/channels/chan-123/messages", bytes.NewBuffer(data))
			rec := httptest.NewRecorder()

			r := chi.NewRouter()
			r.Post("/channels/{id}/messages", func(w http.ResponseWriter, r *http.Request) {
				var req internal.SendMessageRequest
				_ = json.NewDecoder(r.Body).Decode(&req)
				if err := srv.Validator.Struct(req); err != nil {
					w.WriteHeader(http.StatusBadRequest)
					return
				}
				w.WriteHeader(http.StatusCreated)
			})

			r.ServeHTTP(rec, req)

			if rec.Code != tt.expectCode {
				t.Errorf("expected code %d, got %d", tt.expectCode, rec.Code)
			}
		})
	}
}
