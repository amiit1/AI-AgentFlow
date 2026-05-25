"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import FullCalendar from "@fullcalendar/react";
import dayGridPlugin from "@fullcalendar/daygrid";
import timeGridPlugin from "@fullcalendar/timegrid";
import listPlugin from "@fullcalendar/list";
import interactionPlugin from "@fullcalendar/interaction";
import type { EventClickArg, EventInput } from "@fullcalendar/core";
import { CalendarDays, RefreshCw } from "lucide-react";

import { useAuth } from "@/context/AuthContext";
import { CalendarEvent, getCalendarEvents } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { useToast } from "@/hooks/use-toast";

function eventColor(event: CalendarEvent): string {
  if (event.status === "confirmed") return "#2563eb";
  if (event.status === "calendar_conflict") return "#dc2626";
  if (event.severity?.toLowerCase() === "urgent") return "#ea580c";
  return "#d97706";
}

export function CalendarView() {
  const { token } = useAuth();
  const { toast } = useToast();
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [selected, setSelected] = useState<CalendarEvent | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchEvents = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    try {
      setEvents(await getCalendarEvents(token));
    } catch (error: any) {
      toast({
        variant: "destructive",
        title: "Calendar Error",
        description: error.message || "Failed to load calendar events.",
      });
    } finally {
      setLoading(false);
    }
  }, [token, toast]);

  useEffect(() => {
    fetchEvents();
  }, [fetchEvents]);

  const calendarEvents = useMemo<EventInput[]>(
    () =>
      events.map((event) => ({
        id: event.id,
        title: event.title,
        start: event.start,
        end: event.end,
        backgroundColor: eventColor(event),
        borderColor: eventColor(event),
        extendedProps: event,
      })),
    [events]
  );

  const onEventClick = (arg: EventClickArg) => {
    setSelected(arg.event.extendedProps as CalendarEvent);
  };

  return (
    <>
      <Card className="border-none shadow-lg bg-card/50 backdrop-blur-sm">
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-6">
          <div className="space-y-1">
            <CardTitle className="text-xl flex items-center gap-2 font-bold tracking-tight">
              <CalendarDays className="w-5 h-5 text-primary" />
              Calendar
            </CardTitle>
            <CardDescription>View your appointments by month, week, day, or list.</CardDescription>
          </div>
          <Button variant="outline" size="sm" onClick={fetchEvents} disabled={loading} className="gap-2">
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </CardHeader>
        <CardContent>
          <div className="rounded-lg border bg-background p-3 calendar-shell">
            <FullCalendar
              plugins={[dayGridPlugin, timeGridPlugin, listPlugin, interactionPlugin]}
              initialView="dayGridMonth"
              headerToolbar={{
                left: "prev,next today",
                center: "title",
                right: "dayGridMonth,timeGridWeek,timeGridDay,listWeek",
              }}
              height="auto"
              events={calendarEvents}
              eventClick={onEventClick}
              nowIndicator
              dayMaxEvents
            />
          </div>
        </CardContent>
      </Card>

      <Dialog open={Boolean(selected)} onOpenChange={(open) => !open && setSelected(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{selected?.doctor_name || "Appointment"}</DialogTitle>
            <DialogDescription>{selected?.patient_name || "Patient appointment"}</DialogDescription>
          </DialogHeader>
          {selected && (
            <div className="space-y-3 text-sm">
              <div className="flex items-center gap-2">
                <Badge>{selected.status.replace("_", " ")}</Badge>
                {selected.severity && <Badge variant="outline">{selected.severity}</Badge>}
              </div>
              <div>
                <div className="font-medium">Starts</div>
                <div className="text-muted-foreground">{new Date(selected.start).toLocaleString()}</div>
              </div>
              {selected.end && (
                <div>
                  <div className="font-medium">Ends</div>
                  <div className="text-muted-foreground">{new Date(selected.end).toLocaleString()}</div>
                </div>
              )}
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}
