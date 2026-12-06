export type ScreenKey =
  | 'home'
  | 'research'
  | 'lead'
  | 'outreach'
  | 'export'
  | 'history'
  | 'batch'
  | 'settings';

export interface IcpSettings {
  offer: string;
  industries: string;
  notes: string;
  senderName: string;
}

export interface AgentStep {
  step_index?: number;
  label: string;
  tool: string;
  args?: Record<string, unknown>;
  output?: unknown;
  latency_ms?: number;
  status: 'waiting' | 'working' | 'completed' | 'failed';
}

export interface CompanyDossier {
  company_name: string;
  url: string;
  summary: string;
  offerings: string[];
  value_propositions: string[];
  contacts: { emails: string[]; phones: string[] };
  socials: string[];
  tech_stack: {
    platform: string | null;
    frameworks: string[];
    analytics: string[];
    chat_widget: string | null;
  };
  seo_gaps: string[];
  performance_notes: string[];
  news_signals: Array<{ title: string; source: string; date: string; signal: string }>;
  data_quality: 'full' | 'limited';
  limitations: string[];
}

export interface ScoreBreakdownItem {
  score: number;
  max: number;
  reason: string;
}

export interface PainPoint {
  title: string;
  evidence: string;
  impact: string;
}

export interface LeadRecord {
  id: string;
  url: string;
  company_name: string;
  icp_offer: string;
  dossier: CompanyDossier | null;
  fit_score: number | null;
  fit_label: 'hot' | 'warm' | 'cold' | null;
  score_breakdown: {
    industry_fit: ScoreBreakdownItem;
    tech_gap_opportunity: ScoreBreakdownItem;
    growth_signals: ScoreBreakdownItem;
  } | null;
  pain_points: PainPoint[] | null;
  pitch_angle: string | null;
  approval_status?: 'pending_approval' | 'approved';
  created_at: string;
}

export interface OutreachDraft {
  id: string;
  lead_id: string;
  channel: 'cold_email' | 'followup_email' | 'linkedin_note' | 'linkedin_dm';
  subject: string | null;
  body: string;
  status: 'pending_approval' | 'approved';
  version: number;
  feedback?: string | null;
}

export interface SseEvent {
  type:
    | 'run_started'
    | 'step_started'
    | 'step_completed'
    | 'step_failed'
    | 'dossier_ready'
    | 'score_ready'
    | 'drafts_ready'
    | 'run_completed'
    | 'run_failed'
    | 'batch_completed';
  lead_index?: number;
  data: Record<string, unknown>;
}
