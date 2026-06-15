"use client";

import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

interface Me {
    id: string;
    full_name: string;
    specialization: string;
    patient_count: number;
    appointment_count: number;
}
interface Slot { id: string; start_time: string; end_time: string; is_booked: boolean; }
interface Appt { id: string; status: string; start_time: string; patient_name: string; }

function when(iso: string): string {
    return new Date(iso).toLocaleString(undefined, {
        weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
    });
}
function time(iso: string): string {
    return new Date(iso).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}

export default function DoctorDashboard() {
    const [me, setMe] = useState<Me | null>(null);
    const [slots, setSlots] = useState<Slot[]>([]);
    const [appts, setAppts] = useState<Appt[]>([]);
    const [date, setDate] = useState("");
    const [start, setStart] = useState("");
    const [end, setEnd] = useState("");
    const [resel, setResel] = useState<Record<string, string>>({});
    const [error, setError] = useState<string | null>(null);
    const [flash, setFlash] = useState<string | null>(null);

    const load = useCallback(async () => {
        setError(null);
        try {
            const [m, s, a] = await Promise.all([
                apiFetch<Me>("/doctor/me"),
                apiFetch<Slot[]>("/doctor/slots"),
                apiFetch<Appt[]>("/doctor/appointments"),
            ]);
            setMe(m); setSlots(s); setAppts(a);
        } catch (e) {
            setError(e instanceof Error ? e.message : "Could not load your data.");
        }
    }, []);

    useEffect(() => { load(); }, [load]);

    function showFlash(msg: string) {
        setFlash(msg);
        setTimeout(() => setFlash(null), 3000);
    }

    async function addSlot() {
        if (!date || !start || !end) return;
        setError(null);
        try {
            await apiFetch("/doctor/slots", {
                method: "POST",
                body: JSON.stringify({ start_time: `${date}T${start}`, end_time: `${date}T${end}` }),
            });
            showFlash("Availability added");
            setStart(""); setEnd("");
            await load();
        } catch (e) {
            setError(e instanceof Error ? e.message : "Could not add slot.");
        }
    }

    async function removeSlot(id: string) {
        setError(null);
        try {
            await apiFetch(`/doctor/slots/${id}`, { method: "DELETE" });
            await load();
        } catch (e) {
            setError(e instanceof Error ? e.message : "Could not remove slot.");
        }
    }

    async function apptAction(id: string, action: string) {
        setError(null);
        try {
            const res = await apiFetch<{ to_name?: string }>(`/doctor/appointments/${id}/${action}`, { method: "POST" });
            if (action === "notify" && res?.to_name) showFlash(`Follow-up sent to ${res.to_name}`);
            await load();
        } catch (e) {
            setError(e instanceof Error ? e.message : "Action failed.");
        }
    }

    async function reschedule(id: string) {
        const slotId = resel[id];
        if (!slotId) return;
        setError(null);
        try {
            await apiFetch(`/doctor/appointments/${id}/reschedule`, {
                method: "POST",
                body: JSON.stringify({ slot_id: slotId }),
            });
            showFlash("Appointment rescheduled");
            setResel((r) => ({ ...r, [id]: "" }));
            await load();
        } catch (e) {
            setError(e instanceof Error ? e.message : "Could not reschedule.");
        }
    }

    if (!me) return <div className="profile-card">Loading…</div>;

    const openSlots = slots.filter((s) => !s.is_booked);

    return (
        <div className="dash">
            <div className="dash-head">
                <h1>Welcome, {me.full_name}</h1>
                <p>{me.specialization}</p>
            </div>

            {flash && <div className="notice notice-ok">{flash}</div>}
            {error && <div className="notice notice-error">{error}</div>}

            <div className="stat-row">
                <div className="stat"><div className="stat-num">{me.patient_count}</div><div className="stat-label">Patients</div></div>
                <div className="stat"><div className="stat-num">{me.appointment_count}</div><div className="stat-label">Appointments</div></div>
                <div className="stat"><div className="stat-num">{openSlots.length}</div><div className="stat-label">Open slots</div></div>
            </div>

            {/* Add availability */}
            <section className="card">
                <div className="section-head"><h2>Add availability</h2></div>
                <div className="addp">
                    <div className="addp-grid">
                        <label className="field"><span>Date</span><input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></label>
                        <label className="field"><span>Start time</span><input type="time" value={start} onChange={(e) => setStart(e.target.value)} /></label>
                        <label className="field"><span>End time</span><input type="time" value={end} onChange={(e) => setEnd(e.target.value)} /></label>
                    </div>
                    <button className="btn btn-primary" onClick={addSlot} disabled={!date || !start || !end}>Add slot</button>
                </div>
            </section>

            {/* My appointments */}
            <section className="card">
                <div className="section-head">
                    <h2>My appointments</h2>
                    <span className="section-count">{appts.length} total</span>
                </div>
                <table className="table">
                    <thead><tr><th>Patient</th><th>When</th><th>Status</th><th></th></tr></thead>
                    <tbody>
                        {appts.map((a) => (
                            <tr key={a.id}>
                                <td className="cell-strong">{a.patient_name}</td>
                                <td className="cell-sub">{when(a.start_time)}</td>
                                <td><span className={`badge ${a.status === "confirmed" ? "badge-success" : a.status === "cancelled" ? "badge-danger" : "badge-warning"}`}>{a.status}</span></td>
                                <td className="row-actions">
                                    {a.status === "pending" && (
                                        <button className="btn btn-primary" onClick={() => apptAction(a.id, "confirm")}>Confirm</button>
                                    )}
                                    {a.status !== "cancelled" && (
                                        <>
                                            <button className="btn" onClick={() => apptAction(a.id, "cancel")}>Cancel</button>
                                            <button className="btn btn-ghost" onClick={() => apptAction(a.id, "notify")}>Follow up</button>
                                            {openSlots.length > 0 && (
                                                <span className="resched">
                                                    <select value={resel[a.id] || ""} onChange={(e) => setResel((r) => ({ ...r, [a.id]: e.target.value }))}>
                                                        <option value="">Move to…</option>
                                                        {openSlots.map((s) => (
                                                            <option key={s.id} value={s.id}>{when(s.start_time)}</option>
                                                        ))}
                                                    </select>
                                                    <button className="btn" onClick={() => reschedule(a.id)} disabled={!resel[a.id]}>Go</button>
                                                </span>
                                            )}
                                        </>
                                    )}
                                </td>
                            </tr>
                        ))}
                        {appts.length === 0 && (
                            <tr><td colSpan={4} className="empty-row">No appointments yet.</td></tr>
                        )}
                    </tbody>
                </table>
            </section>

            {/* My availability */}
            <section className="card">
                <div className="section-head">
                    <h2>My availability</h2>
                    <span className="section-count">{slots.length} slots</span>
                </div>
                <table className="table">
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
                            <tr><td colSpan={3} className="empty-row">No availability yet. Add a slot above.</td></tr>
                        )}
                    </tbody>
                </table>
            </section>
        </div>
    );
}