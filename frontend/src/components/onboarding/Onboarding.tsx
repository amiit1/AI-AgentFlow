"use client";

import React, { useState } from "react";
import Image from "next/image";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { MessageSquare, Calendar, ShieldCheck, ChevronRight, ChevronLeft } from "lucide-react";

const ONBOARDING_STEPS = [
  {
    title: "Welcome to MediFlow AI",
    description: "Experience the future of healthcare management. Our platform combines professional medical expertise with advanced AI to prioritize your health.",
    icon: <Image src="/mediflow_bgrm.png" alt="MediFlow AI" width={104} height={104} priority />,
    color: "bg-cyan-50 dark:bg-cyan-950/20",
  },
  {
    title: "Smart Scheduling",
    description: "No more complex forms. Just chat with our AI Assistant using natural language to find and book appointments that fit your schedule.",
    icon: <MessageSquare className="w-12 h-12 text-primary" />,
    color: "bg-blue-50 dark:bg-blue-950/20",
  },
  {
    title: "Instant Care Triage",
    description: "Describe your symptoms and our AI instantly assesses the severity, helping you get the right level of care exactly when you need it.",
    icon: <ShieldCheck className="w-12 h-12 text-primary" />,
    color: "bg-emerald-50 dark:bg-emerald-950/20",
  },
  {
    title: "Your Health, Organized",
    description: "Manage all your upcoming visits and medical history in one secure, intuitive dashboard. Stay informed about every step of your care journey.",
    icon: <Calendar className="w-12 h-12 text-primary" />,
    color: "bg-slate-50 dark:bg-slate-900/60",
  },
];

interface OnboardingProps {
  onComplete: () => void;
}

export function Onboarding({ onComplete }: OnboardingProps) {
  const [currentStep, setCurrentStep] = useState(0);

  const nextStep = () => {
    if (currentStep < ONBOARDING_STEPS.length - 1) {
      setCurrentStep(currentStep + 1);
    } else {
      onComplete();
    }
  };

  const prevStep = () => {
    if (currentStep > 0) {
      setCurrentStep(currentStep - 1);
    }
  };

  const step = ONBOARDING_STEPS[currentStep];

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-app p-4">
      <Card className="max-w-xl w-full border-border/70 shadow-2xl overflow-hidden bg-card/95 backdrop-blur">
        <div className={`h-48 flex items-center justify-center ${step.color} transition-colors duration-500`}>
          <div className="p-5 bg-white rounded-lg shadow-lg animate-in zoom-in duration-500 dark:bg-background">
            {step.icon}
          </div>
        </div>
        <CardContent className="p-8 text-center space-y-6">
          <div className="space-y-2">
            <h2 className="text-3xl font-bold tracking-tight text-foreground animate-in slide-in-from-bottom-2 duration-300">
              {step.title}
            </h2>
            <p className="text-muted-foreground text-lg leading-relaxed animate-in slide-in-from-bottom-4 duration-500">
              {step.description}
            </p>
          </div>

          <div className="flex justify-center gap-2 py-4">
            {ONBOARDING_STEPS.map((_, i) => (
              <div
                key={i}
                className={`h-2 rounded-full transition-all duration-300 ${
                  i === currentStep ? "w-8 bg-primary" : "w-2 bg-muted"
                }`}
              />
            ))}
          </div>

          <div className="flex items-center justify-between pt-4">
            <Button
              variant="ghost"
              onClick={prevStep}
              className={`gap-2 ${currentStep === 0 ? "invisible" : ""}`}
            >
              <ChevronLeft className="w-4 h-4" />
              Back
            </Button>
            <Button onClick={nextStep} className="px-8 h-11 text-lg font-medium gap-2">
              {currentStep === ONBOARDING_STEPS.length - 1 ? "Get Started" : "Continue"}
              <ChevronRight className="w-4 h-4" />
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
