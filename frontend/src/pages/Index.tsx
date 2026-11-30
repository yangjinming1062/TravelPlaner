import {
  ArrowDown,
  ArrowUpRight,
  MapPin,
  Route,
  Signpost,
  Sparkles,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { PLANNING_MODES, planningModes } from '@/constants/planning';
import heroImage from '@/assets/hero-travel.jpg';
import singleDestination from '@/assets/single-destination.jpg';
import routeTravel from '@/assets/route-travel.jpg';
import multiNode from '@/assets/multi-node.jpg';
import aiRecommend from '@/assets/ai-recommend.jpg';

const modeImages = {
  single: { icon: MapPin, image: singleDestination },
  route: { icon: Route, image: routeTravel },
  multi: { icon: Signpost, image: multiNode },
  smart: { icon: Sparkles, image: aiRecommend },
};

export default function Index() {
  return (
    <main>
      <section className="relative isolate overflow-hidden bg-[#122c33] text-white">
        <img
          src={heroImage}
          alt=""
          className="absolute inset-0 -z-20 size-full object-cover object-[center_60%]"
        />
        <div className="absolute inset-0 -z-10 bg-gradient-to-r from-[#10292f] via-[#10292f]/85 to-[#10292f]/25" />
        <div className="mx-auto flex min-h-[24rem] max-w-7xl items-center px-4 py-14 sm:min-h-[29rem] sm:px-8 sm:py-20">
          <div className="max-w-2xl">
            <h1 className="text-4xl font-bold leading-tight sm:text-6xl sm:leading-tight">
              把想去的地方
              <br />
              排成一段旅程
            </h1>
            <p className="mb-7 mt-5 max-w-md text-base leading-relaxed text-white/95 sm:text-lg">
              从出发地和日期开始，生成包含交通、住宿、逐日游览与参考费用的旅行计划。
            </p>
            <Button
              asChild
              size="lg"
              className="bg-white font-semibold text-[#10423e] hover:bg-teal-50"
            >
              <a href="#planning-modes">
                选择规划模式 <ArrowDown className="ml-2 size-4" aria-hidden />
              </a>
            </Button>
          </div>
        </div>
      </section>

      <section
        id="planning-modes"
        aria-labelledby="mode-heading"
        className="mx-auto max-w-7xl scroll-mt-4 px-4 py-10 sm:px-8 sm:py-14"
      >
        <h2
          id="mode-heading"
          className="mb-5 text-2xl font-semibold sm:text-3xl"
        >
          你想怎么走？
        </h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 lg:gap-5">
          {planningModes.map((mode) => {
            const { icon: Icon, image } = modeImages[mode];
            const { title, description } = PLANNING_MODES[mode];
            return (
              <Link
                key={mode}
                to={`/${mode}/task`}
                className="group flex flex-col overflow-hidden rounded-xl border bg-card transition-shadow hover:shadow-soft focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:outline-none"
              >
                <div className="relative h-36 overflow-hidden bg-muted">
                  <img
                    src={image}
                    alt=""
                    loading="lazy"
                    className="size-full object-cover transition-transform duration-300 group-hover:scale-105 motion-reduce:transform-none"
                  />
                  <span className="absolute bottom-3 left-3 grid size-9 place-items-center rounded-lg bg-card text-primary shadow-sm">
                    <Icon className="size-5" aria-hidden />
                  </span>
                </div>
                <div className="flex-1 p-4">
                  <h3 className="flex items-center justify-between gap-2 text-lg font-semibold">
                    {title}
                    <ArrowUpRight
                      className="size-4 shrink-0 text-primary"
                      aria-hidden
                    />
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                    {description}
                  </p>
                </div>
              </Link>
            );
          })}
        </div>
      </section>
    </main>
  );
}
