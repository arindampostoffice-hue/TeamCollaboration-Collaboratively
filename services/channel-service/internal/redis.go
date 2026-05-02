package internal

import (
	"context"
	"fmt"
	"time"

	"github.com/redis/go-redis/v9"
)

type RedisTracker struct {
	client *redis.Client
}

func NewRedisTracker(addr string) *RedisTracker {
	rdb := redis.NewClient(&redis.Options{
		Addr: addr,
	})
	return &RedisTracker{client: rdb}
}

func (r *RedisTracker) TrackPresence(ctx context.Context, userID string) error {
	key := fmt.Sprintf("presence:%s", userID)
	return r.client.Set(ctx, key, "active", 30*time.Second).Err()
}

func (r *RedisTracker) GetPresence(ctx context.Context, userID string) (string, error) {
	key := fmt.Sprintf("presence:%s", userID)
	val, err := r.client.Get(ctx, key).Result()
	if err == redis.Nil {
		return "offline", nil
	}
	return val, err
}
