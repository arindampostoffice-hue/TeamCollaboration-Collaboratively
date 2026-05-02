package main

import (
	"context"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"cloud.google.com/go/spanner"
	"github.com/go-chi/chi/v5"
	"github.com/synergy-platform/services/channel-service/handlers"
	"github.com/synergy-platform/services/channel-service/internal"
)

func main() {
	logger := slog.New(slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{Level: slog.LevelInfo}))
	slog.SetDefault(logger)

	port := os.Getenv("PORT")
	if port == "" {
		port = "8081"
	}

	projectID := os.Getenv("PROJECT_ID")
	if projectID == "" {
		projectID = "antigravity-495105"
	}

	spannerInstance := os.Getenv("SPANNER_INSTANCE")
	if spannerInstance == "" {
		spannerInstance = "synergy-instance"
	}

	spannerDB := os.Getenv("SPANNER_DATABASE")
	if spannerDB == "" {
		spannerDB = "synergy-work-graph"
	}

	redisAddr := os.Getenv("REDIS_ADDR")
	if redisAddr == "" {
		redisAddr = "localhost:6379"
	}

	ctx := context.Background()

	// Initialize Spanner Client
	dbURI := fmt.Sprintf("projects/%s/instances/%s/databases/%s", projectID, spannerInstance, spannerDB)
	spClient, err := spanner.NewClient(ctx, dbURI)
	var spStore *internal.SpannerStore
	if err == nil {
		spStore = internal.NewSpannerStore(spClient)
		defer spClient.Close()
	} else {
		slog.Warn("spanner client not connected; initializing fallback for dev", "err", err)
	}

	// Initialize Pub/Sub Publisher
	pubsubTopic := os.Getenv("PUBSUB_TOPIC")
	if pubsubTopic == "" {
		pubsubTopic = "work-graph-events"
	}
	pubPublisher, err := internal.NewPubSubPublisher(ctx, projectID, pubsubTopic)
	if err != nil {
		slog.Warn("pub/sub publisher not connected; running without publishing events", "err", err)
	}

	// Initialize Redis Presence Tracker
	redisTracker := internal.NewRedisTracker(redisAddr)

	srvHandler := handlers.NewServer(spStore, pubPublisher, redisTracker)

	r := chi.NewRouter()

	// Health and Readiness
	r.Get("/healthz", func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
		w.Write([]byte(`{"status":"ok"}`))
	})
	r.Get("/readyz", func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
		w.Write([]byte(`{"status":"ready"}`))
	})

	// WebSocket handler
	r.Get("/ws/channels/{id}", srvHandler.ServeWebSocket)

	// REST handlers
	r.Post("/channels/{id}/messages", srvHandler.SendMessage)
	r.Get("/channels/{id}/messages", srvHandler.GetMessages)
	r.Get("/threads", srvHandler.GetThreads)

	srv := &http.Server{
		Addr:         ":" + port,
		Handler:      r,
		ReadTimeout:  15 * time.Second,
		WriteTimeout: 15 * time.Second,
		IdleTimeout:  120 * time.Second,
	}

	go func() {
		slog.Info("channel-service starting", "port", port)
		if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			slog.Error("server error", "err", err)
			os.Exit(1)
		}
	}()

	quit := make(chan os.Signal, 1)
	signal.Notify(quit, syscall.SIGINT, syscall.SIGTERM)
	<-quit

	slog.Info("shutting down gracefully")
	shutdownCtx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	srv.Shutdown(shutdownCtx)
}
