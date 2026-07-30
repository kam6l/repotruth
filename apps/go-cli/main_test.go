package main

import (
	"bytes"
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"testing"
)

func TestRatioWithNoExpectedCases(t *testing.T) {
	if got := ratio(0, 0); got != 1 {
		t.Fatalf("ratio(0, 0) = %v, want 1", got)
	}
}

func TestEvidenceMatching(t *testing.T) {
	symbol := "auth.RotateRefreshToken"
	items := []evidence{{
		FilePath:      "internal/auth/token.go",
		QualifiedName: &symbol,
	}}
	if !evidenceHasFile(items, "internal/auth/token.go") {
		t.Fatal("expected file match")
	}
	if !evidenceHasSymbol(items, symbol) {
		t.Fatal("expected symbol match")
	}
}

func TestMissingCommandIsUsageError(t *testing.T) {
	var stdout, stderr bytes.Buffer
	if code := run(nil, &stdout, &stderr); code != 2 {
		t.Fatalf("run(nil) = %d, want 2", code)
	}
}

func TestEnvironmentOverridesConfiguredAPIURL(t *testing.T) {
	t.Setenv("PROOFLAYER_API_URL", "http://127.0.0.1:9876")
	if got := configuredAPIURL(); got != "http://127.0.0.1:9876" {
		t.Fatalf("configuredAPIURL() = %q", got)
	}
}

func TestPackCommandPrintsPortableMarkdown(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost || r.URL.Path != "/api/v1/context-packs" {
			t.Errorf("unexpected request %s %s", r.Method, r.URL.Path)
			http.Error(w, "unexpected request", http.StatusBadRequest)
			return
		}
		var payload map[string]any
		if err := json.NewDecoder(r.Body).Decode(&payload); err != nil {
			t.Error(err)
			http.Error(w, "bad request", http.StatusBadRequest)
			return
		}
		if payload["objective"] != "explain authentication" {
			t.Errorf("objective = %v", payload["objective"])
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{
			"schema_version":"1.0-draft",
			"capsule_id":"abc",
			"estimated_tokens":120,
			"truncated":false,
			"markdown":"# Evidence capsule"
		}`))
	}))
	defer server.Close()

	api := &client{baseURL: server.URL, http: server.Client()}
	var stdout bytes.Buffer
	err := api.packCommand(
		context.Background(),
		[]string{"--repository", "repo-id", "--budget", "2000", "explain", "authentication"},
		&stdout,
	)
	if err != nil {
		t.Fatal(err)
	}
	if got := stdout.String(); got != "# Evidence capsule\n" {
		t.Fatalf("output = %q", got)
	}
}

func TestIndexWaitReturnsOnlyAfterSuccessfulJob(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		switch {
		case r.Method == http.MethodPost && r.URL.Path == "/api/v1/repositories/repo-id/index":
			_, _ = w.Write([]byte(`{"id":"job-id","status":"queued","progress":0}`))
		case r.Method == http.MethodGet && r.URL.Path == "/api/v1/jobs/job-id":
			_, _ = w.Write([]byte(`{"id":"job-id","status":"succeeded","progress":1}`))
		default:
			http.Error(w, "unexpected request", http.StatusBadRequest)
		}
	}))
	defer server.Close()

	api := &client{baseURL: server.URL, http: server.Client()}
	var stdout bytes.Buffer
	if err := api.indexCommand(
		context.Background(),
		[]string{"--wait", "repo-id"},
		&stdout,
	); err != nil {
		t.Fatal(err)
	}
	expected := "Queued indexing job job-id; waiting for completion\n" +
		"Indexing succeeded: job job-id\n"
	if got := stdout.String(); got != expected {
		t.Fatalf("output = %q", got)
	}
}

func TestWriteNewFileRefusesToOverwrite(t *testing.T) {
	path := filepath.Join(t.TempDir(), "capsule.md")
	if err := writeNewFile(path, "first"); err != nil {
		t.Fatal(err)
	}
	if err := writeNewFile(path, "second"); err == nil {
		t.Fatal("expected existing output file to be preserved")
	}
}
