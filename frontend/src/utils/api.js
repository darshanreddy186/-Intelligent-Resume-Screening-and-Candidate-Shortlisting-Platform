const API_BASE = '/api';

/**
 * Rank multiple candidates against a job description.
 * @param {{ id: string, resume_text: string, job_description: string }[]} candidates
 * @returns {Promise<object>}
 */
export async function rankCandidates(candidates) {
  const res = await fetch(`${API_BASE}/rank-candidates`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ candidates }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Server error ${res.status}`);
  }

  return res.json();
}

/**
 * Health check.
 * @returns {Promise<object>}
 */
export async function checkHealth() {
  const res = await fetch(`${API_BASE}/health`);
  return res.json();
}
