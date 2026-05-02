package handlers

import (
	"encoding/json"
	"net/http"
	"strconv"

	"github.com/go-chi/chi/v5"
	"github.com/go-playground/validator/v10"
	"github.com/synergy-platform/services/channel-service/internal"
)

type Server struct {
	Store     *internal.SpannerStore
	Publisher *internal.PubSubPublisher
	Tracker   *internal.RedisTracker
	Validator *validator.Validate
}

func NewServer(s *internal.SpannerStore, p *internal.PubSubPublisher, r *internal.RedisTracker) *Server {
	return &Server{
		Store:     s,
		Publisher: p,
		Tracker:   r,
		Validator: validator.New(),
	}
}

func (s *Server) SendMessage(w http.ResponseWriter, r *http.Request) {
	channelID := chi.URLParam(r, "id")
	if channelID == "" {
		http.Error(w, `{"error":"channel_id is required"}`, http.StatusBadRequest)
		return
	}

	var req internal.SendMessageRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, `{"error":"invalid request body"}`, http.StatusBadRequest)
		return
	}

	if err := s.Validator.Struct(req); err != nil {
		http.Error(w, `{"error":"validation failed"}`, http.StatusBadRequest)
		return
	}

	msg := internal.Message{
		WorkspaceID:  req.WorkspaceID,
		ChannelID:    channelID,
		MessageID:    "msg_" + strconv.FormatInt(internal.GenTimeID(), 10),
		AuthorID:     req.AuthorID,
		Body:         req.Body,
		ThreadRootID: req.ThreadRootID,
	}

	if err := s.Store.CreateMessage(r.Context(), &msg); err != nil {
		http.Error(w, `{"error":"failed to create message"}`, http.StatusInternalServerError)
		return
	}

	if s.Publisher != nil {
		_ = s.Publisher.PublishEvent(r.Context(), "message.created", msg)
	}

	if s.Tracker != nil {
		_ = s.Tracker.TrackPresence(r.Context(), msg.AuthorID)
	}

	if data, err := json.Marshal(msg); err == nil {
		GlobalManager.Broadcast(msg.ChannelID, data)
	}

	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusCreated)
	_ = json.NewEncoder(w).Encode(msg)
}

func (s *Server) GetMessages(w http.ResponseWriter, r *http.Request) {
	channelID := chi.URLParam(r, "id")
	workspaceID := r.URL.Query().Get("workspace_id")
	if channelID == "" || workspaceID == "" {
		http.Error(w, `{"error":"channel_id and workspace_id are required"}`, http.StatusBadRequest)
		return
	}

	cursor := r.URL.Query().Get("cursor")
	limitStr := r.URL.Query().Get("limit")

	limit := 50
	if limitStr != "" {
		if parsedLimit, err := strconv.Atoi(limitStr); err == nil && parsedLimit > 0 && parsedLimit <= 50 {
			limit = parsedLimit
		}
	}

	msgs, nextCursor, err := s.Store.GetMessages(r.Context(), workspaceID, channelID, cursor, limit)
	if err != nil {
		http.Error(w, `{"error":"failed to fetch messages"}`, http.StatusInternalServerError)
		return
	}

	res := internal.MessagesResponse{
		Messages:   msgs,
		NextCursor: nextCursor,
	}

	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(res)
}

func (s *Server) GetThreads(w http.ResponseWriter, r *http.Request) {
	workspaceID := r.URL.Query().Get("workspace_id")
	channelID := r.URL.Query().Get("channel_id")
	threadRootID := r.URL.Query().Get("thread_root_id")

	if workspaceID == "" || channelID == "" || threadRootID == "" {
		http.Error(w, `{"error":"workspace_id, channel_id, thread_root_id are required"}`, http.StatusBadRequest)
		return
	}

	msgs, err := s.Store.GetThreads(r.Context(), workspaceID, channelID, threadRootID)
	if err != nil {
		http.Error(w, `{"error":"failed to fetch thread messages"}`, http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(msgs)
}
