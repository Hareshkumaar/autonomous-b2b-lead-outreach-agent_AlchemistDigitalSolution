import { IcpSettings, LeadRecord, OutreachDraft, SseEvent } from './types';

async function readSseStream(res: Response, onEvent: (ev: SseEvent) => void): Promise<void> {
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }
  const reader = res.body?.getReader();
  if (!reader) throw new Error('Readable stream unavailable.');

  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split('\n\n');
    buffer = parts.pop() || '';
    for (const part of parts) {
      for (const line of part.split('\n')) {
        if (line.startsWith('data: ')) {
          try {
            const parsed = JSON.parse(line.slice(6)) as SseEvent;
            onEvent(parsed);
          } catch {
            // Skip malformed heartbeat/partial lines
          }
        }
      }
    }
  }
}

export async function streamResearchRun(
  url: string,
  icp: IcpSettings,
  onEvent: (ev: SseEvent) => void
): Promise<void> {
  const res = await fetch('/api/runs', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      url,
      icp: { offer: icp.offer, industries: icp.industries, notes: icp.notes },
      sender_name: icp.senderName || 'Alex',
    }),
  });
  await readSseStream(res, onEvent);
}

export async function streamBatchRuns(
  urls: string[],
  icp: IcpSettings,
  onEvent: (ev: SseEvent) => void
): Promise<void> {
  const res = await fetch('/api/runs/batch', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      urls,
      icp: { offer: icp.offer, industries: icp.industries, notes: icp.notes },
      sender_name: icp.senderName || 'Alex',
    }),
  });
  await readSseStream(res, onEvent);
}

export async function fetchLeads(): Promise<LeadRecord[]> {
  const res = await fetch('/api/leads');
  if (!res.ok) throw new Error('Failed to load leads');
  const data = await res.json();
  return data.leads || [];
}

export async function fetchLeadDetail(id: string): Promise<{
  lead: LeadRecord;
  run: { steps?: unknown[]; total_latency_ms?: number } | null;
  drafts: OutreachDraft[];
}> {
  const res = await fetch(`/api/leads/${encodeURIComponent(id)}`);
  if (!res.ok) throw new Error('Failed to load lead detail');
  return res.json();
}

export async function patchDraft(
  draftId: string,
  subject: string | null,
  body: string
): Promise<OutreachDraft> {
  const res = await fetch(`/api/drafts/${encodeURIComponent(draftId)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ subject, body }),
  });
  if (!res.ok) throw new Error('Failed to save draft');
  const data = await res.json();
  return data.draft;
}

export async function regenerateDraft(draftId: string, feedback: string): Promise<OutreachDraft> {
  const res = await fetch(`/api/drafts/${encodeURIComponent(draftId)}/regenerate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ feedback }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to regenerate draft');
  }
  const data = await res.json();
  return data.draft;
}

export async function approveAllDrafts(leadId: string): Promise<OutreachDraft[]> {
  const res = await fetch('/api/drafts/approve', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ lead_id: leadId }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Approval failed');
  }
  const data = await res.json();
  return data.drafts || [];
}

export async function fetchSettings(): Promise<IcpSettings> {
  const res = await fetch('/api/settings');
  if (!res.ok) throw new Error('Failed to load settings');
  const data = await res.json();
  return data.settings;
}

export async function saveSettingsToSupabase(settings: IcpSettings): Promise<IcpSettings> {
  const res = await fetch('/api/settings', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(settings),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to save settings');
  }
  const data = await res.json();
  return data.settings;
}
