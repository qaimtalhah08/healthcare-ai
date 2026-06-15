"use client";

import { useState } from "react";
import { apiFetch } from "@/lib/api";

const EMPTY = {
    full_name: "",
    specialization: "",
    email: "",
    room_no: "",
    username: "",
    password: "",
};

export default function AddDoctor({ onCreated }: { onCreated: () => void }) {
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
            const res = await apiFetch<{ full_name: string; username: string }>("/doctors", {
                method: "POST",
                body: JSON.stringify(form),
            });
            setMsg(`Registered ${res.full_name} — login: ${res.username}`);
            setForm({ ...EMPTY });
            onCreated();
        } catch (e) {
            setError(e instanceof Error ? e.message : "Could not register doctor.");
        } finally {
            setSaving(false);
        }
    }

    const ready = form.full_name && form.specialization && form.email && form.username && form.password;

    return (
        <section className="card">
            <div className="section-head">
                <h2>Register new doctor</h2>
                <button className="btn btn-ghost" onClick={() => setOpen((o) => !o)}>
                    {open ? "Close" : "New doctor"}
                </button>
            </div>

            {open && (
                <div className="addp">
                    {msg && <div className="notice notice-ok">{msg}</div>}
                    {error && <div className="notice notice-error">{error}</div>}

                    <div className="addp-grid">
                        <label className="field"><span>Full name</span><input value={form.full_name} onChange={(e) => set("full_name", e.target.value)} placeholder="Dr. …" /></label>
                        <label className="field"><span>Specialization</span><input value={form.specialization} onChange={(e) => set("specialization", e.target.value)} placeholder="Cardiologist" /></label>
                        <label className="field"><span>Email</span><input value={form.email} onChange={(e) => set("email", e.target.value)} /></label>
                        <label className="field"><span>Room no</span><input value={form.room_no} onChange={(e) => set("room_no", e.target.value)} /></label>
                        <label className="field"><span>Username (login)</span><input value={form.username} onChange={(e) => set("username", e.target.value)} /></label>
                        <label className="field"><span>Temp password</span><input value={form.password} onChange={(e) => set("password", e.target.value)} /></label>
                    </div>

                    <button className="btn btn-primary" onClick={submit} disabled={!ready || saving}>
                        {saving ? "Registering…" : "Register doctor"}
                    </button>
                </div>
            )}
        </section>
    );
}