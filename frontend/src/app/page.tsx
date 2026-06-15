"use client";

import { useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import Header from "@/components/Header";
import ChatPanel from "@/components/ChatPanel";
import Dashboard from "@/components/Dashboard";
import DoctorDashboard from "@/components/DoctorDashboard";
import ProfilePanel from "@/components/ProfilePanel";
import AvailabilityView from "@/components/AvailabilityView";

type Tab = "chat" | "availability" | "profile";

export default function Home() {
    const { role } = useAuth();
    const [tab, setTab] = useState<Tab>("chat");

    // Doctor -> their own availability + appointments.
    if (role === "doctor") {
        return (
            <div className="app-shell">
                <Header />
                <main className="app-main"><DoctorDashboard /></main>
            </div>
        );
    }

    // Staff (agent/admin) -> operations dashboard.
    if (role && role !== "patient") {
        return (
            <div className="app-shell">
                <Header />
                <main className="app-main"><Dashboard /></main>
            </div>
        );
    }

    // Patient -> assistant + availability + their own details.
    return (
        <div className="app-shell">
            <Header />
            <main className="app-main">
                <div className="tabs">
                    <button className={`tab ${tab === "chat" ? "tab-active" : ""}`} onClick={() => setTab("chat")}>Assistant</button>
                    <button className={`tab ${tab === "availability" ? "tab-active" : ""}`} onClick={() => setTab("availability")}>Availability</button>
                    <button className={`tab ${tab === "profile" ? "tab-active" : ""}`} onClick={() => setTab("profile")}>My details</button>
                </div>
                <div style={{ display: tab === "chat" ? "block" : "none" }}>
                    <ChatPanel />
                </div>
                {tab === "availability" && <AvailabilityView />}
                {tab === "profile" && <ProfilePanel />}
            </main>
        </div>
    );
}