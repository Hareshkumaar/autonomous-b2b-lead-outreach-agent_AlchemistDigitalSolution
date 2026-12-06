'use client';

import { useState } from 'react';
import { AlertTriangle, PenLine } from 'lucide-react';
import { AgentStep, LeadRecord } from '@/lib/types';
import { ScoreRing } from './ScoreRing';
import { StepCard } from '../studio/StepCard';
import { Stepper } from '../ui/Stepper';

const TABS = ['Overview', 'Company', 'Tech and SEO', 'News', 'Trace'] as const;

export function DossierView({
  lead,
  steps,
  draftsCount,
  onGoOutreach,
  onReRun,
}: {
  lead: LeadRecord;
  steps: AgentStep[];
  draftsCount: number;
  onGoOutreach: () => void;
  onReRun: (url: string) => void;
}) {
  const [tab, setTab] = useState<(typeof TABS)[number]>('Overview');
  const d = lead.dossier;
  const incomplete = lead.fit_score === null || !d;
  const labelText = incomplete
    ? 'Incomplete run'
    : lead.fit_label === 'hot'
    ? 'Strong match'
    : lead.fit_label === 'warm'
    ? 'Warm match'
    : lead.fit_label === 'cold'
    ? 'Low match'
    : 'Scored';

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold text-textc">{lead.company_name || d?.company_name || lead.url}</h2>
          <span className="text-mutedc text-[14px]">{lead.url}</span>
        </div>
        <span
          className={`inline-flex items-center px-3.5 py-1 rounded-full text-[13px] font-semibold border ${
            incomplete
              ? 'bg-[#fffbeb] border-[#d97706] text-[#b45309]'
              : lead.fit_label === 'hot'
              ? 'bg-[#ecfdf5] border-[#22c55e] text-[#15803d]'
              : lead.fit_label === 'warm'
              ? 'bg-[#fffbeb] border-[#d97706] text-[#b45309]'
              : 'bg-surface2 border-[#cbd5e1] text-mutedc'
          }`}
        >
          {labelText}
          {d?.data_quality === 'limited' ? ' · Limited data' : ''}
        </span>
      </div>

      <Stepper current={1} />

      <div className="flex gap-2 overflow-x-auto border-b border-borderc mb-4">
        {TABS.map(t => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={`px-3.5 py-2.5 text-[15px] whitespace-nowrap border-b-2 transition-colors ${
              t === tab
                ? 'text-textc border-accent font-semibold'
                : 'text-mutedc border-transparent hover:text-textc'
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === 'Overview' && (
        <div>
          {incomplete ? (
            <div className="bg-surface border border-[#d97706]/50 rounded-2xl p-5 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
              <h3 className="text-[16px] font-bold mb-1.5 text-textc">Run did not complete</h3>
              <p className="text-mutedc text-[14px] mb-4">
                This lead record was interrupted before scoring and outreach copywriting finished. Re-run the website to generate the full dossier, score, and drafts.
              </p>
              <button
                type="button"
                onClick={() => onReRun(lead.url)}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-accent text-white font-semibold hover:brightness-105"
              >
                Re-run research
              </button>
            </div>
          ) : (
            <>
              {lead.fit_score !== null && <ScoreRing score={lead.fit_score} breakdown={lead.score_breakdown} />}

              <div className="bg-surface border border-borderc rounded-2xl p-5 mb-3.5 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
                <h3 className="text-[16px] font-bold mb-2 text-textc">Top 3 pain points</h3>
                {(lead.pain_points || []).map((p, idx) => (
                  <div key={idx} className="flex gap-3.5 py-3.5 border-t border-borderc first:border-t-0">
                    <div className="grid place-items-center w-10 h-10 rounded-xl bg-[#eff6ff] text-accent flex-none">
                      <AlertTriangle className="w-[18px] h-[18px]" />
                    </div>
                    <div>
                      <b className="block text-textc">{p.title}</b>
                      <p className="text-mutedc text-[14px] mt-0.5">{p.evidence}</p>
                      <p className="text-[13px] text-amberc mt-0.5 font-medium">{p.impact}</p>
                    </div>
                  </div>
                ))}
              </div>

              <div className="bg-surface border border-borderc rounded-2xl p-5 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
                <h3 className="text-[16px] font-bold mb-1.5 text-textc">Recommended pitch</h3>
                <p className="text-mutedc mb-4">{lead.pitch_angle || 'No pitch angle available.'}</p>
                {draftsCount > 0 ? (
                  <button
                    type="button"
                    onClick={onGoOutreach}
                    className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-accent text-white font-semibold hover:brightness-105"
                  >
                    <PenLine className="w-4 h-4" />
                    Review outreach drafts
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => onReRun(lead.url)}
                    className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-accent text-white font-semibold hover:brightness-105"
                  >
                    Re-run to generate drafts
                  </button>
                )}
              </div>
            </>
          )}
        </div>
      )}

      {tab === 'Company' && d && (
        <div className="bg-surface border border-borderc rounded-2xl p-5 space-y-4 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
          <p className="text-textc">{d.summary}</p>
          <div>
            <h3 className="text-[15px] font-bold mb-2 text-textc">Offerings</h3>
            <div className="flex flex-wrap gap-2">
              {d.offerings.map(o => (
                <span key={o} className="px-3 py-1 rounded-full text-[13px] border border-[#cbd5e1] bg-surface2 text-textc">
                  {o}
                </span>
              ))}
            </div>
          </div>
          <div>
            <h3 className="text-[15px] font-bold mb-2 text-textc">Value propositions</h3>
            <div className="flex flex-wrap gap-2">
              {d.value_propositions.map(v => (
                <span key={v} className="px-3 py-1 rounded-full text-[13px] border border-[#cbd5e1] bg-surface2 text-textc">
                  {v}
                </span>
              ))}
            </div>
          </div>
          <div>
            <h3 className="text-[15px] font-bold mb-2 text-textc">Contact and social</h3>
            <div className="flex flex-wrap gap-2">
              {[...d.contacts.emails, ...d.contacts.phones, ...d.socials].map(c => (
                <span key={c} className="px-3 py-1 rounded-full text-[13px] border border-[#cbd5e1] bg-surface2 text-textc">
                  {c}
                </span>
              ))}
            </div>
          </div>
        </div>
      )}

      {tab === 'Tech and SEO' && d && (
        <div className="bg-surface border border-borderc rounded-2xl p-5 space-y-4 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
          <div>
            <h3 className="text-[15px] font-bold mb-2 text-textc">Platform</h3>
            <div className="flex flex-wrap gap-2">
              {d.tech_stack.platform && (
                <span className="px-3 py-1 rounded-full text-[13px] border border-[#cbd5e1] bg-surface2 text-textc">
                  {d.tech_stack.platform}
                </span>
              )}
              {d.tech_stack.frameworks.map(f => (
                <span key={f} className="px-3 py-1 rounded-full text-[13px] border border-[#cbd5e1] bg-surface2 text-textc">
                  {f}
                </span>
              ))}
              {!d.tech_stack.platform && d.tech_stack.frameworks.length === 0 && (
                <span className="text-mutedc text-[14px]">No framework markers detected</span>
              )}
            </div>
          </div>

          <div>
            <h3 className="text-[15px] font-bold mb-2 text-textc">Analytics</h3>
            <div className="flex flex-wrap gap-2">
              {d.tech_stack.analytics.map(a => (
                <span key={a} className="px-3 py-1 rounded-full text-[13px] border border-[#cbd5e1] bg-surface2 text-textc">
                  {a}
                </span>
              ))}
              {d.tech_stack.analytics.length === 0 && <span className="text-mutedc text-[14px]">None detected</span>}
            </div>
          </div>

          <div>
            <h3 className="text-[15px] font-bold mb-2 text-textc">Chat widget</h3>
            <span
              className={`inline-block px-3 py-1 rounded-full text-[13px] border ${
                d.tech_stack.chat_widget
                  ? 'bg-[#ecfdf5] border-[#22c55e] text-[#15803d]'
                  : 'bg-[#fffbeb] border-[#d97706] text-[#b45309]'
              }`}
            >
              {d.tech_stack.chat_widget || 'None found'}
            </span>
          </div>

          <div>
            <h3 className="text-[15px] font-bold mb-2 text-textc">SEO gaps</h3>
            <div className="flex flex-wrap gap-2">
              {d.seo_gaps.map(g => (
                <span key={g} className="px-3 py-1 rounded-full text-[13px] border border-[#d97706] bg-[#fffbeb] text-[#b45309]">
                  {g}
                </span>
              ))}
            </div>
          </div>

          <div>
            <h3 className="text-[15px] font-bold mb-2 text-textc">Performance notes</h3>
            <div className="flex flex-wrap gap-2">
              {d.performance_notes.map(n => (
                <span key={n} className="px-3 py-1 rounded-full text-[13px] border border-[#cbd5e1] bg-surface2 text-textc">
                  {n}
                </span>
              ))}
              {d.performance_notes.length === 0 && <span className="text-mutedc text-[14px]">No notes.</span>}
            </div>
          </div>
        </div>
      )}

      {tab === 'News' && d && (
        <div className="bg-surface border border-borderc rounded-2xl p-5 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
          {d.news_signals.length === 0 ? (
            <p className="text-mutedc">No recent news found.</p>
          ) : (
            d.news_signals.map((n, i) => (
              <div key={i} className="flex items-center gap-3 py-2.5 border-t border-borderc first:border-t-0">
                <span className="px-2.5 py-0.5 rounded-full text-[12px] border border-[#22c55e] bg-[#ecfdf5] text-[#15803d] font-medium">
                  {n.signal}
                </span>
                <div>
                  <div className="text-[14px] font-medium text-textc">{n.title}</div>
                  <div className="text-[12.5px] text-mutedc">
                    {n.source} {n.date ? `· ${n.date}` : ''}
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {tab === 'Trace' && (
        <div>
          {steps.map((s, idx) => (
            <StepCard key={idx} step={s} />
          ))}
        </div>
      )}
    </div>
  );
}
