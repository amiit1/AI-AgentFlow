"use client";

import { Activity, CircleDotDashed } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { GraphTopology } from "@/lib/api-client";

const fallbackTopology: GraphTopology = {
  nodes: [
    { id: "intake", label: "Intake", description: "Extract intent and patient details." },
    { id: "general", label: "General", description: "Answer general clinic or doctor questions." },
    { id: "triage", label: "Triage", description: "Assess symptom severity." },
    { id: "memory", label: "Memory", description: "Load patient history and context." },
    { id: "scheduling", label: "Scheduling", description: "Find doctors, slots, and booking draft." },
    { id: "decision", label: "Decision", description: "Confirm booking or urgent guidance." },
    { id: "end", label: "End", description: "Return the final response." },
  ],
  edges: [
    { from: "intake", to: "general", condition: "general" },
    { from: "intake", to: "triage", condition: "booking" },
    { from: "general", to: "end", condition: "answered" },
    { from: "triage", to: "memory", condition: "triaged" },
    { from: "memory", to: "decision", condition: "urgent" },
    { from: "memory", to: "scheduling", condition: "routine" },
    { from: "memory", to: "end", condition: "error" },
    { from: "scheduling", to: "decision", condition: "ready" },
    { from: "scheduling", to: "end", condition: "needs choice" },
    { from: "decision", to: "end", condition: "done" },
  ],
};

const nodePositions: Record<string, { x: number; y: number }> = {
  intake: { x: 50, y: 10 },
  general: { x: 22, y: 28 },
  triage: { x: 68, y: 28 },
  memory: { x: 68, y: 45 },
  scheduling: { x: 68, y: 63 },
  decision: { x: 36, y: 78 },
  end: { x: 68, y: 91 },
};

function pairKey(from: string, to: string) {
  return `${from}->${to}`;
}

interface LangGraphPanelProps {
  trace?: string[];
  topology?: GraphTopology;
  isRunning?: boolean;
}

export function LangGraphPanel({ trace = [], topology, isRunning = false }: LangGraphPanelProps) {
  const graph = topology?.nodes?.length ? topology : fallbackTopology;
  const activeNodes = new Set(trace);
  const activeEdges = new Set(trace.slice(0, -1).map((node, index) => pairKey(node, trace[index + 1])));
  const latestNode = trace.at(-1);

  return (
    <Card className="flex h-[min(780px,calc(100vh-5rem))] min-h-[520px] flex-col overflow-hidden border-border/70 bg-card/95 shadow-xl backdrop-blur lg:min-h-[620px]">
      <CardHeader className="border-b bg-card/90 px-4 py-4">
        <div className="flex items-center justify-between gap-3">
          <CardTitle className="flex items-center gap-2 text-base font-semibold">
            <Activity className="h-4 w-4 text-primary" />
            LangGraph
          </CardTitle>
          <Badge variant={isRunning ? "default" : trace.length ? "secondary" : "outline"} className="shrink-0">
            {isRunning ? "Running" : trace.length ? "Latest path" : "Idle"}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="flex flex-1 flex-col gap-4 p-4">
        <div className="relative min-h-[430px] flex-1 rounded-lg border bg-background/80">
          <svg className="absolute inset-0 h-full w-full" viewBox="0 0 100 100" aria-hidden="true">
            <defs>
              <marker id="graph-arrow" markerHeight="6" markerWidth="6" orient="auto" refX="5" refY="3">
                <path d="M0,0 L6,3 L0,6 Z" className="fill-muted-foreground" />
              </marker>
              <marker id="graph-arrow-active" markerHeight="6" markerWidth="6" orient="auto" refX="5" refY="3">
                <path d="M0,0 L6,3 L0,6 Z" className="fill-primary" />
              </marker>
            </defs>
            {graph.edges.map((edge) => {
              const from = nodePositions[edge.from];
              const to = nodePositions[edge.to];
              if (!from || !to) return null;
              const isActive = activeEdges.has(pairKey(edge.from, edge.to));
              return (
                <line
                  key={pairKey(edge.from, edge.to)}
                  x1={from.x}
                  y1={from.y}
                  x2={to.x}
                  y2={to.y}
                  markerEnd={`url(#${isActive ? "graph-arrow-active" : "graph-arrow"})`}
                  className={cn(
                    "stroke-muted-foreground/30 transition-colors",
                    isActive && "stroke-primary"
                  )}
                  strokeWidth={isActive ? 1.2 : 0.7}
                />
              );
            })}
          </svg>
          {graph.nodes.map((node) => {
            const position = nodePositions[node.id];
            if (!position) return null;
            const isActive = activeNodes.has(node.id);
            const isLatest = latestNode === node.id;
            return (
              <div
                key={node.id}
                className={cn(
                  "absolute w-[118px] -translate-x-1/2 -translate-y-1/2 rounded-lg border bg-card px-3 py-2 text-left shadow-sm transition-all",
                  isActive && "border-primary bg-primary/5 shadow-md",
                  isLatest && "ring-2 ring-primary/30",
                  isRunning && node.id === "intake" && !trace.length && "border-primary/70"
                )}
                style={{ left: `${position.x}%`, top: `${position.y}%` }}
              >
                <div className="flex items-center gap-2">
                  <span
                    className={cn(
                      "h-2 w-2 rounded-full bg-muted-foreground/40",
                      isActive && "bg-primary",
                      isRunning && node.id === "intake" && !trace.length && "animate-pulse bg-primary"
                    )}
                  />
                  <div className="truncate text-sm font-medium">{node.label}</div>
                </div>
                <div className="mt-1 line-clamp-2 text-[11px] leading-snug text-muted-foreground">
                  {node.description}
                </div>
              </div>
            );
          })}
        </div>
        <div className="rounded-lg border bg-background/80 p-3">
          <div className="mb-2 flex items-center gap-2 text-xs font-medium uppercase text-muted-foreground">
            <CircleDotDashed className="h-3.5 w-3.5" />
            Route
          </div>
          <div className="flex flex-wrap gap-1.5">
            {trace.length ? (
              trace.map((node) => {
                const label = graph.nodes.find((item) => item.id === node)?.label || node;
                return (
                  <Badge key={`${node}-${label}`} variant="secondary" className="rounded-md">
                    {label}
                  </Badge>
                );
              })
            ) : (
              <span className="text-sm text-muted-foreground">Send a message to highlight the workflow path.</span>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
