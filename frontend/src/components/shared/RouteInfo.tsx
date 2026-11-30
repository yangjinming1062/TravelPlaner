import { ArrowRight } from 'lucide-react';
import { RouteReferences } from './ItineraryReferences';
import { formatDistance, formatMoney } from '@/lib/format';
import type { Evidence, PlanResult, RouteLeg } from '@/types/planning';

export function RouteLegs({
  legs,
  evidence,
  currency,
}: {
  legs: RouteLeg[];
  evidence: Evidence[];
  currency: PlanResult['currency'];
}) {
  return (
    <ol className="divide-y">
      {legs.map((leg, index) => (
        <li
          key={index}
          className="space-y-2 py-3 first:pt-0 last:pb-0 print:break-inside-avoid"
        >
          <div className="grid grid-cols-[1fr_auto_1fr] items-start gap-x-2 text-sm sm:gap-x-4">
            <div className="min-w-0">
              <div className="break-words font-semibold">
                {leg.from_location}
              </div>
              <div className="mt-0.5 text-xs text-muted-foreground">
                {leg.from_time.replace('T', ' ')}
              </div>
            </div>
            <ArrowRight
              className="mt-0.5 size-4 text-muted-foreground"
              aria-hidden
            />
            <div className="min-w-0">
              <div className="break-words font-semibold">{leg.to_location}</div>
              <div className="mt-0.5 text-xs text-muted-foreground">
                {leg.to_time.replace('T', ' ')}
              </div>
            </div>
          </div>
          <p className="flex flex-wrap gap-x-2 gap-y-1 text-sm text-muted-foreground">
            <span>{leg.transport_type}</span>
            <span>· {formatDistance(leg.total_distance)}</span>
            {leg.estimated_time && <span>· {leg.estimated_time}</span>}
            <span>· {formatMoney(leg.cost, currency)}</span>
            <span>· {leg.data_source}</span>
          </p>
          {leg.description && (
            <p className="text-sm leading-relaxed text-muted-foreground">
              {leg.description}
            </p>
          )}
          <RouteReferences ids={leg.evidence_ids} evidence={evidence} />
        </li>
      ))}
    </ol>
  );
}
