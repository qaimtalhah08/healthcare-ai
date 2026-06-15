"use client";

import { createContext, useContext, useEffect, useState } from "react";
import { initKeycloak, getRole, getUsername } from "@/lib/auth";

type Role = "admin" | "agent" | "doctor" | "patient" | null;

interface AuthState {
    ready: boolean;
    role: Role;
    username?: string;
}

const AuthContext = createContext<AuthState>({ ready: false, role: null });

export function useAuth(): AuthState {
    return useContext(AuthContext);
}

export default function AuthProvider({ children }: { children: React.ReactNode }) {
    const [state, setState] = useState<AuthState>({ ready: false, role: null });

    useEffect(() => {
        initKeycloak().then((authenticated) => {
            if (authenticated) {
                setState({ ready: true, role: getRole(), username: getUsername() });
            }
        });
    }, []);

    if (!state.ready) {
        return <div className="center-screen">Signing you in…</div>;
    }

    return <AuthContext.Provider value={state}>{children}</AuthContext.Provider>;
}