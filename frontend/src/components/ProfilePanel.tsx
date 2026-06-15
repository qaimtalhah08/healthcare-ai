"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

interface Profile {
    patient_ref: string;
    full_name: string;
    phone: string;
    email: string;
}

export default function ProfilePanel() {
    const [profile, setProfile] = useState<Profile | null>(null);
    const [phone, setPhone] = useState("");
    const [email, setEmail] = useState("");
    const [msg, setMsg] = useState<string | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [saving, setSaving] = useState(false);

    async function load() {
        setError(null);
        try {
            const p = await apiFetch<Profile>("/me/profile");
            setProfile(p);
            setPhone(p.phone);
            setEmail(p.email);
        } catch (e) {
            setError(e instanceof Error ? e.message : "Could not load your details.");
        }
    }

    useEffect(() => { load(); }, []);

    async function save() {
        setError(null);
        setMsg(null);
        setSaving(true);
        try {
            const p = await apiFetch<Profile>("/me/profile", {
                method: "PATCH",
                body: JSON.stringify({ phone, email }),
            });
            setProfile(p);
            setMsg("Your contact details were updated.");
        } catch (e) {
            setError(e instanceof Error ? e.message : "Update failed.");
        } finally {
            setSaving(false);
        }
    }

    if (!profile) {
        if (error) {
            return (
                <div className="profile-card">
                    <div className="notice notice-error">{error}</div>
                </div>
            );
        }
        return <div className="profile-card">Loading your details…</div>;
    }

    const dirty = phone !== profile.phone || email !== profile.email;

    return (
        <div className="profile-wrap">
            <div className="profile-card">
                <h2>My contact details</h2>
                <p className="profile-sub">
                    These are the details the clinic uses to reach you. You can update them anytime.
                </p>

                {msg && <div className="notice notice-ok">{msg}</div>}
                {error && <div className="notice notice-error">{error}</div>}

                <label className="field">
                    <span>Full name</span>
                    <input value={profile.full_name} disabled />
                </label>
                <label className="field">
                    <span>Phone</span>
                    <input
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        placeholder="+44…"
                    />
                </label>
                <label className="field">
                    <span>Email</span>
                    <input
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        placeholder="you@example.com"
                    />
                </label>

                <div className="profile-actions">
                    <button className="btn btn-primary" onClick={save} disabled={!dirty || saving}>
                        {saving ? "Saving…" : "Save changes"}
                    </button>
                    {dirty && (
                        <button
                            className="btn btn-ghost"
                            onClick={() => { setPhone(profile.phone); setEmail(profile.email); setMsg(null); setError(null); }}
                            disabled={saving}
                        >
                            Reset
                        </button>
                    )}
                </div>
            </div>
        </div>
    );
}