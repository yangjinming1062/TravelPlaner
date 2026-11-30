import { BedDouble, CalendarDays, MapPin } from 'lucide-react';
import { PlaceLink } from './ItineraryReferences';
import { RouteLegs } from './RouteInfo';
import { formatCalendarDate } from '@/lib/format';
import type { PlanResult } from '@/types/planning';

export function DailyPlanList({ plan }: { plan: PlanResult }) {
  return (
    <section aria-labelledby="daily-heading" className="space-y-4">
      <h2 id="daily-heading" className="text-xl font-semibold">
        逐日行程
      </h2>
      {plan.daily_plan.map((day, index) => (
        <article
          key={day.date}
          id={`day-${day.date}`}
          className="scroll-mt-4 rounded-xl border bg-card target:ring-2 target:ring-ring"
        >
          <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1 border-b px-5 py-4 sm:px-6 print:break-after-avoid">
            <h3 className="flex items-center gap-2 text-base font-semibold">
              <CalendarDays className="size-4 text-primary" aria-hidden /> 第{' '}
              {index + 1} 天
            </h3>
            <time dateTime={day.date} className="text-sm text-muted-foreground">
              {formatCalendarDate(day.date)}
            </time>
          </header>
          <div className="space-y-5 p-5 sm:p-6">
            {day.route_plan.length > 0 && (
              <div className="space-y-3">
                <h4 className="font-medium">当日交通</h4>
                <RouteLegs
                  legs={day.route_plan}
                  evidence={plan.evidence}
                  currency={plan.currency}
                />
              </div>
            )}
            {day.activities.length > 0 ? (
              <ol aria-label="游览安排" className="space-y-4">
                {day.activities.map((activity, index) => (
                  <li
                    key={index}
                    className="grid gap-x-3 gap-y-1.5 border-l-2 border-primary/25 pl-3 sm:grid-cols-[5.25rem_1fr] print:break-inside-avoid"
                  >
                    <div className="text-sm font-semibold tabular-nums text-primary">
                      {activity.time}
                    </div>
                    <div className="min-w-0 space-y-1">
                      <h4 className="font-semibold">{activity.name}</h4>
                      {activity.description && (
                        <p className="whitespace-pre-line text-sm leading-relaxed text-muted-foreground">
                          {activity.description}
                        </p>
                      )}
                      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
                        {activity.location && (
                          <span className="inline-flex items-center gap-1">
                            <MapPin className="size-3.5 shrink-0" aria-hidden />{' '}
                            {activity.location}
                          </span>
                        )}
                        <PlaceLink url={activity.source_url} />
                      </div>
                    </div>
                  </li>
                ))}
              </ol>
            ) : (
              <p className="text-sm text-muted-foreground">当天无游览安排。</p>
            )}
            <div className="flex items-start gap-2 rounded-lg bg-muted/55 p-3 text-sm print:break-inside-avoid">
              <BedDouble
                className="mt-0.5 size-4 shrink-0 text-primary"
                aria-hidden
              />
              <div className="space-y-1">
                <h4 className="font-semibold">{day.accommodation.name}</h4>
                <p className="text-muted-foreground">
                  {day.accommodation.type}
                  {day.accommodation.price_range &&
                    day.accommodation.price_range !== '—' &&
                    ` · ${day.accommodation.price_range}`}
                </p>
                {day.accommodation.description &&
                  day.accommodation.description !== day.notes && (
                    <p className="whitespace-pre-line leading-relaxed text-muted-foreground">
                      {day.accommodation.description}
                    </p>
                  )}
                <PlaceLink url={day.accommodation.source_url} />
              </div>
            </div>
            {day.notes && (
              <p className="whitespace-pre-line text-sm leading-relaxed text-muted-foreground">
                {day.notes}
              </p>
            )}
          </div>
        </article>
      ))}
    </section>
  );
}
