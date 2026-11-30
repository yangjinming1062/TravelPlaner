import { ArrowUpRight } from 'lucide-react';
import type { Evidence } from '@/types/planning';

function externalUrl(url: string | null) {
  if (!url) return null;
  try {
    const target = new URL(url);
    return target.protocol === 'http:' || target.protocol === 'https:'
      ? target.href
      : null;
  } catch {
    return null;
  }
}

export function PlaceLink({ url }: { url: string | null }) {
  const href = externalUrl(url);
  if (!href) return null;
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline"
    >
      查看地图 <ArrowUpRight className="size-3.5" aria-hidden />
    </a>
  );
}

export function RouteReferences({
  ids,
  evidence,
}: {
  ids: string[];
  evidence: Evidence[];
}) {
  const citations = ids
    .map((id) => evidence.find((source) => source.id === id))
    .filter((source) => source !== undefined);
  if (!citations.length) return null;
  return (
    <ul
      aria-label="该路段的资料"
      className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-sm"
    >
      {citations.map(({ id, title }) => (
        <li key={id}>
          <a
            className="text-primary underline decoration-primary/30 underline-offset-4 hover:decoration-current"
            href={`#${encodeURIComponent(`evidence-${id}`)}`}
          >
            {title}
          </a>
        </li>
      ))}
    </ul>
  );
}

export function ItineraryReferences({
  evidence,
  sources,
}: {
  evidence: Evidence[];
  sources: string[];
}) {
  if (!evidence.length && !sources.length) return null;
  return (
    <section
      aria-labelledby="sources-heading"
      className="rounded-xl border bg-card p-5 sm:p-6"
    >
      <h2 id="sources-heading" className="text-xl font-semibold">
        参考资料
      </h2>
      {sources.length > 0 && (
        <p className="mt-2 text-sm text-muted-foreground">
          {sources.join(' · ')}
        </p>
      )}
      <ul className="mt-3 divide-y">
        {evidence.map(({ id, title, provider, url }) => {
          const href = externalUrl(url);
          return (
            <li
              key={id}
              id={`evidence-${id}`}
              className="flex scroll-mt-4 flex-wrap items-baseline justify-between gap-x-3 gap-y-1 py-2.5 text-sm target:bg-muted print:break-inside-avoid"
            >
              {href ? (
                <a
                  href={href}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 break-words font-medium text-primary hover:underline"
                >
                  {title}{' '}
                  <ArrowUpRight className="size-3.5 shrink-0" aria-hidden />
                </a>
              ) : (
                <span>{title}</span>
              )}
              <span className="text-muted-foreground">{provider}</span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
