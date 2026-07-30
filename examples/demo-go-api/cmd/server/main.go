package main

import (
	"encoding/json"
	"net/http"
	"os"
)

type config struct {
	APIKey string
}

func requireAPIKey(next http.Handler, expected string) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("X-API-Key") != expected {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return
		}
		next.ServeHTTP(w, r)
	})
}

func healthHandler(w http.ResponseWriter, _ *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(map[string]string{"status": "ok"})
}

func routes(cfg config) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("/admin/health", healthHandler)
	return requireAPIKey(mux, cfg.APIKey)
}

func main() {
	cfg := config{APIKey: os.Getenv("DEMO_API_KEY")}
	_ = http.ListenAndServe(":8080", routes(cfg))
}
