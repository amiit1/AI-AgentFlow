"use client";

import { useState, useEffect } from "react";
import { AuthProvider } from "@/context/AuthContext";
import { AiChat } from "@/components/chat/AiChat";
import { AppointmentsDashboard } from "@/components/dashboard/AppointmentsDashboard";
import { Onboarding } from "@/components/onboarding/Onboarding";
import { Toaster } from "@/components/ui/toaster";
import { Stethoscope } from "lucide-react";

function HomePageContent() {
  const [showOnboarding, setShowOnboarding] = useState(true);
  const [isMounted, setIsMounted] = useState(false);

  useEffect(() => {
    setIsMounted(true);
  }, []);

  if (!isMounted) return null;

  if (showOnboarding) {
    return <Onboarding onComplete={() => setShowOnboarding(false)} />;
  }

  return (
    <div className="min-h-screen bg-background flex flex-col">
      <header className="border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60 sticky top-0 z-50">
        <div className="container flex h-16 items-center px-4">
          <div className="flex items-center gap-2 font-bold text-xl text-primary">
            <Stethoscope className="h-6 w-6" />
            <span>MediFlow AI</span>
          </div>
        </div>
      </header>

      <main className="flex-1 container mx-auto p-4 md:p-8 space-y-8 max-w-5xl">
        <div className="space-y-2 text-center mb-8">
          <h1 className="text-3xl font-extrabold tracking-tight">AI Health Assistant</h1>
          <p className="text-muted-foreground">Book your next appointment in seconds using natural language.</p>
        </div>

        <section className="grid gap-8">
          <AiChat />
          <div className="pt-8">
            <AppointmentsDashboard />
          </div>
        </section>
      </main>

      <footer className="border-t py-6 bg-muted/20">
        <div className="container px-4 text-center text-sm text-muted-foreground">
          &copy; {new Date().getFullYear()} MediFlow Health. All rights reserved.
        </div>
      </footer>
    </div>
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
