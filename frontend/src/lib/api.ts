export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("autocare_token");
}

export function setToken(token: string | null) {
  if (typeof window === "undefined") return;
  if (token) localStorage.setItem("autocare_token", token);
  else localStorage.removeItem("autocare_token");
}

export async function apiFetch<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (res.status === 401 && typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
    setToken(null);
    localStorage.removeItem("autocare_user");
    window.location.href = "/login";
    throw new Error("Session expired");
  }
  if (!res.ok) {
    let errText = `API Error ${res.status}`;
    try {
      const j = await res.json();
      errText = j.detail || errText;
    } catch {}
    throw new Error(errText);
  }
  return res.json() as Promise<T>;
}

export async function downloadReport(format: "csv" | "pdf", reportType: string) {
  const token = getToken();
  const res = await fetch(`${API_BASE}/api/reports/export?format=${format}&report_type=${reportType}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) throw new Error("Failed to download report");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `autocare_${reportType}_report.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
