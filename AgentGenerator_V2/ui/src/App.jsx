import React, { useEffect, useState } from "react";

import {
  applyAgentFix,
  createBuild,
  createFork,
  getAgentReply,
  getProject,
  getProjects,
  sendManagerChat,
} from "./api.js";

const emptyFileState = { name: "", text: "" };

function App() {
  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [selectedProject, setSelectedProject] = useState(null);
  const [buildForm, setBuildForm] = useState({ client_request: "", requirements_name: "", requirements_text: "" });
  const [forkForm, setForkForm] = useState({
    parent_project_id: "",
    client_request: "",
    requirements_name: "",
    requirements_text: "",
  });
  const [managerIssue, setManagerIssue] = useState("");
  const [managerFile, setManagerFile] = useState(emptyFileState);
  const [managerResult, setManagerResult] = useState(null);
  const [agentId, setAgentId] = useState("");
  const [agentIssue, setAgentIssue] = useState("");
  const [agentReply, setAgentReply] = useState("");
  const [agentFixResult, setAgentFixResult] = useState(null);
  const [globalError, setGlobalError] = useState("");
  const [isBusy, setIsBusy] = useState(false);

  useEffect(() => {
    refreshProjects();
  }, []);

  useEffect(() => {
    if (!selectedProjectId) {
      setSelectedProject(null);
      setAgentId("");
      return;
    }
    refreshSelectedProject(selectedProjectId);
  }, [selectedProjectId]);

  async function refreshProjects(preferredProjectId = "") {
    try {
      setGlobalError("");
      const data = await getProjects();
      const items = data.projects || [];
      setProjects(items);
      const nextId = preferredProjectId || selectedProjectId || (items[0] ? items[0].project_id : "");
      if (nextId) {
        setSelectedProjectId(nextId);
      }
    } catch (error) {
      setGlobalError(error.message);
    }
  }

  async function refreshSelectedProject(projectId) {
    try {
      setGlobalError("");
      const data = await getProject(projectId);
      setSelectedProject(data.project);
      setForkForm((current) => ({ ...current, parent_project_id: data.project.project_id }));
      if (!agentId && data.project.agents?.length) {
        setAgentId(data.project.agents[0].agent_id);
      }
    } catch (error) {
      setGlobalError(error.message);
    }
  }

  function handleFileLoad(event, setter, formSetter = null) {
    const file = event.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const text = String(reader.result || "");
      setter({ name: file.name, text });
      if (formSetter) {
        formSetter((current) => ({
          ...current,
          requirements_name: file.name,
          requirements_text: text,
        }));
      }
    };
    reader.readAsText(file);
  }

  async function handleBuildSubmit(event) {
    event.preventDefault();
    try {
      setIsBusy(true);
      setGlobalError("");
      const data = await createBuild(buildForm);
      setBuildForm({ client_request: "", requirements_name: "", requirements_text: "" });
      setProjects((current) => {
        const others = current.filter((item) => item.project_id !== data.project.project_id);
        return [data.project, ...others];
      });
      setSelectedProjectId(data.project.project_id);
      setSelectedProject(data.project);
    } catch (error) {
      setGlobalError(error.message);
    } finally {
      setIsBusy(false);
    }
  }

  async function handleForkSubmit(event) {
    event.preventDefault();
    try {
      setIsBusy(true);
      setGlobalError("");
      const data = await createFork(forkForm);
      setForkForm((current) => ({
        ...current,
        client_request: "",
        requirements_name: "",
        requirements_text: "",
      }));
      setProjects((current) => {
        const others = current.filter((item) => item.project_id !== data.project.project_id);
        return [data.project, ...others];
      });
      setSelectedProjectId(data.project.project_id);
      setSelectedProject(data.project);
    } catch (error) {
      setGlobalError(error.message);
    } finally {
      setIsBusy(false);
    }
  }

  async function handleManagerChat(event) {
    event.preventDefault();
    if (!selectedProject) return;
    try {
      setIsBusy(true);
      setGlobalError("");
      const data = await sendManagerChat(selectedProject.project_id, {
        issue: managerIssue,
        requirements_name: managerFile.name,
        requirements_text: managerFile.text,
      });
      setManagerResult(data.result);
      setSelectedProject(data.project);
      setManagerIssue("");
      setManagerFile(emptyFileState);
      await refreshProjects(selectedProject.project_id);
    } catch (error) {
      setGlobalError(error.message);
    } finally {
      setIsBusy(false);
    }
  }

  async function handleAgentReply(event) {
    event.preventDefault();
    if (!selectedProject || !agentId) return;
    try {
      setIsBusy(true);
      setGlobalError("");
      const data = await getAgentReply(selectedProject.project_id, agentId, { issue: agentIssue });
      setAgentReply(data.reply || "");
    } catch (error) {
      setGlobalError(error.message);
    } finally {
      setIsBusy(false);
    }
  }

  async function handleAgentFix() {
    if (!selectedProject || !agentId || !agentIssue.trim()) return;
    try {
      setIsBusy(true);
      setGlobalError("");
      const data = await applyAgentFix(selectedProject.project_id, agentId, { issue: agentIssue });
      setAgentFixResult(data.result);
      setSelectedProject(data.project);
      await refreshProjects(selectedProject.project_id);
    } catch (error) {
      setGlobalError(error.message);
    } finally {
      setIsBusy(false);
    }
  }

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <p className="eyebrow">Agent Generator</p>
          <h1>Project cockpit</h1>
          <p className="lede">A browser view over your manager, agents, builds, forks, and repair loops.</p>
        </div>

        <section className="panel project-list-panel">
          <div className="panel-header">
            <h2>Projects</h2>
            <button className="ghost-button" type="button" onClick={() => refreshProjects(selectedProjectId)}>
              Refresh
            </button>
          </div>
          <div className="project-list">
            {projects.map((project) => (
              <button
                key={project.project_id}
                type="button"
                className={`project-chip ${selectedProjectId === project.project_id ? "is-active" : ""}`}
                onClick={() => setSelectedProjectId(project.project_id)}
              >
                <span className="project-chip-title">{project.project_id}</span>
                <span className="project-chip-meta">{project.run_status || "unknown"}</span>
              </button>
            ))}
            {!projects.length ? <p className="empty-state">No projects yet. Start with a build on the right.</p> : null}
          </div>
        </section>
      </aside>

      <main className="workspace">
        <section className="hero">
          <div>
            <p className="eyebrow">Web UI</p>
            <h2>Build, fork, inspect, and repair in one place</h2>
          </div>
          <div className="hero-stats">
            <StatCard label="Projects" value={String(projects.length)} />
            <StatCard label="Selected" value={selectedProject?.project_id || "None"} />
            <StatCard label="Busy" value={isBusy ? "Working" : "Idle"} />
          </div>
        </section>

        {globalError ? <div className="alert error">{globalError}</div> : null}

        <section className="grid two-up">
          <form className="panel" onSubmit={handleBuildSubmit}>
            <div className="panel-header">
              <h2>New build request</h2>
            </div>
            <label className="field">
              <span>Request</span>
              <textarea
                value={buildForm.client_request}
                onChange={(event) => setBuildForm((current) => ({ ...current, client_request: event.target.value }))}
                placeholder="Build me a React application for ..."
                rows={5}
              />
            </label>
            <label className="field file-field">
              <span>Requirements `.txt`</span>
              <input type="file" accept=".txt" onChange={(event) => handleFileLoad(event, () => {}, setBuildForm)} />
              <small>{buildForm.requirements_name || "Optional. Browser file picker supported."}</small>
            </label>
              <button className="primary-button" type="submit" disabled={isBusy}>
              {isBusy ? "Building..." : "Start build"}
            </button>
          </form>

          <form className="panel" onSubmit={handleForkSubmit}>
            <div className="panel-header">
              <h2>Fork an existing project</h2>
            </div>
            <label className="field">
              <span>Base project</span>
              <select
                value={forkForm.parent_project_id}
                onChange={(event) =>
                  setForkForm((current) => ({ ...current, parent_project_id: event.target.value }))
                }
              >
                <option value="">Select a project</option>
                {projects.map((project) => (
                  <option key={project.project_id} value={project.project_id}>
                    {project.project_id}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Fork request</span>
              <textarea
                value={forkForm.client_request}
                onChange={(event) => setForkForm((current) => ({ ...current, client_request: event.target.value }))}
                placeholder="Add a new feature to the fork..."
                rows={4}
              />
            </label>
            <label className="field file-field">
              <span>Requirements `.txt`</span>
              <input
                type="file"
                accept=".txt"
                onChange={(event) => handleFileLoad(event, () => {}, setForkForm)}
              />
              <small>{forkForm.requirements_name || "Optional fork-specific requirements."}</small>
            </label>
            <button className="secondary-button" type="submit" disabled={isBusy || !forkForm.parent_project_id}>
              {isBusy ? "Forking..." : "Create fork"}
            </button>
          </form>
        </section>

        {selectedProject ? (
          <>
            <section className="panel project-summary">
              <div className="panel-header">
                <div>
                  <p className="eyebrow">Selected project</p>
                  <h2>{selectedProject.project_id}</h2>
                </div>
                <div className="status-pill">{selectedProject.run_status || "unknown"}</div>
              </div>
              <p className="request-block">{selectedProject.client_request}</p>
              <div className="summary-grid">
                <InfoTile label="Runnable dir" value={selectedProject.runnable_dir} />
                <InfoTile label="Build root" value={selectedProject.build_root_dir} />
                <InfoTile label="Parent" value={selectedProject.parent_project_dir || "None"} />
                <InfoTile label="Last report" value={selectedProject.last_report_path || "None"} />
              </div>
            </section>

            <section className="grid three-up">
              <section className="panel">
                <div className="panel-header">
                  <h2>Manager chat</h2>
                </div>
                <form onSubmit={handleManagerChat}>
                  <label className="field">
                    <span>Issue or change request</span>
                    <textarea
                      value={managerIssue}
                      onChange={(event) => setManagerIssue(event.target.value)}
                      placeholder="Implement skip functionality and keep the styling coherent."
                      rows={6}
                    />
                  </label>
                  <label className="field file-field">
                    <span>Attach requirements `.txt`</span>
                    <input type="file" accept=".txt" onChange={(event) => handleFileLoad(event, setManagerFile)} />
                    <small>{managerFile.name || "Optional context for the manager."}</small>
                  </label>
                  <button className="primary-button" type="submit" disabled={isBusy || !managerIssue.trim()}>
                    {isBusy ? "Routing..." : "Ask project manager"}
                  </button>
                </form>

                {managerResult ? (
                  <div className="result-card">
                    <h3>Manager result</h3>
                    <p>{managerResult.notes}</p>
                    <InlineList label="Routed agents" items={managerResult.routed_agents} />
                    <InlineList label="Applied files" items={managerResult.applied_files} />
                    <InlineList label="Conflicts" items={managerResult.conflicts} />
                    <InlineList label="Evidence" items={managerResult.noop_evidence} />
                    <ValidationBlock validation={managerResult.validation} />
                  </div>
                ) : null}
              </section>

              <section className="panel">
                <div className="panel-header">
                  <h2>Agent chat</h2>
                </div>
                <form onSubmit={handleAgentReply}>
                  <label className="field">
                    <span>Agent</span>
                    <select value={agentId} onChange={(event) => setAgentId(event.target.value)}>
                      <option value="">Select an agent</option>
                      {selectedProject.agents?.map((agent) => (
                        <option key={agent.agent_id} value={agent.agent_id}>
                          {agent.agent_id} - {agent.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="field">
                    <span>Ask about a flaw</span>
                    <textarea
                      value={agentIssue}
                      onChange={(event) => setAgentIssue(event.target.value)}
                      placeholder="Explain the flaw or feature request."
                      rows={6}
                    />
                  </label>
                  <div className="button-row">
                    <button className="secondary-button" type="submit" disabled={isBusy || !agentId || !agentIssue.trim()}>
                      {isBusy ? "Thinking..." : "Get agent response"}
                    </button>
                    <button className="primary-button" type="button" disabled={isBusy || !agentId || !agentIssue.trim()} onClick={handleAgentFix}>
                      {isBusy ? "Applying..." : "Apply agent fix"}
                    </button>
                  </div>
                </form>

                {agentReply ? (
                  <div className="result-card">
                    <h3>Agent response</h3>
                    <pre className="pre-block">{agentReply}</pre>
                  </div>
                ) : null}

                {agentFixResult ? (
                  <div className="result-card">
                    <h3>Agent fix result</h3>
                    <p>{agentFixResult.summary || "Fix applied."}</p>
                    <InlineList label="Applied files" items={agentFixResult.applied_files} />
                    <InlineList label="Conflicts" items={agentFixResult.conflicts} />
                    <InlineList label="Evidence" items={agentFixResult.evidence} />
                    <ValidationBlock validation={agentFixResult.validation} />
                  </div>
                ) : null}
              </section>

              <section className="panel">
                <div className="panel-header">
                  <h2>Project detail</h2>
                </div>
                <DetailBlock title="Manager final response" body={selectedProject.final_response} />
                <DetailBlock title="Build log tail" body={selectedProject.run_log_tail || "No run log available."} mono />
              </section>
            </section>

            <section className="grid two-up">
              <section className="panel">
                <div className="panel-header">
                  <h2>Agents</h2>
                </div>
                <div className="agent-grid">
                  {selectedProject.agents?.map((agent) => (
                    <article key={agent.agent_id} className="agent-card">
                      <p className="eyebrow">{agent.agent_id}</p>
                      <h3>{agent.name}</h3>
                      <p>{agent.role}</p>
                      <InlineList label="Tasks" items={agent.assigned_task_ids || []} />
                    </article>
                  ))}
                </div>
              </section>

              <section className="panel">
                <div className="panel-header">
                  <h2>Decision log</h2>
                </div>
                <div className="decision-list">
                  {(selectedProject.decisions || []).slice().reverse().map((decision, index) => (
                    <article key={`${decision.step || "step"}-${index}`} className="decision-card">
                      <div className="decision-topline">
                        <strong>{decision.step || "decision"}</strong>
                        <span>{decision.decision || ""}</span>
                      </div>
                      <p>{decision.rationale || decision.issue || "No additional detail."}</p>
                    </article>
                  ))}
                </div>
              </section>
            </section>
          </>
        ) : (
          <section className="panel empty-panel">
            <h2>No project selected</h2>
            <p>Start a build or choose a project from the left to inspect agents, trace, and repair actions.</p>
          </section>
        )}
      </main>
    </div>
  );
}

function StatCard({ label, value }) {
  return (
    <article className="stat-card">
      <span>{label}</span>
      <strong>{value}</strong>
    </article>
  );
}

function InfoTile({ label, value }) {
  return (
    <div className="info-tile">
      <span>{label}</span>
      <strong>{value || "None"}</strong>
    </div>
  );
}

function DetailBlock({ title, body, mono = false }) {
  return (
    <div className="detail-block">
      <h3>{title}</h3>
      {mono ? <pre className="pre-block compact">{body}</pre> : <p>{body || "Nothing to show."}</p>}
    </div>
  );
}

function InlineList({ label, items }) {
  if (!items || !items.length) return null;
  return (
    <div className="inline-list">
      <span>{label}</span>
      <div>
        {items.map((item) => (
          <code key={`${label}-${item}`}>{item}</code>
        ))}
      </div>
    </div>
  );
}

function ValidationBlock({ validation }) {
  if (!validation) return null;
  return (
    <div className="validation-block">
      <strong>Validation</strong>
      <p>
        {validation.kind}: {validation.status}
      </p>
      {validation.output ? <pre className="pre-block compact">{validation.output}</pre> : null}
      {validation.message ? <p>{validation.message}</p> : null}
    </div>
  );
}

export default App;
