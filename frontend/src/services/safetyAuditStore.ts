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
  outcome: 'SUCCESS' | 'FAILED';
}

const SAFETY_KEY = 'unit-camunda-safety-state';
const AUDIT_KEY = 'unit-camunda-safety-audit';

export const SAFETY_SYNC_EVENT = 'unit-camunda-safety-sync';

const defaultSafetyState = (): SafetyState => ({
  globalKillSwitch: false,
  queuePaused: false,
  reason: 'System active',
  updatedAt: new Date().toISOString(),
  updatedBy: 'System',
});

export const getSafetyState = (): SafetyState => {
  try {
    const saved = window.localStorage.getItem(SAFETY_KEY);
    return saved ? { ...defaultSafetyState(), ...JSON.parse(saved) } : defaultSafetyState();
  } catch {
    return defaultSafetyState();
  }
};

export const getLocalAuditLogs = (): AuditLogEntry[] => {
  try {
    const saved = window.localStorage.getItem(AUDIT_KEY);
    return saved ? (JSON.parse(saved) as AuditLogEntry[]) : [];
  } catch {
    return [];
  }
};

export const updateSafetyState = (
  changes: Partial<Pick<SafetyState, 'globalKillSwitch' | 'queuePaused'>>,
  action: string,
  reason: string
): SafetyState => {
  const current = getSafetyState();
  const updated: SafetyState = {
    ...current,
    ...changes,
    reason,
    updatedAt: new Date().toISOString(),
    updatedBy: 'INT 04 Operator',
  };

  window.localStorage.setItem(SAFETY_KEY, JSON.stringify(updated));
  appendAuditLog({
    id: `${Date.now()}-${action}`,
    timestamp: updated.updatedAt,
    actor: updated.updatedBy,
    action,
    opaqueRef: 'SYSTEM',
    reason,
    outcome: 'SUCCESS',
  });
  window.dispatchEvent(new Event(SAFETY_SYNC_EVENT));
  return updated;
};

export const appendAuditLog = (entry: AuditLogEntry): void => {
  const logs = getLocalAuditLogs();
  window.localStorage.setItem(AUDIT_KEY, JSON.stringify([entry, ...logs].slice(0, 500)));
};

export const formatVietnamTime = (value: string | null | undefined): string => {
  if (!value) return '--';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '--';
  return date.toLocaleString('vi-VN', {
    timeZone: 'Asia/Ho_Chi_Minh',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
};
