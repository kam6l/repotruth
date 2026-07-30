"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";

type Repository = {
  id: string;
  name: string;
  local_path: string;
  current_ref: string | null;
  current_version_id: string | null;
};

type ContextPack = {
  capsule_id: string;
  estimated_tokens: number;
  verified_count: number;
  duplicate_count: number;
  budget_omitted_count: number;
  truncated: boolean;
  markdown: string;
};

const apiURL =
  process.env.NEXT_PUBLIC_PROOFLAYER_API_URL ?? "http://localhost:8000";

async function loadRepositories(): Promise<Repository[]> {
  const response = await fetch(`${apiURL}/api/v1/repositories`);
  if (!response.ok) {
    throw new Error(`API returned ${response.status}`);
  }
  return response.json() as Promise<Repository[]>;
}

async function buildContextPack(input: {
  repositoryId: string;
  objective: string;
  tokenBudget: number;
}): Promise<ContextPack> {
  const response = await fetch(`${apiURL}/api/v1/context-packs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      repository_id: input.repositoryId,
      objective: input.objective,
      token_budget: input.tokenBudget,
      limit: 30,
    }),
  });
  if (!response.ok) {
    throw new Error(`API returned ${response.status}`);
  }
  return response.json() as Promise<ContextPack>;
}

export default function Home() {
  const [repositoryId, setRepositoryId] = useState("");
  const [objective, setObjective] = useState("");
  const [tokenBudget, setTokenBudget] = useState(6000);
  const repositories = useQuery({
    queryKey: ["repositories"],
    queryFn: loadRepositories,
  });
  const contextPack = useMutation({ mutationFn: buildContextPack });
  const selectedRepository = repositoryId || repositories.data?.[0]?.id || "";

  function submitContextPack(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedRepository || !objective.trim()) {
      return;
    }
    contextPack.mutate({
      repositoryId: selectedRepository,
      objective: objective.trim(),
      tokenBudget,
    });
  }

  async function copyContextPack() {
    if (contextPack.data) {
      await navigator.clipboard.writeText(contextPack.data.markdown);
    }
  }

  function downloadContextPack() {
    if (!contextPack.data) {
      return;
    }
    const blob = new Blob([contextPack.data.markdown], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `prooflayer-${contextPack.data.capsule_id.slice(0, 12)}.md`;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <main>
      <header className="topbar">
        <a className="brand" href="#top" aria-label="ProofLayer home">
          <span className="brandMark" aria-hidden="true">
            P
          </span>
          <span>ProofLayer</span>
        </a>
        <span className="status">
          <span className="statusDot" aria-hidden="true" />
          local-first
        </span>
      </header>

      <section className="hero" id="top">
        <div>
          <p className="eyebrow">Evidence infrastructure for code and research</p>
          <h1>Answers that show their work.</h1>
          <p className="lede">
            Query code at an immutable commit, inspect exact source lines, and
            measure retrieval quality before your agents rely on it.
          </p>
        </div>
        <div className="claimCard">
          <p className="claimLabel">Verification contract</p>
          <p className="claim">Every technical claim either cites valid evidence or abstains.</p>
          <div className="claimMeta">
            <span>commit aware</span>
            <span>line exact</span>
            <span>hash verified</span>
          </div>
        </div>
      </section>

      <section className="workspace" aria-labelledby="repositories-title">
        <div className="sectionHeading">
          <div>
            <p className="eyebrow">Workspace</p>
            <h2 id="repositories-title">Repositories</h2>
          </div>
          <button type="button" onClick={() => void repositories.refetch()}>
            Refresh
          </button>
        </div>

        {repositories.isPending ? <p className="notice">Loading indexed repositories…</p> : null}
        {repositories.isError ? (
          <p className="notice error">
            The API is not ready. Start the Compose stack, then refresh.
          </p>
        ) : null}
        {repositories.data?.length === 0 ? (
          <div className="empty">
            <p>No repositories registered yet.</p>
            <code>prooflayer repo add /workspace/your-repository</code>
          </div>
        ) : null}
        {repositories.data && repositories.data.length > 0 ? (
          <div className="tableWrap">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Ref</th>
                  <th>Index</th>
                  <th>Repository ID</th>
                </tr>
              </thead>
              <tbody>
                {repositories.data.map((repository) => (
                  <tr key={repository.id}>
                    <td>
                      <strong>{repository.name}</strong>
                      <small>{repository.local_path}</small>
                    </td>
                    <td>{repository.current_ref ?? "—"}</td>
                    <td>
                      <span className={repository.current_version_id ? "badge ready" : "badge"}>
                        {repository.current_version_id ? "evidence ready" : "not indexed"}
                      </span>
                    </td>
                    <td>
                      <code>{repository.id}</code>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>

      <section className="capsule" aria-labelledby="capsule-title">
        <div className="capsuleIntro">
          <p className="eyebrow">Local context compiler</p>
          <h2 id="capsule-title">Build an evidence capsule</h2>
          <p>
            Spend local compute on retrieval and verification, then give any model only the
            commit-pinned source it needs. No model account is required to build the capsule.
          </p>
        </div>
        <form className="capsuleForm" onSubmit={submitContextPack}>
          <label>
            Repository
            <select
              value={selectedRepository}
              onChange={(event) => setRepositoryId(event.target.value)}
              disabled={!repositories.data?.length}
            >
              {repositories.data?.map((repository) => (
                <option key={repository.id} value={repository.id}>
                  {repository.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Objective
            <textarea
              value={objective}
              onChange={(event) => setObjective(event.target.value)}
              placeholder="Explain how repository access is restricted and cite the enforcement code."
              rows={4}
              maxLength={8000}
              required
            />
          </label>
          <label>
            Approximate token budget
            <input
              type="number"
              min={512}
              max={128000}
              step={256}
              value={tokenBudget}
              onChange={(event) => setTokenBudget(Number(event.target.value))}
            />
          </label>
          <button
            type="submit"
            disabled={!selectedRepository || !objective.trim() || contextPack.isPending}
          >
            {contextPack.isPending ? "Verifying…" : "Build capsule"}
          </button>
          {contextPack.isError ? (
            <p className="notice error">The capsule could not be built. Confirm the repository is indexed.</p>
          ) : null}
        </form>
        {contextPack.data ? (
          <div className="capsuleResult" aria-live="polite">
            <div className="capsuleSummary">
              <span>{contextPack.data.verified_count} verified</span>
              <span>{contextPack.data.estimated_tokens} estimated tokens</span>
              <span>{contextPack.data.duplicate_count} overlaps removed</span>
              <span>{contextPack.data.budget_omitted_count} omitted by budget</span>
            </div>
            <pre>{contextPack.data.markdown}</pre>
            <div className="capsuleActions">
              <button type="button" onClick={() => void copyContextPack()}>
                Copy Markdown
              </button>
              <button type="button" className="secondary" onClick={downloadContextPack}>
                Download
              </button>
            </div>
          </div>
        ) : null}
      </section>

      <section className="principles" aria-label="Platform principles">
        <article>
          <span>01</span>
          <h3>Evidence before eloquence</h3>
          <p>Source excerpts remain tied to a path, line range, content hash, and commit.</p>
        </article>
        <article>
          <span>02</span>
          <h3>Useful without a model</h3>
          <p>Lexical search, symbol navigation, and citation checks run entirely locally.</p>
        </article>
        <article>
          <span>03</span>
          <h3>Quality is testable</h3>
          <p>Portable evaluation packs turn retrieval regressions into a CI failure.</p>
        </article>
      </section>
    </main>
  );
}
