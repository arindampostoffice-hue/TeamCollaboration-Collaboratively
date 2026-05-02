package handlers

import (
	"log/slog"
	"net/http"
	"sync"

	"github.com/go-chi/chi/v5"
	"github.com/gorilla/websocket"
)

var upgrader = websocket.Upgrader{
	CheckOrigin: func(r *http.Request) bool {
		return true
	},
}

type Client struct {
	conn *websocket.Conn
	send chan []byte
}

type ChannelManager struct {
	sync.RWMutex
	channels map[string]map[*Client]bool
}

func NewChannelManager() *ChannelManager {
	return &ChannelManager{
		channels: make(map[string]map[*Client]bool),
	}
}

func (cm *ChannelManager) Register(channelID string, client *Client) {
	cm.Lock()
	defer cm.Unlock()
	if cm.channels[channelID] == nil {
		cm.channels[channelID] = make(map[*Client]bool)
	}
	cm.channels[channelID][client] = true
}

func (cm *ChannelManager) Unregister(channelID string, client *Client) {
	cm.Lock()
	defer cm.Unlock()
	if clients, exists := cm.channels[channelID]; exists {
		delete(clients, client)
		close(client.send)
		if len(clients) == 0 {
			delete(cm.channels, channelID)
		}
	}
}

func (cm *ChannelManager) Broadcast(channelID string, message []byte) {
	cm.RLock()
	defer cm.RUnlock()
	if clients, exists := cm.channels[channelID]; exists {
		for client := range clients {
			select {
			case client.send <- message:
			default:
				// If the buffer is full, disconnect the client
				close(client.send)
				delete(clients, client)
			}
		}
	}
}

var GlobalManager = NewChannelManager()

func (s *Server) ServeWebSocket(w http.ResponseWriter, r *http.Request) {
	channelID := chi.URLParam(r, "id")
	if channelID == "" {
		http.Error(w, `{"error":"channel_id is required"}`, http.StatusBadRequest)
		return
	}

	conn, err := upgrader.Upgrade(w, r, nil)
	if err != nil {
		slog.Error("failed to upgrade websocket", "err", err)
		return
	}

	client := &Client{
		conn: conn,
		send: make(chan []byte, 256),
	}

	GlobalManager.Register(channelID, client)

	// Start sending messages to the client in the background
	go func() {
		defer func() {
			conn.Close()
		}()
		for message := range client.send {
			if err := conn.WriteMessage(websocket.TextMessage, message); err != nil {
				return
			}
		}
	}()

	// Listen for inbound messages or closure
	defer func() {
		GlobalManager.Unregister(channelID, client)
	}()

	for {
		_, _, err := conn.ReadMessage()
		if err != nil {
			break
		}
		// Inbound messages can be processed or simply ignored for our real-time message delivery
	}
}
