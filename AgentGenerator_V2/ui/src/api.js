async function parseResponse(response) {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || data.message || "Request failed");
  }
  return data;
}

export async function getProjects() {
  const response = await fetch("/api/projects");
  return parseResponse(response);
}

export async function getProject(projectId) {
  const response = await fetch(`/api/projects/${projectId}`);
  return parseResponse(response);
}

export async function createBuild(payload) {
  const response = await fetch("/api/build", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse(response);
}

export async function createFork(payload) {
  const response = await fetch("/api/fork", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse(response);
}

export async function sendManagerChat(projectId, payload) {
  const response = await fetch(`/api/projects/${projectId}/manager-chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse(response);
}

export async function getAgentReply(projectId, agentId, payload) {
  const response = await fetch(`/api/projects/${projectId}/agents/${agentId}/reply`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse(response);
}

export async function applyAgentFix(projectId, agentId, payload) {
  const response = await fetch(`/api/projects/${projectId}/agents/${agentId}/fix`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse(response);
}

