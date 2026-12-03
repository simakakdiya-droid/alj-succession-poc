"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Send } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { AISuggestionPanel } from "@/components/ai-panel";
import { inputCls, PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api";
import type { AISuggestion } from "@/lib/types";

export default function AssistantPage() {
  const [question, setQuestion] = useState("");
  const [answers, setAnswers] = useState<AISuggestion[]>([]);
  const examples = useQuery({ queryKey: ["examples"], queryFn: () => api.get<string[]>("/api/assistant/examples") });
  const ask = useMutation({
    mutationFn: (q: string) => api.post<AISuggestion>("/api/assistant/ask", { question: q }),
    onSuccess: (a) => { setAnswers((x) => [a, ...x]); setQuestion(""); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <>
      <PageHeader title="Ask a question" subtitle="Plain-English questions about succession data. Answers only use records you are allowed to see, and link back to the source records." />
      <Card className="mb-4">
        <CardContent className="grid gap-3 pt-4">
          <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (question.trim().length >= 3) ask.mutate(question); }}>
            <input className={inputCls} placeholder="e.g. Which Finance roles have no Ready Now successor?" value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={500} aria-label="Question" />
            <Button type="submit" disabled={ask.isPending || question.trim().length < 3}><Send className="size-4" /> Ask</Button>
          </form>
          <div className="flex flex-wrap gap-1">
            {examples.data?.map((x) => <button key={x} className="rounded-full border px-2 py-0.5 text-xs hover:bg-muted" onClick={() => ask.mutate(x)}>{x}</button>)}
          </div>
          <p className="text-xs text-muted-foreground">Local demo: questions are matched to a fixed set of permission-scoped queries (no language model). Mark answers useful or not with Accept / Reject.</p>
        </CardContent>
      </Card>
      <div className="grid gap-4">
        {answers.map((a) => (
          <div key={a.id}>
            <div className="mb-1 text-sm font-medium">Q: {String(a.output.structured.question)}</div>
            <AISuggestionPanel suggestion={a} onDecided={(s) => setAnswers((x) => x.map((y) => (y.id === s.id ? s : y)))} />
          </div>
        ))}
      </div>
    </>
  );
}
