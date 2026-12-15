"use client";

import Link from "next/link";
import { formatRelativeTime, getLanguageColor } from "@/lib/utils";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Eye,
  Copy,
  GitFork,
  Heart,
  Edit,
  Delete,
  Tag,
  FolderPlus,
  ExternalLink,
  MoreHorizontal,
} from "lucide-react";
import { useState } from "react";

interface SnippetCardProps {
  snippet: {
    id: string;
    title: string;
    slug: string;
    description: string | null;
    language: string;
    visibility: string;
    is_pinned: boolean;
    view_count: number;
    copy_count: number;
    fork_count: number;
    like_count: number;
    updated_at: string;
    owner: {
      id: string;
      username: string;
      full_name: string | null;
      avatar_url: string | null;
    };
    tags: Array<{ name: string; color: string }>;
  };
}

export function SnippetCard({ snippet }: SnippetCardProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    const codeResponse = await fetch(`/api/snippets/${snippet.id}/raw`);
    if (codeResponse.ok) {
      const code = await codeResponse.text();
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  return (
    <article
      className="group flex flex-col h-full border rounded-lg bg-card p-4 transition-all hover:shadow-md"
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-2 mb-3">
        <div className="flex items-center gap-2 flex-1 min-w-0">
          <Link
            href={`/snippets/${snippet.id}`}
            className="font-medium text-foreground truncate hover:text-primary"
          >
            {snippet.title}
          </Link>
          {snippet.is_pinned && (
            <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded bg-primary/10 text-primary">
              <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M12 17v5" />
                <path d="M9 12h6" />
                <path d="M12 7v5" />
                <path d="M3 12a9 9 0 1 0 18 0 9 9 0 0 0-18 0" />
              </svg>
            </span>
          )}
          {snippet.visibility === "private" && (
            <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded bg-muted text-muted-foreground" title="Private">
              <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <rect x="2" y="6" width="20" height="12" rx="2" />
                <path d="M12 6V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v2" />
              </svg>
            </span>
          )}
          {snippet.visibility === "unlisted" && (
            <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded bg-yellow-100 text-yellow-700 dark:bg-yellow-900 dark:text-yellow-300" title="Unlisted">
              <ExternalLink className="h-3 w-3" />
            </span>
          )}
        </div>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon" className="opacity-0 group-hover:opacity-100 transition-opacity">
              <MoreHorizontal className="h-4 w-4" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem asChild>
              <Link href={`/snippets/${snippet.id}`}>
                <Eye className="mr-2 h-4 w-4" />
                View
              </Link>
            </DropdownMenuItem>
            <DropdownMenuItem asChild>
              <Link href={`/snippets/${snippet.id}/edit`}>
                <Edit className="mr-2 h-4 w-4" />
                Edit
              </Link>
            </DropdownMenuItem>
            <DropdownMenuItem onClick={handleCopy}>
              <Copy className="mr-2 h-4 w-4" />
              {copied ? "Copied!" : "Copy code"}
            </DropdownMenuItem>
            <DropdownMenuItem asChild>
              <Link href={`/snippets/${snippet.id}/fork`}>
                <GitFork className="mr-2 h-4 w-4" />
                Fork
              </Link>
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem>
              <Tag className="mr-2 h-4 w-4" />
              Add tag
            </DropdownMenuItem>
            <DropdownMenuItem>
              <FolderPlus className="mr-2 h-4 w-4" />
              Add to collection
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem className="text-destructive">
              <Delete className="mr-2 h-4 w-4" />
              Delete
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>

      {/* Description */}
      {snippet.description && (
        <p className="text-sm text-muted-foreground line-clamp-2 mb-3">
          {snippet.description}
        </p>
      )}

      {/* Tags */}
      {snippet.tags.length > 0 && (
        <div className="flex flex-wrap gap-1.5 mb-3">
          {snippet.tags.slice(0, 4).map((tag) => (
            <span
              key={tag.name}
              className="inline-flex items-center rounded px-2 py-0.5 text-xs font-medium"
              style={{
                backgroundColor: `${tag.color}20`,
                color: tag.color,
              }}
            >
              {tag.name}
            </span>
          ))}
          {snippet.tags.length > 4 && (
            <span className="inline-flex items-center rounded px-2 py-0.5 text-xs text-muted-foreground">
              +{snippet.tags.length - 4}
            </span>
          )}
        </div>
      )}

      {/* Footer */}
      <div className="mt-auto flex items-center justify-between pt-3 border-t">
        <div className="flex items-center gap-1">
          <span
            className="inline-flex h-6 w-6 items-center justify-center rounded text-xs font-mono"
            style={{ backgroundColor: `${getLanguageColor(snippet.language)}20`, color: getLanguageColor(snippet.language) }}
            title={snippet.language}
          >
            {snippet.language.substring(0, 3).toUpperCase()}
          </span>
        </div>

        <div className="flex items-center gap-3 text-xs text-muted-foreground">
          <span className="flex items-center gap-1">
            <Eye className="h-3 w-3" />
            {snippet.view_count.toLocaleString()}
          </span>
          <span className="flex items-center gap-1">
            <Copy className="h-3 w-3" />
            {snippet.copy_count.toLocaleString()}
          </span>
          <span className="flex items-center gap-1">
            <GitFork className="h-3 w-3" />
            {snippet.fork_count.toLocaleString()}
          </span>
          <span className="flex items-center gap-1">
            <Heart className="h-3 w-3" />
            {snippet.like_count.toLocaleString()}
          </span>
        </div>

        <span className="text-xs text-muted-foreground whitespace-nowrap">
          {formatRelativeTime(snippet.updated_at)}
        </span>
      </div>
    </article>
  );
}