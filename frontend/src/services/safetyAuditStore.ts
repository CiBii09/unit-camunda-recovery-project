const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8080';

export const SAFETY_SYNC_EVENT = 'bank-ai-06-safety-sync';

export const AUDIT_REASON_OPTIONS = [
  {
    value: 'EMERGENCY_SAFETY_REVIEW',
    label: 'Emergency safety review',
  },
  {
    value: 'CORE_BANKING_RECONCILIATION',
    label: 'Core Banking reconciliation',
  },
  {
    value: 'SYSTEM_RECOVERY_COMPLETE',
    label: 'System recovery completed',
  },
  {
    value: 'OTHER_OPERATIONAL_CONTROL',
    label: 'Other operational control',
  },
] as const;

export type AuditReasonCode = (typeof AUDIT_REASON_OPTIONS)[number]['value'];

export interface SafetyState {
  globalKillSwitch: boolean;
  queuePaused: boolean;
  reason: string;
  updatedAt: string;
  updatedBy: string;
}

export interface AuditLogEntry {
  id: string;
  timestamp: string;
  actor: string;
  action: string;
  opaqueRef: string;
  reason: string;
  outcome: 'SUCCESS' | 'BLOCKED' | 'FAILED' | string;
}

export function getAuditReasonLabel(reason: string): string {
  return AUDIT_REASON_OPTIONS.find((option) => option.value === reason)?.label
    || (reason === 'LEGACY_REASON_REDACTED' ? 'Historical reason redacted' : 'Audit reason');
}

let cachedSafetyState: SafetyState = {
  globalKillSwitch: false,
  queuePaused: false,
  reason: 'System operating normally',
  updatedAt: new Date().toISOString(),
  updatedBy: 'SYSTEM',
};

export function getSafetyState(): SafetyState {
  return cachedSafetyState;
}

export function formatVietnamTime(isoString?: string | null): string {
  if (!isoString) return '--:--:--';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;

  try {
    const formatter = new Intl.DateTimeFormat('en-GB', {
      timeZone: 'Asia/Ho_Chi_Minh',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour12: false,
    });
    const parts = formatter.formatToParts(date);
    const get = (type: string) => parts.find((p) => p.type === type)?.value || '';
    return `${get('hour')}:${get('minute')}:${get('second')} ${get('day')}/${get('month')}/${get('year')}`;
  } catch {
    return date.toLocaleString('vi-VN');
  }
}

function normalizeSafetyResponse(raw: Record<string, unknown>): SafetyState {
  const updated: SafetyState = {
    globalKillSwitch: Boolean(
      raw.killSwitchActive
        ?? raw.kill_switch_active
        ?? raw.kill_switch_enabled
        ?? raw.global_kill_switch
        ?? raw.killSwitchEnabled
        ?? false
    ),
    queuePaused: Boolean(
      raw.queue_paused ?? raw.queuePaused ?? false
    ),
    reason: String(raw.reason || raw.last_reason || 'Updated via SafetyControls'),
    updatedAt: String(
      raw.lastUpdatedAt || raw.updated_at || raw.updatedAt || new Date().toISOString()
    ),
    updatedBy: String(
      raw.lastUpdatedBy || raw.updated_by || raw.operator_id || raw.operatorId || 'INT 04 Operator'
    ),
  };
  cachedSafetyState = updated;
  window.dispatchEvent(new Event(SAFETY_SYNC_EVENT));
  return updated;
}

export async function fetchSafetyStateFromApi(): Promise<SafetyState> {
  const res = await fetch(`${API_BASE}/api/v1/safety/status`);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  const data = await res.json();
  return normalizeSafetyResponse(data || {});
}

export async function toggleKillSwitchApi(
  enabled: boolean,
  reason: AuditReasonCode,
  operatorId = 'INT 04 Operator'
): Promise<SafetyState> {
  const res = await fetch(`${API_BASE}/api/v1/safety/kill-switch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      enabled,
      reason: reason.trim(),
      operatorId,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err?.detail || `Failed to update Kill-Switch (HTTP ${res.status})`);
  }
  const data = await res.json();
  return normalizeSafetyResponse(data || {});
}

export async function toggleQueuePauseApi(
  paused: boolean,
  reason: AuditReasonCode,
  operatorId = 'INT 04 Operator'
): Promise<SafetyState> {
  const res = await fetch(`${API_BASE}/api/v1/safety/queue-pause`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      paused,
      reason: reason.trim(),
      operatorId,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err?.detail || `Failed to update Queue Pause (HTTP ${res.status})`);
  }
  const data = await res.json();
  return normalizeSafetyResponse(data || {});
}

export async function fetchSafetyAuditLogsApi(): Promise<AuditLogEntry[]> {
  const res = await fetch(`${API_BASE}/api/v1/safety/audit-logs`);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  const data = await res.json();
  const list = Array.isArray(data) ? data : Array.isArray(data?.logs) ? data.logs : [];

  return list.map((item: Record<string, unknown>, idx: number) => ({
    id: String(
      item.auditLogId
        || item.audit_log_id
        || item.id
        || item.audit_id
        || `SAFETY-LOG-${idx + 1}`
    ),
    timestamp: String(item.timestamp || item.created_at || new Date().toISOString()),
    actor: String(item.actor || item.operator_id || item.operatorId || 'INT 04 Operator'),
    action: String(
      item.actionType || item.action_type || item.action || item.event_type || 'SAFETY_CONTROL'
    ),
    opaqueRef: String(item.opaque_ref || item.opaqueRef || 'SYSTEM-CTRL'),
    reason: String(item.reason || '--'),
    outcome: String(item.outcome || 'SUCCESS'),
  }));
}
