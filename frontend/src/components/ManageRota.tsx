"use client";

import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

interface Doctor { id: string; full_name: string; specialization: string; }
interface Slot { id: string; start_time: string; end_time: string; is_booked: boolean; }

function when(iso: string): string {
    return new Date(iso).toLocaleString(undefined, {
        weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
    });
}
function time(iso: string): string {
    return new Date(iso).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}

export default function ManageRota() {
    const [open, setOpen] = useState(false);
    const [doctors, setDoctors] = useState<Doctor[]>([]);
    const [docId, setDocId] = useState("");
    const [slots, setSlots] = useState<Slot[]>([]);
    const [date, setDate] = useState("");
    const [start, setStart] = useState("");
    const [end, setEnd] = useState("");
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        if (!open) return;
        apiFetch<Doctor[]>("/doctors").then(setDoctors).catch(() => { });
    }, [open]);

    const loadSlots = useCallback(async (id: string) => {
        if (!id) { setSlots([]); return; }
        setError(null);
        try {
            setSlots(await apiFetch<Slot[]>(`/doctors/${id}/slots`));
        } catch (e) {
            setError(e instanceof Error ? e.message : "Could not load slots.");
        }
    }, []);

    useEffect(() => { loadSlots(docId); }, [docId, loadSlots]);

    async function addSlot() {
        if (!docId || !date || !start || !end) return;
        setError(null);
        try {
            await apiFetch(`/doctors/${docId}/slots`, {
                method: "POST",
                body: JSON.stringify({ start_time: `${date}T${start}`, end_time: `${date}T${end}` }),
            });
            setStart(""); setEnd("");
            await loadSlots(docId);
        } catch (e) {
            setError(e instanceof Error ? e.message : "Could not add slot.");
        }
    }

    async function removeSlot(slotId: string) {
        setError(null);
        try {
            await apiFetch(`/doctors/${docId}/slots/${slotId}`, { method: "DELETE" });
            await loadSlots(docId);
        } catch (e) {
            setError(e instanceof Error ? e.message : "Could not remove slot.");
        }
    }

    return (
        <section className="card">
            <div className="section-head">
                <h2>Manage doctor rota</h2>
                <button className="btn btn-ghost" onClick={() => setOpen((o) => !o)}>
                    {open ? "Close" : "Open"}
                </button>
            </div>

            {open && (
                <div className="addp">
                    {error && <div className="notice notice-error">{error}</div>}

                    <label className="field">
                        <span>Doctor</span>
                        <select value={docId} onChange={(e) => setDocId(e.target.value)}>
                            <option value="">Select a doctor…</option>
                            {doctors.map((d) => (
                                <option key={d.id} value={d.id}>{d.full_name} — {d.specialization}</option>
                            ))}
                        </select>
                    </label>

                    {docId && (
                        <>
                            <div className="addp-grid">
                                <label className="field"><span>Date</span><input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></label>
                                <label className="field"><span>Start</span><input type="time" value={start} onChange={(e) => setStart(e.target.value)} /></label>
                                <label className="field"><span>End</span><input type="time" value={end} onChange={(e) => setEnd(e.target.value)} /></label>
                            </div>
                            <button className="btn btn-primary" onClick={addSlot} disabled={!date || !start || !end}>Add slot</button>

                            <table className="table" style={{ marginTop: "18px" }}>
                                <thead><tr><th>When</th><th>Status</th><th></th></tr></thead>
                                <tbody>
                                    {slots.map((s) => (
                                        <tr key={s.id}>
                                            <td className="cell-sub">{when(s.start_time)} – {time(s.end_time)}</td>
                                            <td><span className={`badge ${s.is_booked ? "badge-warning" : "badge-success"}`}>{s.is_booked ? "unavailable" : "available"}</span></td>
                                            <td className="row-actions">
                                                {!s.is_booked && <button className="btn btn-danger" onClick={() => removeSlot(s.id)}>Remove</button>}
                                            </td>
                                        </tr>
                                    ))}
                                    {slots.length === 0 && (
                                        <tr><td colSpan={3} className="empty-row">No slots for this doctor.</td></tr>
                                    )}
                                </tbody>
                            </table>
                        </>
                    )}
                </div>
            )}
        </section>
    );
}