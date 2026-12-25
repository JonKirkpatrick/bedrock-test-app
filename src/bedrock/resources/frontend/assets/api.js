// Small frontend transport layer for the local application API.

export async function getHealth() {
  const response = await fetch("/api/health");
  if (!response.ok) {
    throw new Error("Health check failed: HTTP " + response.status);
  }
  return response.json();
}

export async function getIdentity() {
  const response = await fetch("/api/identity");
  if (!response.ok) {
    throw new Error("Identity request failed: HTTP " + response.status);
  }
  return response.json();
}
