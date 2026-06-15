"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

interface Avail {
    doctor_id: string;
    full_name: string;
    specialization: string;
    slots: { slot_id: string; start_time: string; end_time: string }[];
}

function when(iso: string): string {
    return new Date(iso).toLocaleString(undefined, {
        weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
    });
}

export default function AvailabilityView() {
    const [data, setData] = useState<Avail[] | null>(null);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        (async () => {
            try {
                setData(await apiFetch<Avail[]>("/availability"));
            } catch (e) {
                setError(e instanceof Error ? e.message : "Could not load availability.");
            }
        })();
    }, []);

    if (error) return <div className="notice notice-error">{error}</div>;
    if (!data) return <div className="profile-card">Loading availability…</div>;

    return (
        <div className="dash">
            <div className="dash-head">
                <h1>Doctor availability</h1>
                <p>Open times by doctor. Ask the assistant to book any of these for you.</p>
            </div>

            {data.length === 0 && (
                <div className="card"><div className="empty-row">No open slots right now. Please check back later.</div></div>
            )}

            {data.map((d) => (
                <section className="card" key={d.doctor_id}>
                    <div className="section-head">
                        <h2>{d.full_name}</h2>
                        <span className="section-count">{d.specialization}</span>
                    </div>
                    <div className="slot-chips">
                        {d.slots.map((s) => (
                            <span className="slot-chip" key={s.slot_id}>{when(s.start_time)}</span>
                        ))}
                    </div>
                </section>
            ))}
        </div>
    );
}