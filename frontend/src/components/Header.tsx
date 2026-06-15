"use client";

import { useAuth } from "./AuthProvider";
import { logout } from "@/lib/auth";

export default function Header() {
    const { role, username } = useAuth();

    return (
        <header className="app-header">
            <div className="brand">
                <span className="brand-mark">H</span>
                Healthcare Assistant
            </div>
            <div className="header-right">
                <div className="user-chip">
                    {role && <span className="role-pill">{role}</span>}
                    {username && <span className="user-name">{username}</span>}
                </div>
                <button className="btn btn-ghost" onClick={logout}>
                    Sign out
                </button>
            </div>
        </header>
    );
}