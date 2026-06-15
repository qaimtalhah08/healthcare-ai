// Keycloak adapter — handles login and gives us the access token + role.
//
// keycloak-js runs in the browser only, so import this from client components
// ("use client"). The token returned here is sent as a Bearer token on every
// backend API call; the backend verifies it (see backend/app/auth.py).

import Keycloak from "keycloak-js";

const keycloak = new Keycloak({
    url: process.env.NEXT_PUBLIC_KEYCLOAK_URL!,
    realm: process.env.NEXT_PUBLIC_KEYCLOAK_REALM!,
    clientId: process.env.NEXT_PUBLIC_KEYCLOAK_CLIENT_ID!,
});

let initialized = false;

/** Initialise Keycloak and require login. Returns true if authenticated. */
export async function initKeycloak(): Promise<boolean> {
    if (initialized) return keycloak.authenticated ?? false;
    initialized = true;
    return keycloak.init({
        onLoad: "login-required",
        checkLoginIframe: false,
        pkceMethod: "S256",
    });
}

/** Current access token (may be undefined before init). */
export function getToken(): string | undefined {
    return keycloak.token;
}

/** Resolve the user's role, highest authority first. */
export function getRole(): "admin" | "agent" | "doctor" | "patient" | null {
    const roles = keycloak.realmAccess?.roles ?? [];
    if (roles.includes("admin")) return "admin";
    if (roles.includes("agent")) return "agent";
    if (roles.includes("doctor")) return "doctor";
    if (roles.includes("patient")) return "patient";
    return null;
}

/** Username for display. */
export function getUsername(): string | undefined {
    return keycloak.tokenParsed?.preferred_username as string | undefined;
}

/** Refresh the token if it is about to expire, then return it. */
export async function freshToken(): Promise<string | undefined> {
    try {
        await keycloak.updateToken(30);
    } catch {
        keycloak.login();
    }
    return keycloak.token;
}

export function logout(): void {
    keycloak.logout();
}

export default keycloak;