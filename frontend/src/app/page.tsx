"use client";

import { useState, useEffect } from "react";
import Image from "next/image";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { AiChat } from "@/components/chat/AiChat";
import { AppointmentsDashboard } from "@/components/dashboard/AppointmentsDashboard";
import { Onboarding } from "@/components/onboarding/Onboarding";
import { Toaster } from "@/components/ui/toaster";
import { Loader2 } from "lucide-react";
import { PatientProfile } from "@/components/profile/PatientProfile";
import { CalendarView } from "@/components/calendar/CalendarView";
import { AppSidebar } from "@/components/ui/app-sidebar";
import { SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar";
import { motion, AnimatePresence } from "framer-motion";
import { AuthForm } from "@/components/auth/AuthForm";

function HomePageContent() {
  const { user, loading } = useAuth();
  const [showOnboarding, setShowOnboarding] = useState(true);
  const [isMounted, setIsMounted] = useState(false);
  const [currentView, setCurrentView] = useState("chat");

  useEffect(() => {
    setIsMounted(true);
    const hasSeenOnboarding = localStorage.getItem("mediflow_onboarding_seen");
    if (hasSeenOnboarding) {
      setShowOnboarding(false);
    }
  }, []);

  if (!isMounted) return null;

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-app">
        <div className="flex flex-col items-center gap-4 rounded-lg border bg-card/80 px-8 py-7 shadow-lg backdrop-blur">
          <Image src="/mediflow_bgrm.png" alt="MediFlow" width={72} height={72} priority />
          <Loader2 className="w-6 h-6 animate-spin text-primary" />
        </div>
      </div>
    );
  }

  if (!user) {
    return <AuthForm />;
  }

  if (showOnboarding) {
    return (
      <Onboarding 
        onComplete={() => {
          setShowOnboarding(false);
          localStorage.setItem("mediflow_onboarding_seen", "true");
        }} 
      />
    );
  }

  return (
    <SidebarProvider>
      <AppSidebar currentView={currentView} setCurrentView={setCurrentView} />
      <div className="flex-1 flex flex-col min-h-screen overflow-hidden bg-app">
        <header className="flex h-16 shrink-0 items-center gap-3 border-b px-4 md:hidden sticky top-0 bg-background/90 z-10 backdrop-blur-xl">
          <SidebarTrigger className="-ml-1" />
          <div className="font-bold text-lg text-primary flex items-center gap-2">
            <Image src="/mediflow_bgrm.png" alt="" width={34} height={34} className="h-8 w-8" />
            MediFlow
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-4 md:p-8">
          <div className="mx-auto max-w-6xl h-full">
            <AnimatePresence mode="wait">
              <motion.div
                key={currentView}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                transition={{ duration: 0.2 }}
                className="h-full"
              >
                {currentView === "chat" && <AiChat />}
                {currentView === "dashboard" && <AppointmentsDashboard />}
                {currentView === "calendar" && <CalendarView />}
                {currentView === "profile" && <PatientProfile />}
              </motion.div>
            </AnimatePresence>
          </div>
        </main>
      </div>
    </SidebarProvider>
  );
}

export default function Page() {
  return (
    <AuthProvider>
      <HomePageContent />
      <Toaster />
    </AuthProvider>
  );
}
