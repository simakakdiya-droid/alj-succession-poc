"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Bot, Check, PencilLine, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { RecordLink, StatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage } from "@/lib/api";
import type { AISuggestion } from "@/lib/types";

/**
 * Shared AI suggestion panel (PDF §5): shows suggestion, reasons, evidence links,
 * inference vs. missing data, provider label, and Accept / Edit / Reject.
 * Nothing the AI produces takes effect until a person decides here.
 */
export function AISuggestionPanel({
  suggestion,
  canDecide = true,
  editableField = "narrative",
  onDecided,
  children,
}: {
  suggestion: AISuggestion;
  canDecide?: boolean;
  editableField?: string;
  onDecided?: (s: AISuggestion) => void;
  children?: React.ReactNode;
}) {
  const qc = useQueryClient();
  const s = suggestion;
  const [editing, setEditing] = useState(false);
  const [rejecting, setRejecting] = useState(false);
  const initialText = String((s.output.structured?.[editableField] as string | undefined) ?? s.output.narrative ?? "");
  const [text, setText] = useState(initialText);
  const [comment, setComment] = useState("");

  const m = useMutation({
    mutationFn: (body: { decision: string; edited_output?: Record<string, unknown>; comment?: string }) =>
      api.post<AISuggestion>(`/api/ai/suggestions/${s.id}/decision`, body),
    onSuccess: (res) => {
      toast.success(`Suggestion ${res.status.toLowerCase()}`);
      setEditing(false);
      setRejecting(false);
      qc.invalidateQueries();
      onDecided?.(res);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const isLocal = s.provider === "local-deterministic";
  const decided = s.status !== "PENDING";

  return (
    <Card className="border-violet-200 bg-violet-50/40" data-testid="ai-panel">
      <CardHeader className="pb-2">
        <CardTitle className="flex flex-wrap items-center gap-2 text-sm">
          <Bot className="size-4 text-violet-700" />
          AI suggestion · {s.feature.replaceAll("_", " ")}
          <StatusBadge value={s.status} />
          <span
            className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${isLocal ? "border-amber-300 bg-amber-50 text-amber-800" : "border-violet-300 bg-violet-100 text-violet-800"}`}
            title={`provider=${s.provider} model=${s.model}`}
          >
            {s.output.provider_label}
          </span>
          <span className="text-xs font-normal text-muted-foreground">{s.duration_ms} ms</span>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        {editing ? (
          <Textarea value={text} onChange={(e) => setText(e.target.value)} rows={8} aria-label="Edit suggestion" />
        ) : (
          <div className="whitespace-pre-wrap leading-relaxed">{s.final_output?.narrative ? String(s.final_output.narrative) : s.output.narrative}</div>
        )}
        {children}
        {s.output.evidence?.length > 0 && (
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Evidence used (from records)</div>
            <ul className="mt-1 list-disc pl-5">
              {s.output.evidence.map((e, i) => (
                <li key={i}>
                  <RecordLink href={e.link}>{e.label}</RecordLink>
                </li>
              ))}
            </ul>
          </div>
        )}
        {s.output.inferences?.length > 0 && (
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Inferences (not facts — check before relying)</div>
            <ul className="mt-1 list-disc pl-5 text-muted-foreground">
              {s.output.inferences.map((t, i) => (
                <li key={i}>{t}</li>
              ))}
            </ul>
          </div>
        )}
        {s.output.missing?.length > 0 && (
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Missing or insufficient information</div>
            <ul className="mt-1 list-disc pl-5 text-amber-800">
              {s.output.missing.map((t, i) => (
                <li key={i}>{t}</li>
              ))}
            </ul>
          </div>
        )}
        <p className="text-xs text-muted-foreground">{s.output.human_check}</p>
        {decided && s.decision_comment && <p className="text-xs">Decision note: {s.decision_comment}</p>}
        {!decided && canDecide && (
          <div className="space-y-2 border-t pt-3">
            {rejecting && (
              <Textarea placeholder="Reason for rejecting (required)" value={comment} onChange={(e) => setComment(e.target.value)} rows={2} />
            )}
            <div className="flex flex-wrap gap-2">
              {!editing && !rejecting && (
                <>
                  <Button size="sm" onClick={() => m.mutate({ decision: "ACCEPT" })} disabled={m.isPending}>
                    <Check className="size-4" /> Accept
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => setEditing(true)}>
                    <PencilLine className="size-4" /> Edit
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => setRejecting(true)}>
                    <X className="size-4" /> Reject
                  </Button>
                </>
              )}
              {editing && (
                <>
                  <Button
                    size="sm"
                    disabled={m.isPending || !text.trim()}
                    onClick={() => m.mutate({ decision: "EDIT", edited_output: { ...s.output.structured, [editableField]: text, narrative: text } })}
                  >
                    Save edited version
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => setEditing(false)}>
                    Cancel
                  </Button>
                </>
              )}
              {rejecting && (
                <>
                  <Button size="sm" variant="destructive" disabled={m.isPending || !comment.trim()} onClick={() => m.mutate({ decision: "REJECT", comment })}>
                    Confirm reject
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => setRejecting(false)}>
                    Cancel
                  </Button>
                </>
              )}
            </div>
          </div>
        )}
        {!decided && !canDecide && <p className="text-xs text-muted-foreground">You can view this suggestion but another role must decide on it.</p>}
      </CardContent>
    </Card>
  );
}
