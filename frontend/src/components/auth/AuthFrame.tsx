import type { ReactNode } from 'react';
import heroImage from '@/assets/hero-travel.jpg';

export default function AuthFrame({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: ReactNode;
}) {
  return (
    <main className="mx-auto max-w-5xl px-4 py-8 sm:px-8 sm:py-14">
      <div className="overflow-hidden rounded-2xl border bg-card shadow-soft md:grid md:min-h-[29rem] md:grid-cols-[1fr_1.1fr]">
        <div className="relative hidden bg-[#133b3c] md:block">
          <img
            src={heroImage}
            alt=""
            className="absolute inset-0 size-full object-cover object-[58%_center]"
          />
          <div className="absolute inset-0 bg-[#133b3c]/25" />
        </div>
        <div className="px-5 py-8 sm:px-10 sm:py-10 lg:px-14">
          <h1 className="text-2xl font-bold sm:text-3xl">{title}</h1>
          {description && (
            <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
              {description}
            </p>
          )}
          <div className="mt-6">{children}</div>
        </div>
      </div>
    </main>
  );
}
