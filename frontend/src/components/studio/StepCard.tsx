'use client';

import { useState } from 'react';
import {
  CheckCircle2,
  ChevronDown,
  Clock,
  Cpu,
  FileText,
  Globe,
  Loader2,
  Newspaper,
  PenLine,
  Target,
  XCircle,
} from 'lucide-react';
import { AgentStep } from '@/lib/types';

function stepIcon(label: string) {
  const low = label.toLowerCase();
  if (low.includes('scrap')) return <Globe className="w-[18px] h-[18px]" />;
  if (low.includes('tech')) return <Cpu className="w-[18px] h-[18px]" />;
  if (low.includes('news')) return <Newspaper className="w-[18px] h-[18px]" />;
  if (low.includes('dossier')) return <FileText className="w-[18px] h-[18px]" />;
  if (low.includes('copy') || low.includes('draft')) return <PenLine className="w-[18px] h-[18px]" />;
  return <Target className="w-[18px] h-[18px]" />;
}

export function StepCard({ step, expandable = true }: { step: AgentStep; expandable?: boolean }) {
  const [open, setOpen] = useState(false);
  const working = step.status === 'working';
  const done = step.status === 'completed';
  const failed = step.status === 'failed';
  const canExpand = expandable && (done || failed);

  return (
    <div
      className={`step-enter border rounded-2xl bg-surface mb-2.5 transition-all shadow-[0_1px_2px_rgba(15,23,42,0.03)] ${
        working
          ? 'border-accent opacity-100'
          : canExpand
          ? 'border-borderc opacity-100'
          : 'border-borderc opacity-60'
      }`}
    >
      <button
        type="button"
        onClick={() => canExpand && setOpen(o => !o)}
        className={`flex items-center gap-3.5 w-full px-4 py-3.5 text-left ${
          canExpand ? 'cursor-pointer' : 'cursor-default'
        }`}
      >
        <div
          className={`grid place-items-center w-10 h-10 rounded-xl flex-none ${
            working
              ? 'bg-accent text-white pulse-ring'
              : done
              ? 'bg-accent text-white'
              : failed
              ? 'bg-[#fef2f2] text-badc border border-badc/30'
              : 'bg-surface2 text-mutedc'
          }`}
        >
          {stepIcon(step.label)}
        </div>

        <div className="min-w-0">
          <b className="block text-[15px] text-textc">{step.label}</b>
          <span className="text-mutedc text-[13px] truncate block">
            {step.tool || (working ? 'Starting...' : 'Queued')}
          </span>
        </div>

        <span
          className={`ml-auto inline-flex items-center gap-1.5 text-[13px] flex-none ${
            failed
              ? 'text-badc font-medium'
              : working
              ? 'text-accent font-semibold'
              : done
              ? 'text-mutedc font-medium'
              : 'text-mutedc'
          }`}
        >
          {done && typeof step.latency_ms === 'number' ? (
            <>
              {(step.latency_ms / 1000).toFixed(2)}s
              {expandable && (
                <ChevronDown className={`w-3.5 h-3.5 text-mutedc transition-transform ${open ? 'rotate-180' : ''}`} />
              )}
            </>
          ) : failed ? (
            <>
              <XCircle className="w-3.5 h-3.5" />
              Failed
            </>
          ) : working ? (
            <>
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
              Working
            </>
          ) : (
            <>
              <Clock className="w-3.5 h-3.5" />
              Waiting
            </>
          )}
        </span>
      </button>

      {open && canExpand && (
        <pre className="px-4 pb-4 text-[12.5px] text-mutedc whitespace-pre-wrap break-words overflow-x-auto border-t border-borderc pt-3 bg-surface2/50 rounded-b-2xl">
          {JSON.stringify(step.output ?? step.args ?? {}, null, 2)}
        </pre>
      )}
    </div>
  );
}
