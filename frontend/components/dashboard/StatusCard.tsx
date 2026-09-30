"use client";

import { Badge } from "@/components/ui/Badge";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";

type Status = "ok" | "error" | "loading" | "planned";

const statusLabel: Record<Status, string> = {
  ok: "Operational",
  error: "Unavailable",
  loading: "Checking…",
  planned: "Planned",
};

const badgeVariant = {
  ok: "ok",
  error: "error",
  loading: "loading",
  planned: "neutral",
} as const;

export function StatusCard({
  title,
  status,
  description,
  endpoint,
}: {
  title: string;
  status: Status;
  description: string;
  endpoint: string;
}) {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-start justify-between gap-3">
          <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
          <Badge variant={badgeVariant[status]}>{statusLabel[status]}</Badge>
        </div>
      </CardHeader>
      <CardContent>
        <p className="text-sm leading-relaxed text-slate-600">{description}</p>
        <p className="mt-3 truncate rounded bg-slate-50 px-2 py-1 font-mono text-xs text-slate-500">
          {endpoint}
        </p>
      </CardContent>
    </Card>
  );
}
