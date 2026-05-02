package internal

import "time"

func GenTimeID() int64 {
	return time.Now().UnixNano()
}
