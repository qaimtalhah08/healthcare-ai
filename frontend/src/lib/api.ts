// Authenticated API helper — attaches a fresh Keycloak token to every call
// to the backend, so endpoints protected by auth.py accept the request.

import { freshToken } from "./auth";

const API = process.env.NEXT_PUBLIC_API_URL!;

export async function apiFetch<T = unknown>(
    path: string,
    options: RequestInit = {}
): Promise<T> {
    const token = await freshToken();

    const res = await fetch(`${API}${path}`, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {}),
            Authorization: `Bearer ${token}`,
        },
    });

    if (!res.ok) {
        const detail = await res.text();
        throw new Error(detail || `Request failed (${res.status})`);
    }
    return res.json() as Promise<T>;
}