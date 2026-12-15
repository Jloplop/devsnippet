"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/lib/api";
import { SnippetCard } from "./snippet-card";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Plus, Filter, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";
import Link from "next/link";

export function SnippetList() {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["snippets"],
    queryFn: () => apiClient.snippets.list({ page_size: 20 }),
  });

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center py-12 text-center">
        <p className="text-destructive mb-4">Failed to load snippets</p>
        <Button variant="outline" onClick={() => refetch()}>
          <Loader2 className="mr-2 h-4 w-4" />
          Retry
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Your Snippets</h1>
          <p className="text-muted-foreground">
            Manage and organize your code snippets
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm">
            <Filter className="mr-2 h-4 w-4" />
            Filters
          </Button>
          <Link href="/snippets/new">
            <Button>
              <Plus className="mr-2 h-4 w-4" />
              New Snippet
            </Button>
          </Link>
        </div>
      </div>

      {/* Snippet Grid */}
      <div className={cn(
        "grid gap-4",
        data?.total && data.total > 0
          ? "sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4"
          : ""
      )}>
        {isLoading ? (
          Array.from({ length: 8 }).map((_, i) => (
            <SnippetCardSkeleton key={i} />
          ))
        ) : data?.items.length === 0 ? (
          <div className="col-span-full flex flex-col items-center justify-center py-12 text-center">
            <p className="text-muted-foreground mb-4">No snippets yet</p>
            <Link href="/snippets/new">
              <Button>
                <Plus className="mr-2 h-4 w-4" />
                Create your first snippet
              </Button>
            </Link>
          </div>
        ) : (
          data?.items.map((snippet) => (
            <SnippetCard key={snippet.id} snippet={snippet} />
          ))
        )}
      </div>

      {/* Pagination */}
      {data && data.total_pages > 1 && (
        <div className="flex items-center justify-center gap-2">
          <Button
            variant="outline"
            disabled={!data.has_prev}
            onClick={() => {
              // TODO: implement pagination
            }}
          >
            Previous
          </Button>
          <span className="text-sm text-muted-foreground">
            Page {data.page} of {data.total_pages}
          </span>
          <Button
            variant="outline"
            disabled={!data.has_next}
            onClick={() => {
              // TODO: implement pagination
            }}
          >
            Next
          </Button>
        </div>
      )}
    </div>
  );
}

function SnippetCardSkeleton() {
  return (
    <div className="group flex flex-col h-full border rounded-lg bg-card p-4 transition-shadow hover:shadow-md">
      <div className="flex items-center justify-between mb-3">
        <Skeleton className="h-5 w-3/4" />
        <Skeleton className="h-6 w-6 rounded" />
      </div>
      <Skeleton className="h-4 w-full mb-2" />
      <Skeleton className="h-4 w-2/3 mb-2" />
      <div className="mt-auto flex flex-wrap gap-1.5">
        <Skeleton className="h-5 w-16 rounded" />
        <Skeleton className="h-5 w-20 rounded" />
      </div>
      <div className="mt-4 flex items-center justify-between">
        <Skeleton className="h-8 w-20 rounded-full" />
        <div className="flex gap-1">
          <Skeleton className="h-4 w-4" />
          <Skeleton className="h-4 w-4" />
          <Skeleton className="h-4 w-4" />
        </div>
      </div>
    </div>
  );
}