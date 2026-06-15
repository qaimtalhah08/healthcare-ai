"use client";

import { useState } from "react";
import { apiFetch } from "@/lib/api";

const EMPTY = {
    full_name: "",
    email: "",
    phone: "",
    date_of_birth: "",
    username: "",
    password: "",
};

export default function AddPatient({ onCreated }: { onCreated: () => void }) {
    const [open, setOpen] = useState(false);
    const [form, setForm] = useState({ ...EMPTY });
    const [msg, setMsg] = useState<string | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [saving, setSaving] = useState(false);

    function set(k: keyof typeof EMPTY, v: string) {
        setForm((f) => ({ ...f, [k]: v }));
    }

    async function submit() {
        setError(null);
        setMsg(null);
        setSaving(true);
        try {
            const res = await apiFetch<{ full_name: string; username: string }>("/patients", {
                method: "POST",
                body: JSON.stringify(form),
            });
            setMsg(`Registered ${res.full_name} — login: ${res.username}`);
            setForm({ ...EMPTY });
            onCreated();
        } catch (e) {
            setError(e instanceof Error ? e.message : "Could not register patient.");
        } finally {
            setSaving(false);
        }
    }

    const ready = form.full_name && form.email && form.username && form.password;

    return (
        <section className="card">
            <div className="section-head">
                <h2>Register new patient</h2>
                <button className="btn btn-ghost" onClick={() => setOpen((o) => !o)}>
                    {open ? "Close" : "New patient"}
                </button>
            </div>

            {open && (
                <div className="addp">
                    {msg && <div className="notice notice-ok">{msg}</div>}
                    {error && <div className="notice notice-error">{error}</div>}

                    <div className="addp-grid">
                        <label className="field">
                            <span>Full name</span>
                            <input value={form.full_name} onChange={(e) => set("full_name", e.target.value)} />
                        </label>
                        <label className="field">
                            <span>Email</span>
                            <input value={form.email} onChange={(e) => set("email", e.target.value)} />
                        </label>
                        <label className="field">
                            <span>Phone</span>
                            <input value={form.phone} onChange={(e) => set("phone", e.target.value)} placeholder="+44…" />
                        </label>
                        <label className="field">
                            <span>Date of birth</span>
                            <input type="date" value={form.date_of_birth} onChange={(e) => set("date_of_birth", e.target.value)} />
                        </label>
                        <label className="field">
                            <span>Username (login)</span>
                            <input value={form.username} onChange={(e) => set("username", e.target.value)} />
                        </label>
                        <label className="field">
                            <span>Temp password</span>
                            <input value={form.password} onChange={(e) => set("password", e.target.value)} />
                        </label>
                    </div>

                    <button className="btn btn-primary" onClick={submit} disabled={!ready || saving}>
                        {saving ? "Registering…" : "Register patient"}
                    </button>
                </div>
            )}
        </section>
    );
}