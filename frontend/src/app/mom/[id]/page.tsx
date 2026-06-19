"use client";
import { useParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { Navbar } from "@/components/dashboard/navbar";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { MoMViewer } from "@/components/mom/mom-viewer";
import { ExportBar } from "@/components/mom/export-bar";
import { momApi } from "@/lib/api";
import type { MoM } from "@/types";

export default function MoMPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();

  const { data: mom, isLoading, isError } = useQuery<MoM>({
    queryKey: ["mom", id],
    queryFn: () => momApi.get(id),
    retry: 3,
    retryDelay: 2000,
  });

  return (
    <div className="min-h-screen bg-muted/30">
      <Navbar />
      <main className="mx-auto max-w-4xl px-6 py-8">
        <div className="mb-6 flex items-center justify-between">
          <Button variant="ghost" onClick={() => router.push("/")} className="gap-2">
            <ArrowLeft className="h-4 w-4" /> Dashboard
          </Button>
          {mom && <ExportBar meetingId={id} />}
        </div>

        {isLoading && (
          <div className="space-y-4">
            {[...Array(4)].map((_, i) => <div key={i} className="h-40 animate-pulse rounded-xl bg-muted" />)}
          </div>
        )}

        {isError && (
          <Card><CardContent className="py-16 text-center text-muted-foreground">
            Minutes of Meeting are still being generated, or not available yet. Please check back shortly.
          </CardContent></Card>
        )}

        {mom && <MoMViewer mom={mom} />}
      </main>
    </div>
  );
}
