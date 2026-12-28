import React from 'react';

/**
 * Shimmering skeleton placeholders that match the final card layout,
 * replacing circular spinners for page-level loading states.
 * Shimmer sweep and pulse are disabled under prefers-reduced-motion.
 */
export const SkeletonCard: React.FC<{ label?: string; rows?: number }> = ({
  label,
  rows = 3,
}) => (
  <div
    aria-busy="true"
    aria-label={label}
    className="rounded-2xl border border-zinc-200 dark:border-white/[0.07] bg-card p-6 space-y-4"
  >
    <div className="h-4 w-1/3 rounded-lg bg-zinc-200/80 dark:bg-white/[0.06] kb-shimmer" />
    {Array.from({ length: rows }).map((_, i) => (
      <div
        key={i}
        className="h-3 rounded-md bg-zinc-200/60 dark:bg-white/[0.04] kb-shimmer"
        style={{ width: `${85 - i * 12}%` }}
      />
    ))}
  </div>
);

export const PageSkeleton: React.FC<{ label?: string }> = ({ label }) => (
  <div aria-busy="true" aria-label={label} className="space-y-5">
    <div className="h-7 w-56 rounded-lg bg-zinc-200/80 dark:bg-white/[0.06] kb-shimmer" />
    <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-4">
      {[0, 1, 2, 3].map((i) => (
        <SkeletonCard key={i} rows={2} />
      ))}
    </div>
    <SkeletonCard rows={4} />
    <SkeletonCard rows={3} />
  </div>
);
