import { Check } from 'lucide-react';

const STEPS = ['Run', 'Dossier', 'Drafts', 'Export'];

export function Stepper({ current }: { current: number }) {
  return (
    <div className="flex flex-wrap gap-2 my-3 mb-5 text-[13px] font-medium">
      {STEPS.map((label, idx) => {
        const done = idx < current;
        const active = idx === current;
        return (
          <span
            key={label}
            className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full border ${
              done
                ? 'bg-[#ecfdf5] border-[#22c55e] text-[#15803d]'
                : active
                ? 'bg-[#141d2e] border-[#141d2e] text-white font-semibold'
                : 'bg-white border-[#cbd5e1] text-[#64748b]'
            }`}
          >
            {done && <Check className="w-3.5 h-3.5" />}
            {label}
          </span>
        );
      })}
    </div>
  );
}
