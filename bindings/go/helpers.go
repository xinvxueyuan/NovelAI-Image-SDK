package novelai

import (
	"encoding/json"
	"fmt"
	"runtime"
	"unsafe"
)

func runtimeKeepAlive(value any) { runtime.KeepAlive(value) }

func decodeError(value *buffer) error {
	bytes := unsafe.Slice(value.data, int(value.len))
	copyOf := make([]byte, len(bytes))
	copy(copyOf, bytes)
	fnFreeBuffer(value)
	var decoded struct {
		Error *Error `json:"error"`
	}
	if err := json.Unmarshal(copyOf, &decoded); err != nil || decoded.Error == nil {
		return fmt.Errorf("novelai: the native library returned an unreadable error")
	}
	return decoded.Error
}

func asError(err error, target **Error) bool {
	failure, ok := err.(*Error)
	if ok {
		*target = failure
	}
	return ok
}
