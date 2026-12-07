'use client';

import { useState } from 'react';
import { Check, Copy, Download, PenLine, AlertTriangle, ShieldCheck } from 'lucide-react';
import { LeadRecord, OutreachDraft } from '@/lib/types';
import { Stepper } from '../ui/Stepper';

const CH_META: Record<OutreachDraft['channel'], { label: string; unit: 'words' | 'chars'; max: number; hasSubject: boolean }> = {
  cold_email: { label: 'Cold email', unit: 'words', max: 120, hasSubject: true },
  followup_email: { label: 'Follow-up (day 3)', unit: 'words', max: 150, hasSubject: true },
  linkedin_note: { label: 'LinkedIn note', unit: 'chars', max: 200, hasSubject: false },
  linkedin_dm: { label: 'LinkedIn DM', unit: 'chars', max: 500, hasSubject: false },
};

function measure(draft: OutreachDraft) {
  const meta = CH_META[draft.channel];
  const txt = (draft.body || '').trim();
  const count = meta.unit === 'words' ? (txt ? txt.split(/\s+/).length : 0) : txt.length;
  const ratio = count / meta.max;
  const state = ratio > 1 ? 'over' : ratio > 0.85 ? 'warn' : 'ok';
  return { count, max: meta.max, unit: meta.unit, state };
}

export function OutreachEditor({
  lead,
  drafts,
  mode,
  onChangeMode,
  onBackToDossier,
  onSaveDraft,
  onRegenerate,
  onApproveAll,
  onToast,
}: {
  lead: LeadRecord;
  drafts: OutreachDraft[];
  mode: 'outreach' | 'export';
  onChangeMode: (m: 'outreach' | 'export') => void;
  onBackToDossier: () => void;
  onSaveDraft: (draftId: string, subject: string | null, body: string) => Promise<void>;
  onRegenerate: (draftId: string, feedback: string) => Promise<void>;
  onApproveAll: () => Promise<void>;
  onToast: (msg: string) => void;
}) {
  const [idx, setIdx] = useState(0);
  const [feedback, setFeedback] = useState('');
  const [busy, setBusy] = useState(false);
  const [localEdits, setLocalEdits] = useState<Record<string, { subject: string; body: string }>>({});

  const current = drafts[idx];
  const allApproved = drafts.length > 0 && drafts.every(d => d.status === 'approved');

  if (!current) {
    return (
      <div className="bg-surface border border-borderc rounded-2xl p-5 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
        <h3 className="text-[16px] font-bold mb-1.5 text-textc">No outreach drafts available yet</h3>
        <p className="text-mutedc text-[14px] mb-4">This run did not generate outreach drafts. Return to the dossier or re-run research.</p>
        <button
          type="button"
          onClick={onBackToDossier}
          className="px-4 py-2 rounded-xl bg-accent text-white font-semibold"
        >
          Back to dossier
        </button>
      </div>
    );
  }

  const edited = localEdits[current.id] ?? {
    subject: current.subject || '',
    body: current.body || '',
  };
  const metric = measure({ ...current, body: edited.body });
  const meta = CH_META[current.channel];

  async function handleBlurSave() {
    if (edited.body === current.body && edited.subject === (current.subject || '')) return;
    try {
      await onSaveDraft(current.id, meta.hasSubject ? edited.subject : '', edited.body);
      onToast('Draft saved');
    } catch (e) {
      onToast(e instanceof Error ? e.message : 'Save failed');
    }
  }

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(edited.body);
      onToast('Message copied');
    } catch {
      onToast('Select the text and copy it');
    }
  }

  async function handleRewrite() {
    if (!feedback.trim()) {
      onToast('Enter feedback or pick a chip');
      return;
    }
    setBusy(true);
    try {
      await onRegenerate(current.id, feedback.trim());
      setLocalEdits(prev => {
        const copy = { ...prev };
        delete copy[current.id];
        return copy;
      });
      setFeedback('');
      onToast('Rewritten with feedback');
    } catch (e) {
      onToast(e instanceof Error ? e.message : 'Rewrite failed');
    } finally {
      setBusy(false);
    }
  }

  if (mode === 'export') {
    const validAll = drafts.every(d => d.body.trim() && measure(d).state !== 'over');
    return (
      <div>
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-2xl font-extrabold text-textc">Approve and export</h2>
          <button type="button" onClick={() => onChangeMode('outreach')} className="text-[14px] text-accent font-semibold hover:underline">
            Back to drafts
          </button>
        </div>
        <Stepper current={3} />

        <div className="bg-surface border border-borderc rounded-2xl p-5 mb-3.5 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
          {drafts.map(d => {
            const m = measure(d);
            const ok = Boolean(d.body.trim()) && m.state !== 'over';
            return (
              <div key={d.id} className="flex items-center gap-3 py-2.5 border-t border-borderc first:border-t-0">
                <span className={ok ? 'text-okc' : 'text-badc'}>
                  {ok ? <Check className="w-4 h-4" /> : <AlertTriangle className="w-4 h-4" />}
                </span>
                <div>
                  <b className="text-textc">{CH_META[d.channel].label}</b>
                  <div className="text-mutedc text-[13px]">
                    {m.count} / {m.max} {m.unit} {ok ? '' : '(too long — edit before approving)'}
                  </div>
                </div>
              </div>
            );
          })}
          <p className="text-mutedc text-[13.5px] my-3">Nothing is sent automatically. You review and send yourself.</p>

          {allApproved ? (
            <div className="flex items-center gap-3.5 pt-1">
              <span className="relative inline-grid place-items-center w-11 h-11 rounded-xl bg-[#eff6ff] border border-[#bfdbfe] text-accent burst-ring">
                <ShieldCheck className="w-6 h-6" />
              </span>
              <div>
                <b className="text-textc">All drafts approved</b>
                <div className="text-mutedc text-[14px]">Export unlocked below.</div>
              </div>
            </div>
          ) : (
            <button
              type="button"
              disabled={!validAll || busy}
              onClick={async () => {
                setBusy(true);
                try {
                  await onApproveAll();
                  onToast('All drafts approved');
                } finally {
                  setBusy(false);
                }
              }}
              className="w-full sm:w-auto px-5 py-2.5 rounded-xl bg-accent text-white font-semibold disabled:opacity-45"
            >
              Approve all drafts
            </button>
          )}
        </div>

        <div className="bg-surface border border-borderc rounded-2xl p-5 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
          <h3 className="text-[16px] font-bold mb-3 text-textc">Export</h3>
          <div className="flex flex-wrap gap-2.5">
            <a
              href={allApproved ? `/api/leads/${lead.id}/export?format=csv` : undefined}
              className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-[#cbd5e1] bg-surface2 text-textc font-semibold ${
                allApproved ? 'hover:border-accent' : 'opacity-45 pointer-events-none'
              }`}
            >
              <Download className="w-4 h-4" /> Download CSV
            </a>
            <a
              href={allApproved ? `/api/leads/${lead.id}/export?format=json` : undefined}
              className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-[#cbd5e1] bg-surface2 text-textc font-semibold ${
                allApproved ? 'hover:border-accent' : 'opacity-45 pointer-events-none'
              }`}
            >
              <Download className="w-4 h-4" /> Download JSON
            </a>
          </div>
          {!allApproved && <p className="text-mutedc text-[13.5px] mt-2">Approve all drafts to unlock export.</p>}
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-2xl font-extrabold text-textc">Outreach drafts</h2>
        <span
          className={`px-3 py-1 rounded-full text-[13px] font-medium border ${
            allApproved
              ? 'bg-[#ecfdf5] border-[#22c55e] text-[#15803d]'
              : 'bg-white border-[#cbd5e1] text-textc'
          }`}
        >
          {allApproved ? 'Approved' : 'Pending approval'}
        </span>
      </div>
      <Stepper current={2} />

      <div className="flex gap-1 overflow-x-auto border-b border-borderc mb-4">
        {drafts.map((d, i) => (
          <button
            key={d.id}
            type="button"
            onClick={() => setIdx(i)}
            className={`px-3.5 py-2.5 text-[15px] whitespace-nowrap border-b-2 transition-colors ${
              i === idx
                ? 'text-textc border-accent font-semibold'
                : 'text-mutedc border-transparent hover:text-textc'
            }`}
          >
            {CH_META[d.channel].label}
          </button>
        ))}
      </div>

      <div className="bg-surface border border-borderc rounded-2xl p-5 mb-4 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
        {meta.hasSubject && (
          <div className="mb-3">
            <label htmlFor="draft-subject" className="block text-[13.5px] text-mutedc mb-1.5">
              Subject
            </label>
            <input
              id="draft-subject"
              value={edited.subject}
              onChange={e => setLocalEdits(p => ({ ...p, [current.id]: { ...edited, subject: e.target.value } }))}
              onBlur={handleBlurSave}
              className="w-full bg-surface2 border border-[#cbd5e1] rounded-xl px-3.5 py-2.5 text-textc focus:outline-none focus:border-accent"
            />
          </div>
        )}

        <label htmlFor="draft-body" className="block text-[13.5px] text-mutedc mb-1.5">
          Message
        </label>
        <textarea
          id="draft-body"
          rows={7}
          value={edited.body}
          onChange={e => setLocalEdits(p => ({ ...p, [current.id]: { ...edited, body: e.target.value } }))}
          onBlur={handleBlurSave}
          className={`w-full bg-surface2 border border-[#cbd5e1] rounded-xl px-3.5 py-2.5 text-textc leading-relaxed focus:outline-none focus:border-accent transition-opacity ${
            busy ? 'opacity-40' : ''
          }`}
        />

        <div className="flex flex-wrap items-center justify-between gap-2 mt-3">
          <span
            className={`text-[13.5px] font-semibold ${
              metric.state === 'over' ? 'text-badc' : metric.state === 'warn' ? 'text-amberc' : 'text-textc'
            }`}
          >
            {metric.count} / {metric.max} {metric.unit}
          </span>
          <span className="text-mutedc text-[13.5px]">
            Version {current.version} · {current.status === 'approved' ? 'approved' : 'saved'}
          </span>
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-[#cbd5e1] bg-white text-textc text-[14px] font-semibold hover:border-accent"
          >
            <Copy className="w-4 h-4" /> Copy
          </button>
        </div>

        <label htmlFor="regen-fb" className="block text-[13.5px] text-mutedc mt-4 mb-2">
          Ask for a change
        </label>
        <div className="flex flex-wrap gap-2 mb-2.5">
          {['Make it shorter', 'Focus on SEO speed', 'More casual'].map(chip => (
            <button
              key={chip}
              type="button"
              onClick={() => setFeedback(chip)}
              className="px-3 py-1 rounded-full text-[13px] border border-[#cbd5e1] bg-surface2 text-textc hover:border-accent"
            >
              {chip}
            </button>
          ))}
        </div>
        <div className="flex flex-wrap gap-2">
          <input
            id="regen-fb"
            value={feedback}
            onChange={e => setFeedback(e.target.value)}
            placeholder="Tell the agent what to change"
            className="flex-1 min-w-[180px] bg-white border border-[#cbd5e1] rounded-xl px-3.5 py-2.5 text-textc focus:outline-none focus:border-accent"
          />
          <button
            type="button"
            disabled={busy}
            onClick={handleRewrite}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-[#cbd5e1] bg-white text-textc font-semibold hover:border-accent disabled:opacity-45"
          >
            <PenLine className="w-4 h-4" /> {busy ? 'Rewriting...' : 'Rewrite'}
          </button>
        </div>
      </div>

      <button
        type="button"
        onClick={async () => {
          await handleBlurSave();
          onChangeMode('export');
        }}
        className="w-full px-5 py-3 rounded-xl bg-accent text-white font-semibold hover:brightness-105"
      >
        {allApproved ? 'Go to export' : 'Go to approve'}
      </button>
    </div>
  );
}
