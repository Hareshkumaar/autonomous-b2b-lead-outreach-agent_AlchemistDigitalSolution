'use client';

import { useEffect, useState } from 'react';
import { LeadRecord } from '@/lib/types';

export function ScoreRing({
  score,
  breakdown,
}: {
  score: number;
  breakdown: LeadRecord['score_breakdown'];
}) {
  const [animScore, setAnimScore] = useState(0);
  const circumference = 351.9;
  const offset = circumference * (1 - animScore / 100);

  useEffect(() => {
    const id = requestAnimationFrame(() => setAnimScore(score));
    return () => cancelAnimationFrame(id);
  }, [score]);

  const bars = breakdown
    ? [
        { name: 'Industry fit', item: breakdown.industry_fit },
        { name: 'Tech gap opportunity', item: breakdown.tech_gap_opportunity },
        { name: 'Growth signals', item: breakdown.growth_signals },
      ]
    : [];

  return (
    <div className="bg-[#141d2e] text-white rounded-2xl p-5 mb-4 shadow-sm">
      <div className="flex flex-wrap items-center gap-6">
        <div className="relative w-[130px] h-[130px] flex-none">
          <svg viewBox="0 0 130 130" width="130" height="130" className="-rotate-90">
            <circle cx="65" cy="65" r="56" fill="none" strokeWidth="10" stroke="#2c374b" />
            <circle
              cx="65"
              cy="65"
              r="56"
              fill="none"
              strokeWidth="10"
              stroke="#7fa2ff"
              strokeDasharray={circumference}
              strokeDashoffset={offset}
              strokeLinecap="round"
              className="transition-all duration-700 ease-out"
            />
          </svg>
          <b className="absolute inset-0 grid place-items-center text-[36px] font-extrabold text-white">
            {animScore}
          </b>
        </div>

        <div className="flex-1 min-w-[220px] space-y-3.5">
          {bars.map(({ name, item }) => {
            const pct = item.max > 0 ? Math.round((item.score / item.max) * 100) : 0;
            return (
              <div key={name}>
                <div className="flex justify-between text-[14px] mb-1.5">
                  <span className="font-semibold text-white">{name}</span>
                  <span className="text-[#94a3b8]">
                    {item.score} / {item.max}
                  </span>
                </div>
                <div className="h-2 rounded-full bg-[#2c374b] overflow-hidden">
                  <div
                    className="h-full bg-[#7fa2ff] rounded-full transition-all duration-700"
                    style={{ width: `${pct}%` }}
                  />
                </div>
                <p className="text-[12.5px] text-[#94a3b8] mt-1">{item.reason}</p>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
