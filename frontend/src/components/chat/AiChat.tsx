"use client";

import React, { useState, useEffect, useRef } from "react";
import Image from "next/image";
import { useAuth } from "@/context/AuthContext";
import { sendChatMessage, getDoctors, getChatHistory, Doctor } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, CardFooter } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Send, Bot, User as UserIcon, Loader2, Stethoscope, CalendarPlus, Star } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import ReactMarkdown from "react-markdown";
import { motion, AnimatePresence } from "framer-motion";

interface Message {
  role: "user" | "assistant";
  content: string;
  doctors?: Doctor[];
  nextQuestion?: string;
}

const greeting: Message = {
  role: "assistant",
  content: "Hello! I'm your MediFlow AI assistant. To help you book an appointment, could you please select a specialization (if you have one in mind) and tell me your name and reason for the visit?"
};

export function AiChat() {
  const { user, token } = useAuth();
  const { toast } = useToast();
  const [messages, setMessages] = useState<Message[]>([greeting]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [sessionId] = useState(() => {
    const storageKey = user?.id ? `mediflow-chat-session-${user.id}` : "mediflow-chat-session";
    const existing = window.localStorage.getItem(storageKey);
    if (existing) return existing;
    const next = crypto.randomUUID();
    window.localStorage.setItem(storageKey, next);
    return next;
  });
  const [specializations, setSpecializations] = useState<string[]>([]);
  const [selectedSpec, setSelectedSpec] = useState<string>("General");
  const [selectedDoctorId, setSelectedDoctorId] = useState<string | undefined>();
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    async function loadDoctors() {
      try {
        const doctors = await getDoctors();
        const specs = Array.from(new Set(doctors.map(d => d.specialization)));
        setSpecializations(["General", ...specs]);
      } catch (error) {
        console.error("Failed to load doctors:", error);
      }
    }
    loadDoctors();
  }, []);

  useEffect(() => {
    async function loadHistory() {
      if (!token) return;
      try {
        const history = await getChatHistory(token, sessionId);
        if (history.length > 0) {
          setMessages(history.filter((message) => message.content?.trim()));
        }
      } catch (error) {
        console.error("Failed to load chat history:", error);
      }
    }
    loadHistory();
  }, [token, sessionId]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, isLoading]);

  const handleSend = async (overrideMessage?: string, overrideDoctorId?: string) => {
    const messageText = (overrideMessage ?? input).trim();
    const doctorId = overrideDoctorId ?? selectedDoctorId;
    if (!messageText || !user || isLoading) return;

    const userMessage: Message = { role: "user", content: messageText };
    setMessages(prev => [...prev, userMessage]);
    if (!overrideMessage) setInput("");
    setIsLoading(true);

    try {
      const response = await sendChatMessage({
        session_id: sessionId,
        message: messageText,
        message_log: messages,
        token: token || undefined,
        requested_specialization: selectedSpec !== "General" ? selectedSpec : undefined,
        requested_doctor_id: doctorId,
      });

      setSelectedDoctorId(response.selected_doctor_id || doctorId);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: response.next_question || response.response,
          doctors: response.doctors,
          nextQuestion: response.next_question,
        },
      ]);
    } catch (error: any) {
      toast({
        variant: "destructive",
        title: "Chat Error",
        description: error.message || "Failed to connect to the healthcare assistant.",
      });
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: "I'm sorry, I'm having trouble connecting. Please try again in a moment." },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const suggestions = [
    "Book a general checkup",
    "I have a fever and headache",
    "Prescription refill",
    "What are your hours?"
  ];

  return (
    <Card className="flex flex-col h-[min(760px,calc(100vh-6rem))] min-h-[620px] shadow-xl border-border/70 bg-card/95 backdrop-blur">
      <CardHeader className="border-b py-4 flex flex-row items-center justify-between gap-4">
        <CardTitle className="flex items-center gap-3 text-base font-semibold">
          <Image src="/mediflow_bgrm.png" alt="" width={38} height={38} className="h-9 w-9" />
          <span>MediFlow Booking Assistant</span>
        </CardTitle>
        <div className="flex items-center gap-2">
          <Stethoscope className="w-4 h-4 text-muted-foreground" />
          <Select value={selectedSpec} onValueChange={setSelectedSpec} disabled={isLoading || messages.length > 1}>
            <SelectTrigger className="w-[160px] h-8 text-xs">
              <SelectValue placeholder="Specialization" />
            </SelectTrigger>
            <SelectContent>
              {specializations.map((spec) => (
                <SelectItem key={spec} value={spec} className="text-xs">
                  {spec}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </CardHeader>
      <CardContent className="flex-1 p-0 overflow-hidden bg-gradient-to-b from-muted/15 to-background/40">
        <ScrollArea className="h-full p-4">
          <div className="flex flex-col gap-4 pb-4">
            <AnimatePresence initial={false}>
              {messages.map((msg, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, y: 10, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  transition={{ duration: 0.2 }}
                  className={`flex gap-3 ${msg.role === "user" ? "flex-row-reverse" : ""}`}
                >
                  <div className={`mt-1 rounded-full p-1.5 h-8 w-8 flex items-center justify-center shrink-0 ${
                    msg.role === "user" ? "bg-primary text-primary-foreground shadow-sm" : "bg-card border shadow-sm"
                  }`}>
                    {msg.role === "user" ? <UserIcon className="w-4 h-4" /> : <Image src="/mediflow_bgrm.png" alt="" width={22} height={22} className="h-5 w-5" />}
                  </div>
                  <div className={msg.role === "user" ? "chat-bubble-user" : "chat-bubble-ai prose prose-sm dark:prose-invert"}>
                    {msg.role === "user" ? (
                      msg.content
                    ) : (
                      <>
                        <ReactMarkdown>{msg.content}</ReactMarkdown>
                        {msg.doctors && msg.doctors.length > 0 && (
                          <div className="mt-4 grid grid-cols-1 gap-3">
                            {msg.doctors.map(doctor => (
                              <Card key={doctor.id} className="p-3 shadow-none border bg-background/90">
                                <div className="flex items-start justify-between gap-3">
                                  <div className="min-w-0">
                                    <div className="font-semibold text-sm">{doctor.full_name}</div>
                                    <div className="text-xs text-muted-foreground">
                                      {doctor.specialization} • {doctor.experience_years} years exp
                                    </div>
                                  </div>
                                  {doctor.rating && (
                                    <div className="flex items-center gap-1 text-xs text-amber-600 shrink-0">
                                      <Star className="h-3.5 w-3.5 fill-current" />
                                      {doctor.rating.toFixed(1)}
                                    </div>
                                  )}
                                </div>
                                {doctor.bio && (
                                  <p className="mt-2 text-xs text-muted-foreground leading-relaxed">{doctor.bio}</p>
                                )}
                                <div className="mt-3 flex flex-wrap gap-2 text-[11px] text-muted-foreground">
                                  {doctor.languages?.length ? <span>{doctor.languages.join(", ")}</span> : null}
                                  {doctor.clinic_days?.length ? <span>{doctor.clinic_days.slice(0, 3).join(", ")}</span> : null}
                                  {doctor.consultation_fee ? <span>NPR {doctor.consultation_fee}</span> : null}
                                </div>
                                <Button
                                  type="button"
                                  size="sm"
                                  className="mt-3 gap-2"
                                  onClick={() => {
                                    setSelectedDoctorId(doctor.id);
                                    setSelectedSpec(doctor.specialization);
                                    handleSend(`I want to book an appointment with ${doctor.full_name}.`, doctor.id);
                                  }}
                                  disabled={isLoading}
                                >
                                  <CalendarPlus className="h-3.5 w-3.5" />
                                  Book this doctor
                                </Button>
                              </Card>
                            ))}
                          </div>
                        )}
                      </>
                    )}
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>
            {isLoading && (
              <motion.div 
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="flex gap-3"
              >
                <div className="mt-1 rounded-full p-1.5 h-8 w-8 flex items-center justify-center bg-card border shadow-sm shrink-0">
                  <Bot className="w-4 h-4 text-primary" />
                </div>
                <div className="chat-bubble-ai">
                  <div className="flex gap-1.5 py-2 px-1">
                    <motion.span 
                      animate={{ y: [0, -5, 0] }}
                      transition={{ repeat: Infinity, duration: 0.6, delay: 0 }}
                      className="w-1.5 h-1.5 bg-primary/60 rounded-full"
                    />
                    <motion.span 
                      animate={{ y: [0, -5, 0] }}
                      transition={{ repeat: Infinity, duration: 0.6, delay: 0.2 }}
                      className="w-1.5 h-1.5 bg-primary/60 rounded-full"
                    />
                    <motion.span 
                      animate={{ y: [0, -5, 0] }}
                      transition={{ repeat: Infinity, duration: 0.6, delay: 0.4 }}
                      className="w-1.5 h-1.5 bg-primary/60 rounded-full"
                    />
                  </div>
                </div>
              </motion.div>
            )}
            <div ref={scrollRef} />
          </div>
        </ScrollArea>
      </CardContent>
      <CardFooter className="p-4 border-t flex flex-col gap-3 bg-card">
        {messages.length === 1 && (
          <div className="flex w-full gap-2 overflow-x-auto pb-1 scrollbar-hide">
            {suggestions.map((suggestion) => (
              <Button
                key={suggestion}
                variant="secondary"
                size="sm"
                className="whitespace-nowrap rounded-full text-xs"
                onClick={() => setInput(suggestion)}
              >
                {suggestion}
              </Button>
            ))}
          </div>
        )}
        <div className="flex w-full items-center space-x-2">
          <Input
            placeholder="Describe your symptoms or ask to book..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSend()}
            disabled={isLoading}
            className="h-11 shadow-sm rounded-full px-4"
          />
          <Button size="icon" className="h-11 w-11 shrink-0 shadow-sm rounded-full" onClick={() => handleSend()} disabled={isLoading || !input.trim()}>
            {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
          </Button>
        </div>
      </CardFooter>
    </Card>
  );
}
