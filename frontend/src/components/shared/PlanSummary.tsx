import { Wallet } from 'lucide-react';
import { formatMoney } from '@/lib/format';
import type { BudgetBreakdown, PlanResult } from '@/types/planning';

const budgetLabels: Record<keyof BudgetBreakdown, string> = {
  transport: '往返与节点间交通',
  accommodation: '住宿',
  meals_and_local_transport: '餐饮与当地交通',
  activities: '活动与门票',
};

export function BudgetCard({ plan }: { plan: PlanResult }) {
  return (
    <section
      className="rounded-xl border bg-card p-5 sm:p-6 print:mb-5 print:break-inside-avoid"
      aria-labelledby="budget-heading"
    >
      <h2
        id="budget-heading"
        className="flex scroll-mt-4 items-center gap-2 text-lg font-semibold"
      >
        <Wallet className="size-5 text-primary" aria-hidden /> 参考费用
      </h2>
      <p className="mt-3 text-2xl font-bold tabular-nums text-primary">
        {formatMoney(plan.estimated_budget, plan.currency)}
      </p>
      <p className="mt-1 text-sm text-muted-foreground">全体出行者 · 人民币</p>
      <dl className="mt-4 divide-y border-t">
        {(Object.keys(budgetLabels) as (keyof BudgetBreakdown)[]).map((key) => (
          <div key={key} className="flex justify-between gap-3 py-2.5 text-sm">
            <dt className="text-muted-foreground">{budgetLabels[key]}</dt>
            <dd className="shrink-0 tabular-nums">
              {formatMoney(plan.budget_breakdown[key], plan.currency)}
            </dd>
          </div>
        ))}
      </dl>
      <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
        具体价格、班次和营业时间以出行时的查询结果为准。
      </p>
    </section>
  );
}

export function PlanNotes({
  title,
  notes,
}: {
  title: string;
  notes: string[];
}) {
  if (!notes.length) return null;
  return (
    <section className="rounded-xl border bg-card p-5 sm:p-6 print:mb-5">
      <h2 className="text-lg font-semibold">{title}</h2>
      <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-relaxed text-muted-foreground">
        {notes.map((note, index) => (
          <li key={index}>{note}</li>
        ))}
      </ul>
    </section>
  );
}
