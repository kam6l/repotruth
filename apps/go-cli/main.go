package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"

	"gopkg.in/yaml.v3"
)

const defaultAPIURL = "http://localhost:8000"

type client struct {
	baseURL string
	http    *http.Client
	json    bool
}

type repository struct {
	ID               string  `json:"id"`
	Name             string  `json:"name"`
	LocalPath        string  `json:"local_path"`
	CurrentVersionID *string `json:"current_version_id"`
}

type job struct {
	ID           string         `json:"id"`
	Status       string         `json:"status"`
	Progress     float64        `json:"progress"`
	Result       map[string]any `json:"result"`
	ErrorMessage *string        `json:"error_message"`
}

type evidence struct {
	FilePath      string  `json:"file_path"`
	QualifiedName *string `json:"qualified_name"`
	SymbolName    *string `json:"symbol_name"`
	StartLine     int     `json:"start_line"`
	EndLine       int     `json:"end_line"`
	CommitSHA     string  `json:"commit_sha"`
	FusedScore    float64 `json:"fused_score"`
}

type searchResponse struct {
	Evidence []evidence `json:"evidence"`
}

type citation struct {
	Valid    bool     `json:"valid"`
	Evidence evidence `json:"evidence"`
}

type askResponse struct {
	Answerability string     `json:"answerability"`
	Answer        string     `json:"answer"`
	Confidence    float64    `json:"confidence"`
	Citations     []citation `json:"citations"`
}

type config struct {
	APIURL string `json:"api_url"`
}

func main() {
	os.Exit(run(os.Args[1:], os.Stdout, os.Stderr))
}

func run(args []string, stdout, stderr io.Writer) int {
	global := flag.NewFlagSet("prooflayer", flag.ContinueOnError)
	global.SetOutput(stderr)
	apiURL := global.String("api-url", configuredAPIURL(), "ProofLayer API URL")
	jsonOutput := global.Bool("json", false, "emit machine-readable JSON")
	if err := global.Parse(args); err != nil {
		return 2
	}
	remaining := global.Args()
	if len(remaining) == 0 {
		usage(stderr)
		return 2
	}
	api := &client{
		baseURL: strings.TrimRight(*apiURL, "/"),
		http:    &http.Client{Timeout: 60 * time.Second},
		json:    *jsonOutput,
	}
	ctx := context.Background()
	var err error
	switch remaining[0] {
	case "init":
		err = initConfig(stdout)
	case "doctor":
		err = api.doctor(ctx, stdout)
	case "repo":
		err = api.repoCommand(ctx, remaining[1:], stdout)
	case "index":
		err = api.indexCommand(ctx, remaining[1:], stdout)
	case "search":
		err = api.searchCommand(ctx, remaining[1:], stdout)
	case "ask":
		err = api.askCommand(ctx, remaining[1:], stdout)
	case "pack":
		err = api.packCommand(ctx, remaining[1:], stdout)
	case "eval":
		err = api.evalCommand(ctx, remaining[1:], stdout)
	default:
		usage(stderr)
		return 2
	}
	if err != nil {
		fmt.Fprintln(stderr, "error:", err)
		return 1
	}
	return 0
}

func usage(w io.Writer) {
	fmt.Fprintln(w, `ProofLayer CLI

Usage:
  prooflayer [--api-url URL] [--json] init
  prooflayer [--api-url URL] [--json] doctor
  prooflayer [--api-url URL] [--json] repo add PATH
  prooflayer [--api-url URL] [--json] repo list
  prooflayer [--api-url URL] [--json] index [--wait] [--timeout 5m] REPOSITORY_ID
  prooflayer [--api-url URL] [--json] search --repository ID QUERY
  prooflayer [--api-url URL] [--json] ask --repository ID QUESTION
  prooflayer [--api-url URL] [--json] pack --repository ID [--budget 6000] [--limit 30] [--output FILE] OBJECTIVE
  prooflayer [--api-url URL] [--json] eval --repository ID PATH`)
}

func configuredAPIURL() string {
	if value := os.Getenv("PROOFLAYER_API_URL"); value != "" {
		return value
	}
	raw, err := os.ReadFile(filepath.Join(".prooflayer", "config.json"))
	if err != nil {
		return defaultAPIURL
	}
	var settings config
	if json.Unmarshal(raw, &settings) != nil || settings.APIURL == "" {
		return defaultAPIURL
	}
	return settings.APIURL
}

func initConfig(stdout io.Writer) error {
	dir := ".prooflayer"
	if err := os.MkdirAll(dir, 0o750); err != nil {
		return err
	}
	path := filepath.Join(dir, "config.json")
	if _, err := os.Stat(path); err == nil {
		fmt.Fprintln(stdout, path, "already exists")
		return nil
	}
	data, err := json.MarshalIndent(config{APIURL: defaultAPIURL}, "", "  ")
	if err != nil {
		return err
	}
	if err := os.WriteFile(path, append(data, '\n'), 0o600); err != nil {
		return err
	}
	fmt.Fprintln(stdout, "created", path)
	return nil
}

func (c *client) doctor(ctx context.Context, stdout io.Writer) error {
	var result map[string]string
	if err := c.request(ctx, http.MethodGet, "/health/ready", nil, &result); err != nil {
		return err
	}
	if c.json {
		return writeJSON(stdout, result)
	}
	fmt.Fprintln(stdout, "API, PostgreSQL, and Redis are ready.")
	return nil
}

func (c *client) repoCommand(ctx context.Context, args []string, stdout io.Writer) error {
	if len(args) == 0 {
		return errors.New("repo requires add or list")
	}
	switch args[0] {
	case "add":
		if len(args) != 2 {
			return errors.New("repo add requires a path")
		}
		var result repository
		if err := c.request(ctx, http.MethodPost, "/api/v1/repositories", map[string]string{"path": args[1]}, &result); err != nil {
			return err
		}
		if c.json {
			return writeJSON(stdout, result)
		}
		fmt.Fprintf(stdout, "Added %s (%s)\n", result.Name, result.ID)
	case "list":
		var result []repository
		if err := c.request(ctx, http.MethodGet, "/api/v1/repositories", nil, &result); err != nil {
			return err
		}
		if c.json {
			return writeJSON(stdout, result)
		}
		for _, item := range result {
			fmt.Fprintf(stdout, "%s\t%s\t%s\n", item.ID, item.Name, item.LocalPath)
		}
	default:
		return errors.New("repo requires add or list")
	}
	return nil
}

func (c *client) indexCommand(ctx context.Context, args []string, stdout io.Writer) error {
	flags := flag.NewFlagSet("index", flag.ContinueOnError)
	flags.SetOutput(io.Discard)
	wait := flags.Bool("wait", false, "wait for the indexing job to finish")
	timeout := flags.Duration("timeout", 5*time.Minute, "maximum wait time")
	if err := flags.Parse(args); err != nil {
		return err
	}
	if len(flags.Args()) != 1 {
		return errors.New("index requires a repository ID")
	}
	var result job
	path := "/api/v1/repositories/" + flags.Args()[0] + "/index"
	if err := c.request(ctx, http.MethodPost, path, map[string]any{}, &result); err != nil {
		return err
	}
	if *wait {
		if !c.json {
			fmt.Fprintf(stdout, "Queued indexing job %s; waiting for completion\n", result.ID)
		}
		completed, err := c.waitForJob(ctx, result.ID, *timeout, stdout)
		if err != nil {
			return err
		}
		if c.json {
			return writeJSON(stdout, completed)
		}
		fmt.Fprintf(stdout, "Indexing succeeded: job %s\n", completed.ID)
		return nil
	}
	if c.json {
		return writeJSON(stdout, result)
	}
	fmt.Fprintf(stdout, "Queued indexing job %s\n", result.ID)
	return nil
}

func (c *client) waitForJob(
	ctx context.Context,
	jobID string,
	timeout time.Duration,
	stdout io.Writer,
) (job, error) {
	if timeout <= 0 {
		return job{}, errors.New("index timeout must be positive")
	}
	waitContext, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()
	ticker := time.NewTicker(time.Second)
	defer ticker.Stop()
	lastProgress := -1.0
	for {
		var current job
		if err := c.request(
			waitContext,
			http.MethodGet,
			"/api/v1/jobs/"+jobID,
			nil,
			&current,
		); err != nil {
			return job{}, err
		}
		switch current.Status {
		case "succeeded":
			return current, nil
		case "failed":
			message := "indexing job failed"
			if current.ErrorMessage != nil && *current.ErrorMessage != "" {
				message += ": " + *current.ErrorMessage
			}
			return job{}, errors.New(message)
		}
		if !c.json && current.Progress != lastProgress {
			fmt.Fprintf(stdout, "Indexing %s: %.0f%%\n", current.Status, current.Progress*100)
			lastProgress = current.Progress
		}
		select {
		case <-waitContext.Done():
			return job{}, fmt.Errorf("wait for indexing job: %w", waitContext.Err())
		case <-ticker.C:
		}
	}
}

func (c *client) searchCommand(ctx context.Context, args []string, stdout io.Writer) error {
	flags := flag.NewFlagSet("search", flag.ContinueOnError)
	flags.SetOutput(io.Discard)
	repositoryID := flags.String("repository", "", "repository ID")
	if err := flags.Parse(args); err != nil {
		return err
	}
	query := strings.Join(flags.Args(), " ")
	if *repositoryID == "" || query == "" {
		return errors.New("search requires --repository ID and a query")
	}
	result, err := c.search(ctx, *repositoryID, query)
	if err != nil {
		return err
	}
	if c.json {
		return writeJSON(stdout, result)
	}
	for _, item := range result.Evidence {
		name := ""
		if item.QualifiedName != nil {
			name = *item.QualifiedName
		}
		fmt.Fprintf(stdout, "%.5f\t%s:%d-%d\t%s\t%s\n", item.FusedScore, item.FilePath, item.StartLine, item.EndLine, name, item.CommitSHA)
	}
	return nil
}

func (c *client) search(ctx context.Context, repositoryID, query string) (searchResponse, error) {
	var result searchResponse
	err := c.request(ctx, http.MethodPost, "/api/v1/search", map[string]any{
		"repository_id": repositoryID,
		"query":         query,
		"limit":         10,
	}, &result)
	return result, err
}

func (c *client) askCommand(ctx context.Context, args []string, stdout io.Writer) error {
	flags := flag.NewFlagSet("ask", flag.ContinueOnError)
	flags.SetOutput(io.Discard)
	repositoryID := flags.String("repository", "", "repository ID")
	if err := flags.Parse(args); err != nil {
		return err
	}
	question := strings.Join(flags.Args(), " ")
	if *repositoryID == "" || question == "" {
		return errors.New("ask requires --repository ID and a question")
	}
	var result askResponse
	if err := c.request(ctx, http.MethodPost, "/api/v1/ask", map[string]any{
		"repository_id": *repositoryID,
		"question":      question,
	}, &result); err != nil {
		return err
	}
	if c.json {
		return writeJSON(stdout, result)
	}
	fmt.Fprintf(stdout, "%s\nStatus: %s; confidence: %.2f\n", result.Answer, result.Answerability, result.Confidence)
	for _, item := range result.Citations {
		fmt.Fprintf(stdout, "  [%t] %s:%d-%d @ %s\n", item.Valid, item.Evidence.FilePath, item.Evidence.StartLine, item.Evidence.EndLine, item.Evidence.CommitSHA)
	}
	return nil
}

func (c *client) packCommand(ctx context.Context, args []string, stdout io.Writer) error {
	flags := flag.NewFlagSet("pack", flag.ContinueOnError)
	flags.SetOutput(io.Discard)
	repositoryID := flags.String("repository", "", "repository ID")
	tokenBudget := flags.Int("budget", 6000, "approximate context token budget")
	limit := flags.Int("limit", 30, "maximum retrieval candidates")
	output := flags.String("output", "", "write Markdown capsule to a new file")
	if err := flags.Parse(args); err != nil {
		return err
	}
	objective := strings.Join(flags.Args(), " ")
	if *repositoryID == "" || objective == "" {
		return errors.New("pack requires --repository ID and an objective")
	}
	if *tokenBudget < 512 || *tokenBudget > 128000 {
		return errors.New("pack budget must be between 512 and 128000")
	}
	if *limit < 1 || *limit > 50 {
		return errors.New("pack limit must be between 1 and 50")
	}
	if c.json && *output != "" {
		return errors.New("pack --output cannot be combined with --json")
	}

	var result map[string]any
	if err := c.request(ctx, http.MethodPost, "/api/v1/context-packs", map[string]any{
		"repository_id": *repositoryID,
		"objective":     objective,
		"token_budget":  *tokenBudget,
		"limit":         *limit,
	}, &result); err != nil {
		return err
	}
	if c.json {
		return writeJSON(stdout, result)
	}
	markdown, ok := result["markdown"].(string)
	if !ok || markdown == "" {
		return errors.New("context-pack response did not contain Markdown")
	}
	capsuleID, _ := result["capsule_id"].(string)
	if *output != "" {
		if err := writeNewFile(*output, markdown); err != nil {
			return err
		}
		fmt.Fprintf(stdout, "Wrote evidence capsule %s to %s\n", capsuleID, *output)
		return nil
	}
	_, err := fmt.Fprintln(stdout, markdown)
	return err
}

func writeNewFile(path, content string) error {
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	if err != nil {
		return fmt.Errorf("create output file: %w", err)
	}
	defer file.Close()
	if _, err := io.WriteString(file, content); err != nil {
		return fmt.Errorf("write output file: %w", err)
	}
	if !strings.HasSuffix(content, "\n") {
		if _, err := io.WriteString(file, "\n"); err != nil {
			return fmt.Errorf("finish output file: %w", err)
		}
	}
	return nil
}

type evaluationPack struct {
	Name  string           `yaml:"name"`
	Cases []evaluationCase `yaml:"cases"`
}

type evaluationCase struct {
	ID               string   `yaml:"id"`
	Question         string   `yaml:"question"`
	ExpectedFiles    []string `yaml:"expected_files"`
	ExpectedSymbols  []string `yaml:"expected_symbols"`
	ExpectedBehavior string   `yaml:"expected_behavior"`
}

type evaluationReport struct {
	Name                string  `json:"name"`
	Cases               int     `json:"cases"`
	ExpectedFileHitRate float64 `json:"expected_file_hit_rate"`
	ExpectedSymbolRate  float64 `json:"expected_symbol_hit_rate"`
	CorrectAbstainRate  float64 `json:"correct_abstention_rate"`
	Passed              bool    `json:"passed"`
}

func (c *client) evalCommand(ctx context.Context, args []string, stdout io.Writer) error {
	flags := flag.NewFlagSet("eval", flag.ContinueOnError)
	flags.SetOutput(io.Discard)
	repositoryID := flags.String("repository", "", "repository ID")
	if err := flags.Parse(args); err != nil {
		return err
	}
	if *repositoryID == "" || len(flags.Args()) != 1 {
		return errors.New("eval requires --repository ID and one pack file")
	}
	raw, err := os.ReadFile(flags.Args()[0])
	if err != nil {
		return err
	}
	var pack evaluationPack
	if err := yaml.Unmarshal(raw, &pack); err != nil {
		return fmt.Errorf("parse evaluation pack: %w", err)
	}
	report, err := c.evaluate(ctx, *repositoryID, pack)
	if err != nil {
		return err
	}
	if c.json {
		return writeJSON(stdout, report)
	}
	fmt.Fprintf(stdout, "Evaluation: %s (%d cases)\n", report.Name, report.Cases)
	fmt.Fprintf(stdout, "Expected-file hit rate: %.3f\n", report.ExpectedFileHitRate)
	fmt.Fprintf(stdout, "Expected-symbol hit rate: %.3f\n", report.ExpectedSymbolRate)
	fmt.Fprintf(stdout, "Correct abstention rate: %.3f\n", report.CorrectAbstainRate)
	if !report.Passed {
		return errors.New("evaluation quality gate failed")
	}
	return nil
}

func (c *client) evaluate(ctx context.Context, repositoryID string, pack evaluationPack) (evaluationReport, error) {
	var fileExpected, fileHits, symbolExpected, symbolHits, abstainExpected, abstainHits int
	for _, item := range pack.Cases {
		result, err := c.search(ctx, repositoryID, item.Question)
		if err != nil {
			return evaluationReport{}, err
		}
		for _, expected := range item.ExpectedFiles {
			fileExpected++
			if evidenceHasFile(result.Evidence, expected) {
				fileHits++
			}
		}
		for _, expected := range item.ExpectedSymbols {
			symbolExpected++
			if evidenceHasSymbol(result.Evidence, expected) {
				symbolHits++
			}
		}
		if item.ExpectedBehavior == "abstain" {
			abstainExpected++
			if len(result.Evidence) == 0 {
				abstainHits++
			}
		}
	}
	report := evaluationReport{
		Name:                pack.Name,
		Cases:               len(pack.Cases),
		ExpectedFileHitRate: ratio(fileHits, fileExpected),
		ExpectedSymbolRate:  ratio(symbolHits, symbolExpected),
		CorrectAbstainRate:  ratio(abstainHits, abstainExpected),
	}
	report.Passed = report.ExpectedFileHitRate >= 0.8 &&
		report.ExpectedSymbolRate >= 0.8 &&
		report.CorrectAbstainRate >= 1.0
	return report, nil
}

func evidenceHasFile(items []evidence, expected string) bool {
	for _, item := range items {
		if filepath.ToSlash(item.FilePath) == filepath.ToSlash(expected) {
			return true
		}
	}
	return false
}

func evidenceHasSymbol(items []evidence, expected string) bool {
	for _, item := range items {
		if item.SymbolName != nil && *item.SymbolName == expected {
			return true
		}
		if item.QualifiedName != nil && *item.QualifiedName == expected {
			return true
		}
	}
	return false
}

func ratio(numerator, denominator int) float64 {
	if denominator == 0 {
		return 1
	}
	return float64(numerator) / float64(denominator)
}

func (c *client) request(ctx context.Context, method, path string, payload, target any) error {
	var body io.Reader
	if payload != nil {
		raw, err := json.Marshal(payload)
		if err != nil {
			return err
		}
		body = bytes.NewReader(raw)
	}
	request, err := http.NewRequestWithContext(ctx, method, c.baseURL+path, body)
	if err != nil {
		return err
	}
	if payload != nil {
		request.Header.Set("Content-Type", "application/json")
	}
	response, err := c.http.Do(request)
	if err != nil {
		return err
	}
	defer response.Body.Close()
	raw, err := io.ReadAll(io.LimitReader(response.Body, 10<<20))
	if err != nil {
		return err
	}
	if response.StatusCode < 200 || response.StatusCode >= 300 {
		return fmt.Errorf("API %s: %s", response.Status, strings.TrimSpace(string(raw)))
	}
	if target == nil || len(raw) == 0 {
		return nil
	}
	return json.Unmarshal(raw, target)
}

func writeJSON(w io.Writer, value any) error {
	encoder := json.NewEncoder(w)
	encoder.SetIndent("", "  ")
	return encoder.Encode(value)
}
