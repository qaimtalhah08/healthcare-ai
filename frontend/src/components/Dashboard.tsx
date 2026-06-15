"use client";

import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "./AuthProvider";
import AddPatient from "./AddPatient";
import AddDoctor from "./AddDoctor";
import ManageRota from "./ManageRota";

interface Booking {
    id: string;
    status: string;
    start_time: string;
    doctor_name: string;
    patient_ref: string;
    patient_name: string;
    patient_phone: string;
    patient_email: string;
}

interface Ticket {
    id: string;
    subject: string;
    priority: string;
    status: string;
    patient_ref: string;
    patient_name: string;
    patient_phone: string;
    patient_email: string;
}

function statusBadge(s: string): string {
    if (s === "confirmed" || s === "resolved") return "badge-success";
    if (s === "pending" || s === "open" || s === "in_progress") return "badge-warning";
    if (s === "cancelled") return "badge-danger";
    return "badge-muted";
}

function priorityBadge(p: string): string {
    if (p === "high") return "badge-danger";
    if (p === "low") return "badge-muted";
    return "badge-warning";
}

function when(iso: string): string {
    return new Date(iso).toLocaleString(undefined, {
        weekday: "short", day: "numeric", month: "short",
        hour: "2-digit", minute: "2-digit",
    });
}

function Who({ name, pid, phone, email }: {
    name: string; pid: string; phone: string; email: string;
}) {
    return (
        <div className="who">
            <span className="who-name">{name}</span>
            <span className="who-meta">{pid} · {phone}</span>
            <span className="who-email">{email}</span>
        </div>
    );
}

export default function Dashboard() {
    const { role } = useAuth();
    const [bookings, setBookings] = useState<Booking[]>([]);
    const [tickets, setTickets] = useState<Ticket[]>([]);
    const [error, setError] = useState<string | null>(null);
    const [flash, setFlash] = useState<string | null>(null);

    const load = useCallback(async () => {
        setError(null);
        try {
            const [b, t] = await Promise.all([
                apiFetch<Booking[]>("/bookings"),
                apiFetch<Ticket[]>("/tickets"),
            ]);
            setBookings(b);
            setTickets(t);
        } catch (e) {
            setError(e instanceof Error ? e.message : "Could not load data.");
        }
    }, []);

    useEffect(() => { load(); }, [load]);

    function showFlash(msg: string) {
        setFlash(msg);
        setTimeout(() => setFlash(null), 4000);
    }

    async function act(path: string) {
        setError(null);
        try {
            await apiFetch(path, { method: "POST" });
            await load();
        } catch (e) {
            setError(e instanceof Error ? e.message : "Action failed.");
        }
    }

    async function followUp(path: string) {
        setError(null);
        try {
            const res = await apiFetch<{ to_name: string; to_email: string }>(path, { method: "POST" });
            showFlash(`Follow-up sent to ${res.to_name} (${res.to_email})`);
        } catch (e) {
            setError(e instanceof Error ? e.message : "Could not send follow-up.");
        }
    }

    async function del(path: string) {
        if (!window.confirm("Delete this permanently? This cannot be undone.")) return;
        setError(null);
        try {
            await apiFetch(path, { method: "DELETE" });
            await load();
        } catch (e) {
            setError(e instanceof Error ? e.message : "Delete failed.");
        }
    }

    async function verifyContact(patientRef: string) {
        setError(null);
        try {
            const res = await apiFetch<{ name: string }>(`/patients/${patientRef}/verify-contact`, { method: "POST" });
            showFlash(`Contact verified for ${res.name}`);
        } catch (e) {
            setError(e instanceof Error ? e.message : "Could not verify contact.");
        }
    }

    return (
        <div className="dash">
            <div className="dash-head">
                <h1>Operations</h1>
                <p>Manage appointments and support tickets, and follow up with patients.</p>
            </div>

            {flash && <div className="notice notice-ok">{flash}</div>}
            {error && <div className="notice notice-error">{error}</div>}

            <AddPatient onCreated={load} />
            {role === "admin" && <AddDoctor onCreated={load} />}
            <ManageRota />

            {/* Appointments */}
            <section className="card">
                <div className="section-head">
                    <h2>Appointments</h2>
                    <button className="btn btn-ghost" onClick={load}>Refresh</button>
                </div>
                <table className="table">
                    <thead>
                        <tr><th>Patient</th><th>Doctor</th><th>When</th><th>Status</th><th></th></tr>
                    </thead>
                    <tbody>
                        {bookings.map((b) => (
                            <tr key={b.id}>
                                <td>
                                    <Who name={b.patient_name} pid={b.patient_ref}
                                        phone={b.patient_phone} email={b.patient_email} />
                                </td>
                                <td>{b.doctor_name}</td>
                                <td className="cell-sub">{when(b.start_time)}</td>
                                <td><span className={`badge ${statusBadge(b.status)}`}>{b.status}</span></td>
                                <td className="row-actions">
                                    {b.status === "pending" && (
                                        <button className="btn btn-primary" onClick={() => act(`/bookings/${b.id}/confirm`)}>
                                            Confirm
                                        </button>
                                    )}
                                    {b.status !== "cancelled" && (
                                        <button className="btn" onClick={() => act(`/bookings/${b.id}/cancel`)}>
                                            Cancel
                                        </button>
                                    )}
                                    <button className="btn btn-ghost" onClick={() => verifyContact(b.patient_ref)}>
                                        Verify
                                    </button>
                                    <button className="btn btn-ghost" onClick={() => followUp(`/bookings/${b.id}/notify`)}>
                                        Follow up
                                    </button>
                                    {role === "admin" && (
                                        <button className="btn btn-danger" onClick={() => del(`/bookings/${b.id}`)}>
                                            Delete
                                        </button>
                                    )}
                                </td>
                            </tr>
                        ))}
                        {bookings.length === 0 && (
                            <tr><td colSpan={5} className="empty-row">No appointments yet.</td></tr>
                        )}
                    </tbody>
                </table>
            </section>

            {/* Tickets */}
            <section className="card">
                <div className="section-head">
                    <h2>Support tickets</h2>
                    <span className="section-count">{tickets.length} total</span>
                </div>
                <table className="table">
                    <thead>
                        <tr><th>Patient</th><th>Subject</th><th>Priority</th><th>Status</th><th></th></tr>
                    </thead>
                    <tbody>
                        {tickets.map((t) => (
                            <tr key={t.id}>
                                <td>
                                    <Who name={t.patient_name} pid={t.patient_ref}
                                        phone={t.patient_phone} email={t.patient_email} />
                                </td>
                                <td>{t.subject}</td>
                                <td><span className={`badge ${priorityBadge(t.priority)}`}>{t.priority}</span></td>
                                <td><span className={`badge ${statusBadge(t.status)}`}>{t.status.replace("_", " ")}</span></td>
                                <td className="row-actions">
                                    {t.status !== "resolved" && (
                                        <button className="btn btn-primary" onClick={() => act(`/tickets/${t.id}/resolve`)}>
                                            Resolve
                                        </button>
                                    )}
                                    <button className="btn btn-ghost" onClick={() => verifyContact(t.patient_ref)}>
                                        Verify
                                    </button>
                                    <button className="btn btn-ghost" onClick={() => followUp(`/tickets/${t.id}/notify`)}>
                                        Follow up
                                    </button>
                                    {role === "admin" && (
                                        <button className="btn btn-danger" onClick={() => del(`/tickets/${t.id}`)}>
                                            Delete
                                        </button>
                                    )}
                                </td>
                            </tr>
                        ))}
                        {tickets.length === 0 && (
                            <tr><td colSpan={5} className="empty-row">No tickets yet.</td></tr>
                        )}
                    </tbody>
                </table>
            </section>
        </div>
    );
}