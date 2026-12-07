'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import {
  Clock,
  Download,
  Globe,
  Home,
  List,
  MoreHorizontal,
  PenLine,
  Plus,
  Settings,
  Target,
} from 'lucide-react';
import {
  approveAllDrafts,
  fetchLeadDetail,
  fetchLeads,
  fetchSettings,
  patchDraft,
  regenerateDraft,
  saveSettingsToSupabase,
  streamBatchRuns,
  streamResearchRun,
} from '@/lib/api';
import { AgentStep, IcpSettings, LeadRecord, OutreachDraft, ScreenKey } from '@/lib/types';
import { DossierView } from '@/components/lead/DossierView';
import { OutreachEditor } from '@/components/outreach/OutreachEditor';
import { StepCard } from '@/components/studio/StepCard';
import { Stepper } from '@/components/ui/Stepper';

const PIPELINE_STAGES = ['Scraping', 'Tech Audit', 'News Lookup', 'Dossier', 'ICP Scoring', 'Copywriting'];

const EMPTY_ICP: IcpSettings = {
  offer: '',
  industries: '',
  notes: '',
  senderName: '',
};

export default function AgentStudioPage() {
  const [screen, setScreen] = useState<ScreenKey>('home');
  const [sheetOpen, setSheetOpen] = useState(false);
  const [icp, setIcp] = useState<IcpSettings>(EMPTY_ICP);

  const [targetUrl, setTargetUrl] = useState('');
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState('');
  const [elapsed, setElapsed] = useState(0);
  const [steps, setSteps] = useState<AgentStep[]>([]);
  const [runDoneLeadId, setRunDoneLeadId] = useState<string | null>(null);

  const [leads, setLeads] = useState<LeadRecord[]>([]);
  const [activeLead, setActiveLead] = useState<LeadRecord | null>(null);
  const [activeDrafts, setActiveDrafts] = useState<OutreachDraft[]>([]);
  const [activeSteps, setActiveSteps] = useState<AgentStep[]>([]);

  const [histQuery, setHistQuery] = useState('');
  const [histFilter, setHistFilter] = useState<'all' | 'pending_approval' | 'approved'>('all');

  const [batchRows, setBatchRows] = useState<
    Array<{ url: string; status: string; score?: number; leadId?: string }>
  >([]);
  const [batchBusy, setBatchBusy] = useState(false);
  const [batchError, setBatchError] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);

  const [toastMsg, setToastMsg] = useState('');
  const toastTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const leadCacheRef = useRef<
    Map<string, { lead: LeadRecord; drafts: OutreachDraft[]; steps: AgentStep[] }>
  >(new Map());

  function toast(msg: string) {
    setToastMsg(msg);
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToastMsg(''), 2200);
  }

  function startFreshResearch(url = '') {
    setTargetUrl(url);
    setRunDoneLeadId(null);
    setRunError('');
    setSteps([]);
    setElapsed(0);
    setActiveLead(null);
    setActiveDrafts([]);
    setActiveSteps([]);
    setScreen('research');
  }

  function navigateTo(key: ScreenKey) {
    if (key === 'research' && !running) {
      startFreshResearch('');
      return;
    }
    setScreen(key);
  }

  useEffect(() => {
    fetchSettings()
      .then(s => {
        if (s) setIcp(s);
      })
      .catch(() => {});
    fetchLeads()
      .then(rows => {
        setLeads(rows);
        if (rows.length > 0 && rows[0].icp_offer) {
          setIcp(prev => (prev.offer ? prev : { ...prev, offer: rows[0].icp_offer }));
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!running) return;
    const t0 = Date.now();
    const iv = setInterval(() => setElapsed((Date.now() - t0) / 1000), 100);
    return () => clearInterval(iv);
  }, [running]);

  const urlValid = /^(https?:\/\/)?[\w-]+(\.[\w-]+)+/.test(targetUrl.trim());

  async function refreshLeads() {
    const list = await fetchLeads().catch(() => leads);
    setLeads(list);
  }

  async function openLead(id: string) {
    const cached = leadCacheRef.current.get(id);
    if (cached) {
      setActiveLead(cached.lead);
      setActiveDrafts(cached.drafts);
      setActiveSteps(cached.steps);
      setScreen('lead');
      return;
    }
    try {
      const detail = await fetchLeadDetail(id);
      const stepsList = (detail.run?.steps as AgentStep[]) || [];
      const draftsList = detail.drafts || [];
      leadCacheRef.current.set(id, { lead: detail.lead, drafts: draftsList, steps: stepsList });
      setActiveLead(detail.lead);
      setActiveDrafts(draftsList);
      setActiveSteps(stepsList);
      setScreen('lead');
    } catch (e) {
      toast(e instanceof Error ? e.message : 'Could not load lead');
    }
  }

  async function handleStartRun() {
    if (!urlValid || !icp.offer.trim()) return;
    setRunning(true);
    setRunError('');
    setRunDoneLeadId(null);
    setElapsed(0);
    setSteps(
      PIPELINE_STAGES.map((label, idx) => ({
        label,
        tool: '',
        status: idx === 0 ? 'working' : 'waiting',
      }))
    );

    let liveLead: LeadRecord = {
      id: '',
      url: targetUrl.trim(),
      company_name: targetUrl.trim(),
      icp_offer: icp.offer,
      dossier: null,
      fit_score: null,
      fit_label: null,
      score_breakdown: null,
      pain_points: null,
      pitch_angle: null,
      created_at: new Date().toISOString(),
    };
    let collectedSteps: AgentStep[] = [];
    let collectedDrafts: OutreachDraft[] = [];
    let finished = false;

    try {
      await streamResearchRun(targetUrl.trim(), icp, ev => {
        if (ev.type === 'run_started') {
          liveLead.id = String(ev.data.lead_id || '');
        } else if (ev.type === 'step_started') {
          const started = ev.data as unknown as AgentStep;
          setSteps(prev => {
            const idx = prev.findIndex(
              x => x.label === started.label && (x.status === 'waiting' || (x.status === 'working' && !x.tool))
            );
            if (idx >= 0) {
              const next = [...prev];
              next[idx] = { ...next[idx], tool: started.tool, status: 'working' };
              return next;
            }
            if (prev.some(x => x.label === started.label && x.status === 'working')) return prev;
            return [...prev, { ...started, status: 'working' }];
          });
        } else if (ev.type === 'step_completed' || ev.type === 'step_failed') {
          const st = ev.data as unknown as AgentStep;
          collectedSteps = [...collectedSteps, st];
          setSteps(prev => {
            const next = [...prev];
            const idx = next.findIndex(
              x => x.label === st.label && (x.status === 'working' || x.status === 'waiting')
            );
            if (idx >= 0) next[idx] = st;
            else next.push(st);
            return next;
          });
        } else if (ev.type === 'dossier_ready') {
          const dossier = ev.data.dossier as LeadRecord['dossier'];
          liveLead = { ...liveLead, dossier, company_name: dossier?.company_name || liveLead.url };
          setActiveLead(liveLead);
        } else if (ev.type === 'score_ready') {
          const score = ev.data.score as {
            fit_score: number;
            fit_label: 'hot' | 'warm' | 'cold';
            breakdown: LeadRecord['score_breakdown'];
            top_pain_points: LeadRecord['pain_points'];
            recommended_pitch_angle: string;
          };
          liveLead = {
            ...liveLead,
            fit_score: score.fit_score,
            fit_label: score.fit_label,
            score_breakdown: score.breakdown,
            pain_points: score.top_pain_points,
            pitch_angle: score.recommended_pitch_angle,
          };
          setActiveLead(liveLead);
        } else if (ev.type === 'drafts_ready') {
          collectedDrafts = (ev.data.drafts as OutreachDraft[]) || [];
          setActiveDrafts(collectedDrafts);
        } else if (ev.type === 'run_completed') {
          finished = true;
          const completedId = String(ev.data.lead_id || liveLead.id);
          setActiveSteps(collectedSteps);
          setRunDoneLeadId(completedId);
          leadCacheRef.current.set(completedId, {
            lead: liveLead,
            drafts: collectedDrafts,
            steps: collectedSteps,
          });
          refreshLeads();
        } else if (ev.type === 'run_failed') {
          finished = true;
          setSteps(prev => prev.map(s => (s.status === 'working' ? { ...s, status: 'failed' } : s)));
          setRunError(String(ev.data.error || 'Agent run failed.'));
        }
      });
      if (!finished) {
        setSteps(prev => prev.map(s => (s.status === 'working' ? { ...s, status: 'failed' } : s)));
        setRunError('Stream closed before completion (proxy or server timeout). Please retry.');
      }
    } catch (e) {
      setSteps(prev => prev.map(s => (s.status === 'working' ? { ...s, status: 'failed' } : s)));
      setRunError(e instanceof Error ? e.message : 'Run failed');
    } finally {
      setRunning(false);
    }
  }

  async function handleBatchCsv(file: File) {
    setBatchError('');
    const text = await file.text();
    const urls = text
      .split(/\r?\n/)
      .map(line => line.split(',')[0].replace(/^["']|["']$/g, '').trim())
      .filter(u => u && !u.toLowerCase().startsWith('url'));

    if (urls.length < 1 || urls.length > 5) {
      setBatchError('CSV must contain between 1 and 5 URLs (one per row).');
      return;
    }

    setBatchRows(urls.map(url => ({ url, status: 'Waiting' })));
    setBatchBusy(true);

    try {
      await streamBatchRuns(urls, icp, ev => {
        const idx = ev.lead_index;
        if (typeof idx !== 'number') return;
        if (ev.type === 'run_started') {
          setBatchRows(r => r.map((row, i) => (i === idx ? { ...row, status: 'Running' } : row)));
        } else if (ev.type === 'score_ready') {
          const score = ev.data.score as { fit_score?: number };
          setBatchRows(r => r.map((row, i) => (i === idx ? { ...row, score: score?.fit_score } : row)));
        } else if (ev.type === 'run_completed') {
          const leadId = String(ev.data.lead_id || '');
          setBatchRows(r => r.map((row, i) => (i === idx ? { ...row, status: 'Done', leadId } : row)));
        } else if (ev.type === 'run_failed') {
          setBatchRows(r => r.map((row, i) => (i === idx ? { ...row, status: 'Failed' } : row)));
        } else if (ev.type === 'batch_completed') {
          setBatchRows(r => [...r].sort((a, b) => (b.score ?? -1) - (a.score ?? -1)));
          refreshLeads();
          toast('Batch complete, sorted by score');
        }
      });
    } catch (e) {
      setBatchError(e instanceof Error ? e.message : 'Batch failed');
    } finally {
      setBatchBusy(false);
    }
  }

  const filteredHistory = useMemo(() => {
    return leads.filter(l => {
      if (histFilter !== 'all' && (l.approval_status || 'pending_approval') !== histFilter) return false;
      if (!histQuery.trim()) return true;
      return `${l.company_name} ${l.url}`.toLowerCase().includes(histQuery.toLowerCase());
    });
  }, [leads, histFilter, histQuery]);

  const navGroup = screen === 'lead' || screen === 'outreach' || screen === 'export' ? 'research' : screen;

  const NAV_ITEMS: Array<{ key: ScreenKey; label: string; icon: JSX.Element }> = [
    { key: 'home', label: 'Home', icon: <Home className="w-[18px] h-[18px]" /> },
    { key: 'research', label: 'New', icon: <Plus className="w-[18px] h-[18px]" /> },
    { key: 'history', label: 'History', icon: <Clock className="w-[18px] h-[18px]" /> },
    { key: 'batch', label: 'Batch', icon: <List className="w-[18px] h-[18px]" /> },
    { key: 'settings', label: 'Settings', icon: <Settings className="w-[18px] h-[18px]" /> },
  ];

  return (
    <div className="flex min-h-screen">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-[212px] flex-none bg-navy text-white border-r border-[#24324a] p-5 sticky top-0 h-screen">
        <div className="flex items-center gap-2.5 font-extrabold text-[18px] mx-1 mb-6 text-white">
          <b className="grid place-items-center w-8 h-8 rounded-[10px] bg-accent text-white">
            <Target className="w-[18px] h-[18px]" />
          </b>
          Lead Copilot
        </div>
        {NAV_ITEMS.map(n => (
          <button
            key={n.key}
            type="button"
            onClick={() => navigateTo(n.key)}
            className={`flex items-center gap-2.5 w-full px-3 py-2.5 mb-1 rounded-xl font-medium text-left transition-colors ${
              navGroup === n.key
                ? 'bg-[#2c394e] text-white shadow-[inset_3px_0_#2563eb]'
                : 'text-[#94a3b8] hover:bg-[#24324a] hover:text-white'
            }`}
          >
            {n.icon}
            {n.label}
          </button>
        ))}
      </aside>

      {/* Main Content */}
      <main className="flex-1 min-w-0 max-w-[960px] mx-auto px-4 pt-6 pb-28 lg:px-7 lg:py-9">
        {screen === 'home' && (
          <div>
            <div className="py-6">
              <h1 className="text-[clamp(32px,6vw,50px)] font-extrabold leading-[1.06] tracking-[-0.02em] mb-3">
                Turn any prospect URL into qualified B2B outreach.
              </h1>
              <p className="text-mutedc text-[18px] max-w-[50ch] mb-6">
                Enter a company website and your ICP offer. Our AI copilot audits their tech stack, scores fit, and drafts multi-channel outreach for your approval.
              </p>
              <button
                type="button"
                onClick={() => navigateTo('research')}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-accent text-white font-semibold hover:brightness-105"
              >
                <Plus className="w-4 h-4" /> Start research
              </button>
            </div>

            <div className="grid gap-3 grid-cols-1 sm:grid-cols-3 my-6">
              {[
                { icon: <Globe className="w-4 h-4" />, title: 'Paste a website', sub: 'One company at a time, or a CSV of up to 5.' },
                { icon: <Target className="w-4 h-4" />, title: 'Get a fit score', sub: 'Scored against what you sell.' },
                { icon: <PenLine className="w-4 h-4" />, title: 'Review drafts', sub: 'Edit, rewrite, then approve.' },
              ].map(card => (
                <div key={card.title} className="bg-surface border border-borderc rounded-2xl p-5 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
                  <div className="grid place-items-center w-9 h-9 rounded-[11px] bg-[#eff6ff] text-accent mb-2.5">
                    {card.icon}
                  </div>
                  <h3 className="text-[16px] font-bold mb-1 text-textc">{card.title}</h3>
                  <span className="text-mutedc text-[14px]">{card.sub}</span>
                </div>
              ))}
            </div>

            <h3 className="text-[16px] font-bold mb-2.5 text-textc">Recent leads</h3>
            {leads.length === 0 ? (
              <p className="text-mutedc">No leads yet. Start your first research.</p>
            ) : (
              leads.slice(0, 3).map(l => (
                <button
                  key={l.id}
                  type="button"
                  onClick={() => openLead(l.id)}
                  className="flex items-center gap-3.5 w-full p-3.5 mb-2.5 rounded-[14px] border border-borderc bg-surface text-left hover:border-accent hover:-translate-y-0.5 transition-all shadow-[0_1px_2px_rgba(15,23,42,0.03)]"
                >
                  <div className="grid place-items-center w-9 h-9 rounded-[11px] bg-[#eff6ff] text-accent flex-none">
                    <Target className="w-4 h-4" />
                  </div>
                  <div>
                    <b className="block">{l.company_name || l.url}</b>
                    <div className="text-mutedc text-[13.5px]">
                      {l.fit_score === null
                        ? 'INCOMPLETE · Needs re-run'
                        : `${(l.fit_label || 'scored').toUpperCase()} · ${l.approval_status === 'approved' ? 'Approved' : 'Pending'}`}
                    </div>
                  </div>
                  <span className="ml-auto font-extrabold text-[20px]">{l.fit_score ?? '—'}</span>
                </button>
              ))
            )}
          </div>
        )}

        {screen === 'research' && (
          <div>
            {!running && !runDoneLeadId && !runError && steps.length === 0 ? (
              <>
                <h2 className="text-2xl font-extrabold">New research</h2>
                <Stepper current={0} />
                <div className="bg-surface border border-borderc rounded-2xl p-5">
                  <label htmlFor="u-input" className="block text-[14px] text-mutedc mb-1.5">
                    Company website
                  </label>
                  <input
                    id="u-input"
                    value={targetUrl}
                    onChange={e => setTargetUrl(e.target.value)}
                    placeholder="https://company.com"
                    className="w-full bg-surface2 border border-borderc rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-accent"
                  />
                  <div className="text-badc text-[13.5px] min-h-[20px] mt-1">
                    {targetUrl && !urlValid ? 'Enter a valid website, for example company.com' : ''}
                  </div>

                  <label htmlFor="o-input" className="block text-[14px] text-mutedc mt-3 mb-1.5">
                    What you sell and who you sell to
                    {icp.offer.trim() && (
                      <span className="ml-1.5 px-2.5 py-0.5 rounded-full text-[12px] border border-[#22c55e] text-[#15803d] bg-[#ecfdf5]">
                        Offer ready
                      </span>
                    )}
                  </label>
                  <textarea
                    id="o-input"
                    rows={3}
                    value={icp.offer}
                    placeholder="e.g. AI automation and custom web development for e-commerce and SaaS brands"
                    onChange={e => setIcp({ ...icp, offer: e.target.value })}
                    className="w-full bg-surface2 border border-[#cbd5e1] rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-accent"
                  />

                  <div className="flex flex-wrap items-center justify-between gap-3 mt-4">
                    <button
                      type="button"
                      onClick={() => setScreen('batch')}
                      className="px-4 py-2.5 rounded-xl border border-[#cbd5e1] bg-white font-semibold hover:border-accent"
                    >
                      Upload CSV instead
                    </button>
                    <button
                      type="button"
                      disabled={!urlValid || !icp.offer.trim()}
                      onClick={handleStartRun}
                      className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-accent text-white font-semibold disabled:opacity-45 hover:brightness-105"
                    >
                      <Target className="w-4 h-4" /> Research company
                    </button>
                  </div>
                </div>
              </>
            ) : (
              <>
                <div className="flex items-center justify-between gap-3">
                  <h2 className="text-2xl font-extrabold">Researching {targetUrl}</h2>
                  <span className="text-mutedc">{elapsed.toFixed(1)}s</span>
                </div>
                <Stepper current={0} />

                <div className="relative pl-4 border-l-2 border-borderc/70 ml-2 space-y-2.5">
                  {steps.map((s, idx) => (
                    <StepCard key={`${s.label}-${idx}`} step={s} expandable={false} />
                  ))}
                </div>

                {runError && (
                  <div className="bg-surface border border-badc text-badc rounded-2xl p-4 mt-3">
                    <b>Run failed:</b> {runError}
                    <div className="flex flex-wrap gap-2 mt-3">
                      <button
                        type="button"
                        onClick={handleStartRun}
                        className="px-4 py-2 rounded-xl bg-accent text-white font-semibold hover:brightness-105"
                      >
                        Retry research
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setRunError('');
                          setSteps([]);
                        }}
                        className="px-4 py-2 rounded-xl border border-borderc bg-white text-textc font-semibold hover:border-accent"
                      >
                        Edit URL
                      </button>
                    </div>
                  </div>
                )}

                {runDoneLeadId && (
                  <div className="bg-surface border border-borderc rounded-2xl p-5 mt-3">
                    <b className="block">Done in {elapsed.toFixed(1)} seconds</b>
                    <p className="text-mutedc text-[14px] my-1.5">The dossier, ICP score, and four outreach drafts are ready.</p>
                    <div className="flex flex-wrap gap-2.5">
                      <button
                        type="button"
                        onClick={() => openLead(runDoneLeadId)}
                        className="w-full sm:w-auto px-5 py-2.5 rounded-xl bg-accent text-white font-semibold hover:brightness-105"
                      >
                        Open lead dossier
                      </button>
                      <button
                        type="button"
                        onClick={() => startFreshResearch('')}
                        className="w-full sm:w-auto px-5 py-2.5 rounded-xl border border-borderc bg-white text-textc font-semibold hover:border-accent"
                      >
                        Start new search
                      </button>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {screen === 'lead' && activeLead && (
          <DossierView
            lead={activeLead}
            steps={activeSteps}
            draftsCount={activeDrafts.length}
            onGoOutreach={() => setScreen('outreach')}
            onReRun={url => startFreshResearch(url)}
          />
        )}

        {(screen === 'outreach' || screen === 'export') && activeLead && (
          <OutreachEditor
            lead={activeLead}
            drafts={activeDrafts}
            mode={screen}
            onChangeMode={m => setScreen(m)}
            onBackToDossier={() => setScreen('lead')}
            onSaveDraft={async (draftId, subject, body) => {
              const updated = await patchDraft(draftId, subject, body);
              setActiveDrafts(ds => {
                const next = ds.map(d => (d.id === updated.id ? updated : d));
                const entry = leadCacheRef.current.get(activeLead.id);
                if (entry) leadCacheRef.current.set(activeLead.id, { ...entry, drafts: next });
                return next;
              });
            }}
            onRegenerate={async (draftId, feedback) => {
              const updated = await regenerateDraft(draftId, feedback);
              setActiveDrafts(ds => {
                const next = ds.map(d => (d.id === updated.id ? updated : d));
                const entry = leadCacheRef.current.get(activeLead.id);
                if (entry) leadCacheRef.current.set(activeLead.id, { ...entry, drafts: next });
                return next;
              });
            }}
            onApproveAll={async () => {
              const approved = await approveAllDrafts(activeLead.id);
              setActiveDrafts(approved);
              const entry = leadCacheRef.current.get(activeLead.id);
              if (entry) {
                leadCacheRef.current.set(activeLead.id, {
                  ...entry,
                  lead: { ...entry.lead, approval_status: 'approved' },
                  drafts: approved,
                });
              }
              refreshLeads();
            }}
            onToast={toast}
          />
        )}

        {screen === 'history' && (
          <div>
            <div className="flex items-center justify-between gap-3 mb-4">
              <h2 className="text-2xl font-extrabold">Lead history</h2>
              <button
                type="button"
                onClick={() => {
                  setRunDoneLeadId(null);
                  setScreen('research');
                }}
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-accent text-white font-semibold hover:brightness-105"
              >
                <Plus className="w-4 h-4" /> New research
              </button>
            </div>

            <input
              value={histQuery}
              onChange={e => setHistQuery(e.target.value)}
              placeholder="Search company"
              className="w-full bg-white border border-[#cbd5e1] rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-accent"
            />

            <div className="flex flex-wrap gap-2 my-3">
              {(
                [
                  ['all', 'All'],
                  ['pending_approval', 'Pending'],
                  ['approved', 'Approved'],
                ] as const
              ).map(([k, label]) => (
                <button
                  key={k}
                  type="button"
                  onClick={() => setHistFilter(k)}
                  className={`px-3.5 py-1 rounded-full text-[13px] border ${
                    histFilter === k
                      ? 'bg-[#ecfdf5] border-[#22c55e] text-[#15803d] font-semibold'
                      : 'bg-white border-[#cbd5e1] text-mutedc'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            {filteredHistory.length === 0 ? (
              <p className="text-mutedc">No match. Try another search or clear the filter.</p>
            ) : (
              filteredHistory.map(l => (
                <button
                  key={l.id}
                  type="button"
                  onClick={() => openLead(l.id)}
                  className="flex items-center gap-3.5 w-full p-3.5 mb-2.5 rounded-[14px] border border-borderc bg-surface text-left hover:border-accent shadow-[0_1px_2px_rgba(15,23,42,0.03)]"
                >
                  <div className="grid place-items-center w-9 h-9 rounded-[11px] bg-[#eff6ff] text-accent flex-none">
                    <Target className="w-4 h-4" />
                  </div>
                  <div>
                    <b className="block">{l.company_name || l.url}</b>
                    <div className="text-mutedc text-[13.5px]">
                      {l.fit_score === null
                        ? 'INCOMPLETE · Needs re-run'
                        : `${(l.fit_label || 'scored').toUpperCase()} · ${l.approval_status === 'approved' ? 'Approved' : 'Pending'}`}
                    </div>
                  </div>
                  <span className="ml-auto font-extrabold text-[20px]">{l.fit_score ?? '—'}</span>
                </button>
              ))
            )}
          </div>
        )}

        {screen === 'batch' && (
          <div>
            <h2 className="text-2xl font-extrabold">Batch research</h2>
            <p className="text-mutedc mb-4">Upload a CSV with 3 to 5 website URLs.</p>

            <input
              ref={fileRef}
              type="file"
              accept=".csv,text/csv"
              className="hidden"
              onChange={e => {
                const file = e.target.files?.[0];
                if (file) handleBatchCsv(file);
              }}
            />

            <button
              type="button"
              disabled={batchBusy}
              onClick={() => fileRef.current?.click()}
              onDragOver={e => e.preventDefault()}
              onDrop={e => {
                e.preventDefault();
                const file = e.dataTransfer.files?.[0];
                if (file && !batchBusy) handleBatchCsv(file);
              }}
              className="w-full border-2 border-dashed border-borderc rounded-2xl p-8 text-center bg-surface hover:border-accent hover:bg-surface2 transition-colors"
            >
              <Download className="w-6 h-6 mx-auto mb-2 text-accent" />
              <div className="font-bold">Drop a CSV here or click to browse</div>
              <span className="text-mutedc text-[14px]">One URL per row. Max 5.</span>
            </button>

            {batchError && <p className="text-badc text-[14px] mt-3">{batchError}</p>}

            {batchRows.length > 0 && (
              <div className="bg-surface border border-borderc rounded-2xl p-5 mt-4">
                <b className="block mb-2">Batch URLs ({batchRows.length})</b>
                {batchRows.map((r, i) => (
                  <div key={i} className="flex items-center gap-3 py-2.5 border-t border-borderc first:border-t-0">
                    <div className="flex-1 min-w-0">
                      <b className="block truncate">{r.url}</b>
                      <span className="text-mutedc text-[13px]">{r.status}</span>
                    </div>
                    {r.leadId ? (
                      <button
                        type="button"
                        onClick={() => openLead(r.leadId!)}
                        className="px-3 py-1 rounded-lg bg-surface2 border border-accent text-accent text-[13px] font-bold"
                      >
                        Score: {r.score ?? '—'} · Open
                      </button>
                    ) : (
                      <b>{r.score ?? ''}</b>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {screen === 'settings' && (
          <div>
            <h2 className="text-2xl font-extrabold">Offer and ICP</h2>
            <p className="text-mutedc mb-4">Saved once. Used for every research run.</p>
            <div className="bg-surface border border-borderc rounded-2xl p-5 space-y-3.5">
              <div>
                <label htmlFor="s-offer" className="block text-[14px] text-mutedc mb-1.5">
                  What you sell
                </label>
                <textarea
                  id="s-offer"
                  rows={3}
                  value={icp.offer}
                  placeholder="Describe your service offer and target client"
                  onChange={e => setIcp({ ...icp, offer: e.target.value })}
                  className="w-full bg-surface2 border border-borderc rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-accent"
                />
              </div>
              <div>
                <label htmlFor="s-ind" className="block text-[14px] text-mutedc mb-1.5">
                  Target industries
                </label>
                <input
                  id="s-ind"
                  value={icp.industries}
                  placeholder="e.g. E-commerce, SaaS"
                  onChange={e => setIcp({ ...icp, industries: e.target.value })}
                  className="w-full bg-surface2 border border-borderc rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-accent"
                />
              </div>
              <div>
                <label htmlFor="s-notes" className="block text-[14px] text-mutedc mb-1.5">
                  Notes (optional)
                </label>
                <input
                  id="s-notes"
                  value={icp.notes}
                  placeholder="Any extra ICP qualification criteria"
                  onChange={e => setIcp({ ...icp, notes: e.target.value })}
                  className="w-full bg-surface2 border border-borderc rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-accent"
                />
              </div>
              <div>
                <label htmlFor="s-name" className="block text-[14px] text-mutedc mb-1.5">
                  Your name (signs the emails)
                </label>
                <input
                  id="s-name"
                  value={icp.senderName}
                  placeholder="Your name"
                  onChange={e => setIcp({ ...icp, senderName: e.target.value })}
                  className="w-full bg-surface2 border border-borderc rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-accent"
                />
              </div>
              <button
                type="button"
                onClick={async () => {
                  try {
                    const saved = await saveSettingsToSupabase(icp);
                    setIcp(saved);
                    toast('Settings saved to Supabase');
                  } catch (e) {
                    toast(e instanceof Error ? e.message : 'Could not save settings');
                  }
                }}
                className="w-full sm:w-auto px-5 py-2.5 rounded-xl bg-accent text-white font-semibold hover:brightness-105"
              >
                Save settings
              </button>
            </div>
          </div>
        )}
      </main>

      {/* Mobile Bottom Nav */}
      <nav className="lg:hidden fixed left-0 right-0 bottom-0 flex bg-navy border-t border-[#24324a] px-2 py-1.5 z-20">
        {NAV_ITEMS.slice(0, 3).map(n => (
          <button
            key={n.key}
            type="button"
            onClick={() => {
              setSheetOpen(false);
              navigateTo(n.key);
            }}
            className={`flex-1 flex flex-col items-center gap-0.5 py-2 rounded-xl text-[12px] ${
              navGroup === n.key ? 'bg-[#2c394e] text-white font-semibold' : 'text-[#94a3b8]'
            }`}
          >
            {n.icon}
            {n.label}
          </button>
        ))}
        <button
          type="button"
          onClick={() => setSheetOpen(s => !s)}
          className={`flex-1 flex flex-col items-center gap-0.5 py-2 rounded-xl text-[12px] ${
            navGroup === 'batch' || navGroup === 'settings' ? 'bg-[#2c394e] text-white font-semibold' : 'text-[#94a3b8]'
          }`}
        >
          <MoreHorizontal className="w-[18px] h-[18px]" />
          More
        </button>
      </nav>

      {/* Mobile More Sheet */}
      {sheetOpen && (
        <div className="lg:hidden fixed left-3 right-3 bottom-20 bg-navy text-white border border-[#24324a] rounded-2xl p-2 z-30 shadow-lg">
          {NAV_ITEMS.slice(3).map(n => (
            <button
              key={n.key}
              type="button"
              onClick={() => {
                setSheetOpen(false);
                navigateTo(n.key);
              }}
              className="flex items-center gap-2.5 w-full px-3 py-2.5 rounded-xl text-left hover:bg-[#2c394e]"
            >
              {n.icon}
              {n.label}
            </button>
          ))}
        </div>
      )}

      {/* Toast */}
      {toastMsg && (
        <div className="fixed bottom-24 lg:bottom-7 left-1/2 -translate-x-1/2 lg:left-auto lg:right-7 lg:translate-x-0 bg-navy text-white border border-accent px-5 py-2.5 rounded-xl z-50 shadow-lg">
          {toastMsg}
        </div>
      )}
    </div>
  );
}
