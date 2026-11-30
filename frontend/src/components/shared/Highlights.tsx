import { PlaceLink } from './ItineraryReferences';
import type { Highlight } from '@/types/planning';

export function HighlightsList({ highlights }: { highlights: Highlight[] }) {
  if (!highlights.length) return null;
  return (
    <section
      className="rounded-xl border bg-card p-5 sm:p-6 print:mb-5"
      aria-labelledby="highlights-heading"
    >
      <h2 id="highlights-heading" className="text-lg font-semibold">
        行程亮点
      </h2>
      <ul className="mt-3 divide-y">
        {highlights.map((highlight, index) => (
          <li
            key={index}
            className="space-y-1.5 py-3 first:pt-0 last:pb-0 print:break-inside-avoid"
          >
            <h3 className="font-semibold">{highlight.name}</h3>
            <p className="text-sm leading-relaxed text-muted-foreground">
              {highlight.description}
            </p>
            {highlight.best_visit_time && (
              <p className="text-sm text-muted-foreground">
                建议时段 {highlight.best_visit_time.replace('T', ' ')}
              </p>
            )}
            <PlaceLink url={highlight.source_url} />
          </li>
        ))}
      </ul>
    </section>
  );
}
