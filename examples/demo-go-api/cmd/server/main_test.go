package main

import (
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestHealthRequiresAPIKey(t *testing.T) {
	request := httptest.NewRequest(http.MethodGet, "/admin/health", nil)
	response := httptest.NewRecorder()
	routes(config{APIKey: "demo"}).ServeHTTP(response, request)
	if response.Code != http.StatusUnauthorized {
		t.Fatalf("status = %d, want %d", response.Code, http.StatusUnauthorized)
	}
}
