"use client";

import React, { useState, useEffect, useRef, useCallback } from "react";
import Image from "next/image";
import { useAuth } from "@/context/AuthContext";
import { sendChatMessage, getChatHistory, getChatSessions, ChatSessionSummary, Doctor, GraphTopology } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Card, CardContent, CardHeader, CardTitle, CardFooter } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Send, Bot, User as UserIcon, Loader2, CalendarPlus, Star, CalendarCheck, Clock, RotateCcw, Plus } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import ReactMarkdown from "react-markdown";
import { motion, AnimatePresence } from "framer-motion";
import { LangGraphPanel } from "@/components/chat/LangGraphPanel";

interface Message {
  role: "user" | "assistant";
  content: string;
  doctors?: Doctor[];
  nextQuestion?: string;
  appointmentPreview?: Record<string, unknown>;
  missingFields?: string[];
}

const greeting: Message = {
  role: "assistant",
  content: "Hello! I'm your MediFlow AI assistant. Tell me your symptoms or the kind of appointment you need, and I'll match you with the right doctor."
};

function previewText(preview?: Record<string, unknown>) {
  const slotStart = typeof preview?.slot_start === "string" ? preview.slot_start : "";
  if (!slotStart) return { day: "Proposed day", time: "Proposed time" };
  const date = new Date(slotStart);
  return {
    day: new Intl.DateTimeFormat(undefined, {
      weekday: "long",
      month: "short",
      day: "numeric",
      timeZone: "Asia/Kathmandu",
    }).format(date),
    time: `${new Intl.DateTimeFormat(undefined, {
      hour: "numeric",
      minute: "2-digit",
      timeZone: "Asia/Kathmandu",
    }).format(date)} NPT`,
  };
}

function previewString(preview: Record<string, unknown>, key: string) {
  return typeof preview[key] === "string" ? preview[key] : "";
}

function newSessionId() {
  return crypto.randomUUID();
}

export function AiChat() {
  const { user, token } = useAuth();
  const { toast } = useToast();
  const [messages, setMessages] = useState<Message[]>([greeting]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const storageKey = user?.id ? `mediflow-chat-session-${user.id}` : "mediflow-chat-session";
  const [sessionId, setSessionId] = useState(() => {
    const storageKey = user?.id ? `mediflow-chat-session-${user.id}` : "mediflow-chat-session";
    const existing = window.localStorage.getItem(storageKey);
    if (existing) return existing;
    const next = newSessionId();
    window.localStorage.setItem(storageKey, next);
    return next;
  });
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([]);
  const [selectedDoctorId, setSelectedDoctorId] = useState<string | undefined>();
  const [graphTrace, setGraphTrace] = useState<string[]>([]);
  const [graphTopology, setGraphTopology] = useState<GraphTopology | undefined>();
  const scrollRef = useRef<HTMLDivElement>(null);

  const loadSessions = useCallback(async () => {
    if (!token) return;
    try {
      const data = await getChatSessions(token);
      setSessions(data);
    } catch (error) {
      console.error("Failed to load chat sessions:", error);
    }
  }, [token]);

  useEffect(() => {
    async function loadHistory() {
      if (!token) return;
      try {
        const history = await getChatHistory(token, sessionId);
        const filtered = history.filter((message) => message.content?.trim());
        setMessages(filtered.length > 0 ? filtered : [greeting]);
        setSelectedDoctorId(undefined);
        setGraphTrace([]);
      } catch (error) {
        console.error("Failed to load chat history:", error);
        setMessages([greeting]);
        setGraphTrace([]);
      }
    }
    loadHistory();
  }, [token, sessionId]);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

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
        requested_doctor_id: doctorId,
      });

      if (response.appointment_preview || response.doctors?.length) {
        setSelectedDoctorId(response.selected_doctor_id || doctorId);
      } else {
        setSelectedDoctorId(response.selected_doctor_id);
      }
      setGraphTrace(response.graph_trace || []);
      setGraphTopology(response.graph_topology);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: response.next_question || response.response,
          doctors: response.doctors,
          nextQuestion: response.next_question,
          appointmentPreview: response.appointment_preview,
          missingFields: response.missing_fields || [],
        },
      ]);
      loadSessions();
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

  const selectSession = (nextSessionId: string) => {
    setSessionId(nextSessionId);
    window.localStorage.setItem(storageKey, nextSessionId);
  };

  const startNewSession = () => {
    const next = newSessionId();
    selectSession(next);
    setMessages([greeting]);
    setInput("");
    setSelectedDoctorId(undefined);
    setGraphTrace([]);
  };

  const activeSessionLabel =
    sessions.find((session) => session.session_id === sessionId)?.title || "New chat";

  return (
    <div className="grid h-full gap-4 lg:grid-cols-[minmax(0,1fr)_360px]">
    <Card className="flex flex-col h-[min(780px,calc(100vh-5rem))] min-h-[620px] min-w-0 overflow-hidden shadow-xl border-border/70 bg-card/95 backdrop-blur">
      <CardHeader className="border-b bg-card/90 px-5 py-4">
        <div className="flex items-center justify-between gap-4">
          <CardTitle className="flex items-center gap-3 text-base font-semibold">
            <span className="flex h-10 w-10 items-center justify-center rounded-lg border bg-background shadow-sm">
              <Image src="/mediflow_bgrm.png" alt="" width={30} height={30} className="h-7 w-7" />
            </span>
            <span>MediFlow Booking Assistant</span>
          </CardTitle>
          <div className="flex items-center gap-2">
            <Select value={sessionId} onValueChange={selectSession} disabled={isLoading}>
              <SelectTrigger className="h-9 w-[220px] text-xs">
                <SelectValue>{activeSessionLabel}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                {!sessions.some((session) => session.session_id === sessionId) && (
                  <SelectItem value={sessionId}>New chat</SelectItem>
                )}
                {sessions.map((session) => (
                  <SelectItem key={session.session_id} value={session.session_id}>
                    {session.title}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Button
              type="button"
              variant="outline"
              size="icon"
              className="h-9 w-9"
              onClick={startNewSession}
              disabled={isLoading}
              aria-label="Start new chat"
            >
              <Plus className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent className="flex-1 p-0 overflow-hidden bg-muted/20">
        <ScrollArea className="h-full">
          <div className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-4 py-5">
            <AnimatePresence initial={false}>
              {messages.map((msg, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, y: 10, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  transition={{ duration: 0.2 }}
                  className={`flex gap-3 ${msg.role === "user" ? "flex-row-reverse" : ""}`}
                >
                  <div className={`mt-1 rounded-lg p-1.5 h-8 w-8 flex items-center justify-center shrink-0 ${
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
                        {msg.appointmentPreview && (() => {
                          const preview = msg.appointmentPreview;
                          const formatted = previewText(preview);
                          const specialization = previewString(preview, "doctor_specialization");
                          const bio = previewString(preview, "doctor_bio");
                          const experience = typeof preview.doctor_experience_years === "number" ? preview.doctor_experience_years : undefined;
                          const rating = typeof preview.doctor_rating === "number" ? preview.doctor_rating : undefined;
                          const languages = Array.isArray(preview.doctor_languages) ? preview.doctor_languages.filter(Boolean).slice(0, 3).join(", ") : "";
                          const canConfirm = !msg.missingFields?.length;
                          return (
                            <div className="mt-4 rounded-lg border bg-background p-3 shadow-sm">
                              <div className="flex items-start justify-between gap-3">
                                <div>
                                  <div className="text-xs font-medium uppercase text-muted-foreground">Review appointment</div>
                                  <div className="mt-1 font-semibold">{String(preview.doctor_name || "Doctor")}</div>
                                  {(specialization || experience || rating) && (
                                    <div className="mt-1 flex flex-wrap gap-1.5 text-xs text-muted-foreground">
                                      {specialization && <span>{specialization}</span>}
                                      {experience ? <span>{experience} years exp</span> : null}
                                      {rating ? <span>{rating.toFixed(1)} rating</span> : null}
                                    </div>
                                  )}
                                </div>
                                <Badge variant="secondary">{String(preview.severity || "routine")}</Badge>
                              </div>
                              {bio && (
                                <p className="mt-3 text-xs leading-relaxed text-muted-foreground">{bio}</p>
                              )}
                              {languages && (
                                <div className="mt-2 text-xs text-muted-foreground">Languages: {languages}</div>
                              )}
                              <div className="mt-3 grid grid-cols-2 gap-2 text-sm">
                                <div className="flex items-center gap-2 rounded-md bg-muted/50 px-3 py-2">
                                  <CalendarCheck className="h-4 w-4 text-primary" />
                                  <span>{formatted.day}</span>
                                </div>
                                <div className="flex items-center gap-2 rounded-md bg-muted/50 px-3 py-2">
                                  <Clock className="h-4 w-4 text-primary" />
                                  <span>{formatted.time}</span>
                                </div>
                              </div>
                              <div className="mt-3 flex flex-wrap gap-2">
                                {canConfirm && (
                                  <Button
                                    type="button"
                                    size="sm"
                                    className="gap-2"
                                    onClick={() => handleSend("Yes, confirm this day and time.")}
                                    disabled={isLoading}
                                  >
                                    <CalendarCheck className="h-3.5 w-3.5" />
                                    Confirm day and time
                                  </Button>
                                )}
                                <Button
                                  type="button"
                                  size="sm"
                                  variant="outline"
                                  className="gap-2"
                                  onClick={() => handleSend("No, I want to change the day or time.")}
                                  disabled={isLoading}
                                >
                                  <RotateCcw className="h-3.5 w-3.5" />
                                  Change
                                </Button>
                              </div>
                            </div>
                          );
                        })()}
                        {msg.doctors && msg.doctors.length > 0 && (
                          <div className="mt-4 grid grid-cols-1 gap-3">
                            {msg.doctors.map(doctor => (
                              <Card key={doctor.id} className="p-3 shadow-none border bg-background">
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
      <CardFooter className="border-t bg-card p-4">
        <div className="mx-auto flex w-full max-w-3xl flex-col gap-3">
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
        </div>
      </CardFooter>
    </Card>
    <LangGraphPanel trace={graphTrace} topology={graphTopology} isRunning={isLoading} />
    </div>
  );
}
