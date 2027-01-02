import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  Ban,
  CheckCircle2,
  Clock,
  Inbox,
  Lock,
  Play,
  RefreshCw,
  Search,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import {
  fetchSafetyStateFromApi,
  formatVietnamTime,
  getSafetyState,
  SAFETY_SYNC_EVENT,
  SafetyState,
} from '../services/safetyAuditStore';

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8080';

type QueueFilterStatus = 'OPEN' | 'RESOLVED' | 'CANCELLED' | 'ALL';
type ResolutionReasonCode =
  | 'RETRY_APPROVED_AFTER_REVIEW'
  | 'OPT_OUT_CONFIRMED_CANCEL'
  | 'DATA_REQUIRES_CORRECTION'
  | 'OTHER_OPERATIONAL_REVIEW';

const RESOLUTION_REASON_OPTIONS: Array<{
  value: ResolutionReasonCode;
  label: string;
}> = [
  { value: 'RETRY_APPROVED_AFTER_REVIEW', label: 'Data reviewed; retry approved' },
  { value: 'OPT_OUT_CONFIRMED_CANCEL', label: 'Opt-out confirmed; cancel task' },
  { value: 'DATA_REQUIRES_CORRECTION', label: 'Data correction required' },
  { value: 'OTHER_OPERATIONAL_REVIEW', label: 'Other operational review' },
];

interface HelpQueueTask {
  task_id?: string;
  id?: string;
  opaqueRef?: string;
  masked_phone?: string;
  phone?: string;
  contact_route?: string;
  application_status?: string;
  event_type?: string;
  status?: string;
  priority?: string;
  reason?: string;
  source?: string;
  opt_out?: boolean;
  is_opted_out?: boolean;
  suppressed?: boolean;
  created_at?: string;
  updated_at?: string;
  resolved_at?: string;
}

interface CamundaDeliveryStatus {
  applicationRef: string;
  attemptNumber: number;
  status: string;
  blockReason?: string | null;
  gatewayStatus?: string | null;
  deliveryStatus?: string | null;
  updatedAt: string;
}

interface FeedbackBanner {
  type: 'success' | 'error';
  message: string;
}

// Che mờ chuỗi số nhạy cảm (SĐT / CCCD) nếu xuất hiện trong văn bản (SEC 03)
function maskSensitiveText(text: string): string {
  return text.replace(/(?:\+?\d[\d\s().*-]{5,}\d)/g, (candidate) => {
    const digits = candidate.replace(/\D/g, '');
    if (candidate.includes('*') || digits.length < 7 || digits.length > 20) {
      return '***';
    }
    return `${digits.slice(0, 2)}****${digits.slice(-2)}`;
  });
}

function maskPhone(value: string): string {
  const phone = value.trim();
  if (/^\d{2}\*{4}\d{2}$/.test(phone)) return phone;
  if (phone.includes('*')) return '***';

  const digits = phone.replace(/\D/g, '');
  if (digits.length < 7 || digits.length > 15) return '***';
  return `${digits.slice(0, 2)}****${digits.slice(-2)}`;
}

export const StaffHelpQueuePage: React.FC = () => {
  const [statusFilter, setStatusFilter] = useState<QueueFilterStatus>('OPEN');
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [tasks, setTasks] = useState<HelpQueueTask[]>([]);
  const [deliveryStatuses, setDeliveryStatuses] = useState<CamundaDeliveryStatus[]>([]);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [note, setNote] = useState<ResolutionReasonCode | ''>('');
  const [feedback, setFeedback] = useState<FeedbackBanner | null>(null);
  const [nowMs, setNowMs] = useState<number>(() => Date.now());
  const [safety, setSafety] = useState<SafetyState>(() => getSafetyState());

  useEffect(() => {
    const timer = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  // Đồng bộ trạng thái SafetyControls trực tiếp từ Backend API
  useEffect(() => {
    const loadSafety = async () => {
      try {
        const latest = await fetchSafetyStateFromApi();
        setSafety(latest);
      } catch {
        setSafety(getSafetyState());
      }
    };
    loadSafety();
    const interval = window.setInterval(loadSafety, 10000);
    const syncEvent = () => setSafety(getSafetyState());
    window.addEventListener(SAFETY_SYNC_EVENT, syncEvent);
    return () => {
      window.clearInterval(interval);
      window.removeEventListener(SAFETY_SYNC_EVENT, syncEvent);
    };
  }, []);

  const getTaskId = (task: HelpQueueTask): string => task.task_id || task.id || '';

  const getOpaqueRef = (task: HelpQueueTask | null): string => {
    if (!task) return '--';
    if (task.opaqueRef) return task.opaqueRef;
    const id = getTaskId(task);
    return id ? `REF-${id.slice(0, 8).toUpperCase()}` : '--';
  };

  const getMaskedPhone = (task: HelpQueueTask | null): string => {
    if (!task) return '--';
    const phone = task.masked_phone || task.phone || task.contact_route;
    return phone ? maskPhone(phone) : '***';
  };

  // Kiểm tra trạng thái từ chối liên hệ (Opt-out / Suppression - REC 02 / CAM 05)
  const isTaskOptedOut = (task: HelpQueueTask | null): boolean => {
    if (!task) return false;
    if (task.opt_out || task.is_opted_out || task.suppressed) return true;
    const reasonUpper = (task.reason || '').toUpperCase();
    return (
      reasonUpper.includes('OPT_OUT') ||
      reasonUpper.includes('OPT-OUT') ||
      reasonUpper.includes('DO_NOT_CONTACT') ||
      reasonUpper.includes('SUPPRESSED')
    );
  };

  const fetchTasks = useCallback(async () => {
    setLoading(true);
    try {
      const [response, statusResponse] = await Promise.all([
        fetch(`${API_BASE}/api/help-queue?status=${statusFilter}`),
        fetch(`${API_BASE}/api/v1/camunda/status?limit=8`).catch(() => null),
      ]);
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      const data = await response.json();
      const list: HelpQueueTask[] = Array.isArray(data?.tasks) ? data.tasks : [];
      setTasks(list);
      if (statusResponse?.ok) {
        const statusData = await statusResponse.json();
        setDeliveryStatuses(
          Array.isArray(statusData?.statuses) ? statusData.statuses : []
        );
      }

      if (list.length > 0) {
        setSelectedTaskId((prev) => {
          const stillExists = prev && list.some((t) => getTaskId(t) === prev);
          return stillExists ? prev : getTaskId(list[0]);
        });
      } else {
        setSelectedTaskId(null);
      }
    } catch {
      setFeedback({
        type: 'error',
        message: `Không thể kết nối Backend API (${API_BASE}). Vui lòng kiểm tra server.`,
      });
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    fetchTasks();
  }, [fetchTasks]);

  useEffect(() => {
    const interval = window.setInterval(fetchTasks, 15000);
    return () => window.clearInterval(interval);
  }, [fetchTasks]);

  const filteredTasks = useMemo(() => {
    const keyword = searchTerm.trim().toLowerCase();
    if (!keyword) return tasks;
    return tasks.filter((t) => {
      const id = getTaskId(t).toLowerCase();
      const ref = getOpaqueRef(t).toLowerCase();
      return id.includes(keyword) || ref.includes(keyword);
    });
  }, [tasks, searchTerm]);

  const selectedTask = useMemo(() => {
    if (!selectedTaskId) return null;
    return filteredTasks.find((t) => getTaskId(t) === selectedTaskId) || null;
  }, [filteredTasks, selectedTaskId]);

  const freshnessAgeSeconds = useMemo(() => {
    if (!selectedTask?.created_at) return 0;
    const createdMs = new Date(selectedTask.created_at).getTime();
    if (Number.isNaN(createdMs)) return 0;
    return Math.max(0, Math.floor((nowMs - createdMs) / 1000));
  }, [selectedTask, nowMs]);

  const isStaleData = freshnessAgeSeconds > 60;
  const isSystemBlocked = safety.globalKillSwitch || safety.queuePaused;
  const isTaskOpen = selectedTask?.status === 'OPEN';
  const selectedOptedOut = isTaskOptedOut(selectedTask);
  const isCamundaFailure = selectedTask?.event_type === 'CAMUNDA_WORKER_FAILURE';

  const handleResolveTask = async (action: 'RETRY' | 'CANCEL') => {
    if (!selectedTask) return;
    const taskId = getTaskId(selectedTask);
    const opaqueRef = getOpaqueRef(selectedTask);

    if (action === 'RETRY' && isCamundaFailure) {
      setFeedback({
        type: 'error',
        message: 'Camunda job đã hoàn tất dead-letter; hãy tạo process mới sau khi staff review.',
      });
      return;
    }

    if (isSystemBlocked) {
      setFeedback({
        type: 'error',
        message: 'Thao tác bị chặn bởi SafetyControls (Kill-Switch hoặc Queue Pause đang bật).',
      });
      return;
    }

    if (action === 'RETRY' && selectedOptedOut) {
      setFeedback({
        type: 'error',
        message: 'Vi phạm quy tắc CAM 05: Khách hàng đã từ chối liên hệ (Opt-out), cấm gửi lại!',
      });
      return;
    }

    if (!note) {
      setFeedback({
        type: 'error',
        message: 'Vui lòng chọn lý do xử lý trước khi tiếp tục (CAM 05 / SEC 04).',
      });
      return;
    }

    setSubmitting(true);
    setFeedback(null);

    try {
      const response = await fetch(`${API_BASE}/api/tasks/${encodeURIComponent(taskId)}/resolve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action,
          note,
        }),
      });

      const payload = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(payload?.detail || `Lỗi xử lý (${response.status})`);
      }

      setFeedback({
        type: 'success',
        message:
          action === 'RETRY'
            ? `Đã duyệt gửi lại (RETRY) thành công cho hồ sơ ${opaqueRef}.`
            : `Đã hủy bỏ (CANCEL) ca ngoại lệ cho hồ sơ ${opaqueRef}.`,
      });

      setNote('');
      await fetchTasks();
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Không thể xử lý nhiệm vụ.';
      setFeedback({ type: 'error', message });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex-1 p-6 bg-slate-50 overflow-y-auto space-y-4">
      {/* Thanh cảnh báo khi SafetyControls đang bật (ARC 07) */}
      {isSystemBlocked && (
        <div className="p-3 rounded-xl bg-red-50 border border-red-300 text-red-800 flex items-center justify-between text-xs font-semibold">
          <div className="flex items-center gap-2">
            <ShieldAlert size={16} />
            <span>
              {safety.globalKillSwitch
                ? 'GLOBAL KILL-SWITCH ĐANG BẬT:'
                : 'HÀNG ĐỢI ĐANG TẠM DỪNG (QUEUE PAUSED):'}{' '}
              Khóa toàn bộ thao tác duyệt gửi lại (Retry) và hủy ca (Cancel) để đảm bảo an toàn.
            </span>
          </div>
          <span className="font-mono text-[11px]">{formatVietnamTime(safety.updatedAt)}</span>
        </div>
      )}

      {/* Thông báo phản hồi thao tác */}
      {feedback && (
        <div
          className={`p-3 rounded-xl border flex items-center justify-between text-xs font-semibold ${
            feedback.type === 'success'
              ? 'bg-emerald-50 border-emerald-300 text-emerald-800'
              : 'bg-red-50 border-red-300 text-red-800'
          }`}
        >
          <div className="flex items-center gap-2">
            {feedback.type === 'success' ? <CheckCircle2 size={16} /> : <AlertCircle size={16} />}
            <span>{feedback.message}</span>
          </div>
          <button
            onClick={() => setFeedback(null)}
            className="text-[11px] underline opacity-75 hover:opacity-100"
          >
            Đóng
          </button>
        </div>
      )}

      <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-4 space-y-3">
        <div className="flex justify-between items-center">
          <div>
            <h3 className="font-bold text-slate-800 text-sm">Latest Camunda Dispatch Outcomes</h3>
            <p className="text-[10px] text-slate-500">
              Read-only status mirror for Operate reconciliation; use Operate to retry incidents.
            </p>
          </div>
          <span className="text-[10px] font-bold text-slate-500">
            {deliveryStatuses.length} recent
          </span>
        </div>
        {deliveryStatuses.length === 0 ? (
          <div className="text-xs text-slate-400">No worker delivery status has been synchronized.</div>
        ) : (
          <div className="grid gap-2 md:grid-cols-2">
            {deliveryStatuses.map((delivery) => (
              <div
                key={`${delivery.applicationRef}:${delivery.attemptNumber}`}
                className="min-w-0 rounded-lg border border-slate-100 bg-slate-50 p-2.5 text-[10px]"
              >
                <div className="flex justify-between gap-2">
                  <span className="font-extrabold text-slate-800">{delivery.status}</span>
                  <span className="text-slate-400">{formatVietnamTime(delivery.updatedAt)}</span>
                </div>
                <div className="mt-1 truncate font-mono text-slate-600">
                  {delivery.applicationRef} · attempt {delivery.attemptNumber}
                </div>
                {(delivery.deliveryStatus || delivery.gatewayStatus) && (
                  <div className="mt-1 text-slate-600">
                    Gateway: {delivery.deliveryStatus || delivery.gatewayStatus}
                  </div>
                )}
                {delivery.blockReason && (
                  <div className="mt-1 truncate text-amber-700">{delivery.blockReason}</div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="grid grid-cols-12 gap-6">
        {/* Cột trái: Camunda Task List */}
        <div className="col-span-4 bg-white rounded-xl shadow-sm border border-slate-200 p-4 flex flex-col h-full">
          <div className="flex justify-between items-center mb-3 pb-3 border-b border-slate-100">
            <div className="flex items-center space-x-2">
              <h3 className="font-bold text-slate-800 text-sm">Camunda Task List</h3>
              <span className="bg-blue-50 text-blue-700 text-xs font-bold px-2 py-0.5 rounded-full">
                {filteredTasks.length}
              </span>
            </div>
            <button
              onClick={fetchTasks}
              disabled={loading}
              title="Làm mới danh sách từ Backend"
              className="p-1.5 text-slate-500 hover:text-blue-600 rounded-lg hover:bg-slate-100 transition-colors"
            >
              <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            </button>
          </div>

          <div className="grid grid-cols-4 gap-1 bg-slate-100 p-1 rounded-lg mb-3 text-[11px] font-bold">
            {(['OPEN', 'RESOLVED', 'CANCELLED', 'ALL'] as QueueFilterStatus[]).map((st) => (
              <button
                key={st}
                onClick={() => setStatusFilter(st)}
                className={`py-1 rounded-md transition-colors ${
                  statusFilter === st
                    ? 'bg-white text-blue-600 shadow-sm'
                    : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                {st}
              </button>
            ))}
          </div>

          <div className="relative mb-3">
            <Search
              size={13}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search task ID or opaque reference"
              className="w-full pl-8 pr-3 py-1.5 text-xs border border-slate-200 rounded-lg focus:outline-none focus:border-blue-500"
            />
          </div>

          {filteredTasks.length === 0 ? (
            <div className="flex-1 border-2 border-dashed border-slate-200 rounded-xl flex flex-col items-center justify-center p-6 text-center text-slate-400 min-h-[280px]">
              <Inbox size={36} className="mb-2 stroke-1 text-slate-300" />
              <span className="text-xs font-semibold text-slate-500">
                Không có hồ sơ nào ở trạng thái {statusFilter}
              </span>
              <span className="text-[10px] text-slate-400 mt-1">
                Gửi sự kiện lỗi qua POST /events hoặc đổi bộ lọc trạng thái
              </span>
            </div>
          ) : (
            <div className="space-y-2.5 overflow-y-auto max-h-[520px] pr-1">
              {filteredTasks.map((task) => {
                const id = getTaskId(task);
                const isSelected = id === selectedTaskId;
                const optedOut = isTaskOptedOut(task);
                return (
                  <div
                    key={id}
                    onClick={() => {
                      setSelectedTaskId(id);
                      setFeedback(null);
                    }}
                    className={`p-3 rounded-xl border cursor-pointer transition-all ${
                      isSelected
                        ? 'border-emerald-500 bg-emerald-50/40 shadow-sm'
                        : 'border-slate-200 hover:border-slate-300 bg-white'
                    }`}
                  >
                    <div className="flex justify-between items-center text-[11px] mb-1">
                      <span className="font-mono text-emerald-700 font-semibold truncate max-w-[160px]">
                        {id}
                      </span>
                      <div className="flex items-center gap-1">
                        {optedOut && (
                          <span className="font-bold text-[10px] px-1.5 py-0.5 rounded bg-red-100 text-red-700">
                            OPT-OUT
                          </span>
                        )}
                        <span
                          className={`font-bold text-[10px] px-1.5 py-0.5 rounded ${
                            task.status === 'OPEN'
                              ? 'bg-amber-100 text-amber-800'
                              : task.status === 'RESOLVED'
                              ? 'bg-emerald-100 text-emerald-700'
                              : 'bg-slate-200 text-slate-700'
                          }`}
                        >
                          {task.priority || task.status || 'HIGH'}
                        </span>
                      </div>
                    </div>

                    <div className="text-xs font-extrabold text-slate-800">
                      {task.event_type || task.application_status || 'STEP_SUBMITTED'}
                    </div>
                    <div className="text-[10px] text-slate-400 mt-0.5">
                      Created • {formatVietnamTime(task.created_at)}
                    </div>

                    <div className="mt-2 pt-2 border-t border-slate-100 flex justify-between items-center">
                      <span className="font-mono text-[11px] bg-slate-100 text-slate-700 px-2 py-0.5 rounded font-bold">
                        {getOpaqueRef(task)}
                      </span>
                      {isSelected && (
                        <span className="text-[11px] font-bold text-emerald-600">Selected</span>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Cột phải: Chi tiết hồ sơ & xử lý */}
        <div className="col-span-8 space-y-5">
          <div className="flex justify-between items-center">
            <div>
              <h2 className="text-lg font-extrabold text-slate-800">
                {selectedTask
                  ? `Help Customer — ${
                      selectedTask.event_type ||
                      selectedTask.application_status ||
                      'STEP_SUBMITTED'
                    }`
                  : 'Chọn một nhiệm vụ để bắt đầu xử lý'}
              </h2>
              <p className="text-xs text-slate-500">
                Camunda Task ID:{' '}
                <span className="font-mono">{selectedTask ? getTaskId(selectedTask) : '--'}</span> •
                Status: <strong>{selectedTask?.status || '--'}</strong>
              </p>
            </div>
            {selectedTask && (
              <span
                className={`px-3 py-1 rounded-full text-xs font-bold ${
                  selectedTask.status === 'OPEN'
                    ? 'bg-blue-50 text-blue-700 border border-blue-200'
                    : 'bg-slate-200 text-slate-700'
                }`}
              >
                • {selectedTask.status}
              </span>
            )}
          </div>

          {/* Masked Customer Information (SEC 03 - Role-based Minimal Disclosure) */}
          <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-3">
            <div className="flex justify-between items-center pb-2 border-b border-slate-100">
              <span className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
                <Lock size={14} className="text-slate-500" /> Masked Customer Information (INT 04
                Role View)
              </span>
              <span className="text-[10px] bg-slate-100 text-slate-600 px-2 py-0.5 rounded font-bold">
                SEC 03 • Strict PII Masked
              </span>
            </div>

            <div className="grid grid-cols-3 gap-4">
              <div className="bg-slate-50 p-3.5 rounded-lg border border-slate-200">
                <span className="text-[10px] text-slate-400 block mb-1 font-bold">OPAQUE REF ID</span>
                <span className="font-mono text-sm font-extrabold text-slate-800">
                  {getOpaqueRef(selectedTask)}
                </span>
              </div>

              <div className="bg-slate-50 p-3.5 rounded-lg border border-slate-200">
                <span className="text-[10px] text-slate-400 block mb-1 font-bold">MASKED PHONE</span>
                <span className="font-mono text-sm font-extrabold text-slate-800">
                  {getMaskedPhone(selectedTask)}
                </span>
              </div>

              <div className="bg-slate-50 p-3.5 rounded-lg border border-slate-200">
                <span className="text-[10px] text-slate-400 block mb-1 font-bold">
                  CONTACT AUTHORITY
                </span>
                {selectedOptedOut ? (
                  <span className="text-xs font-extrabold text-red-600 flex items-center gap-1">
                    <Ban size={13} /> OPT-OUT / BLOCKED
                  </span>
                ) : (
                  <span className="text-xs font-extrabold text-emerald-700">
                    {selectedTask ? 'PERMITTED (09:00–18:00)' : '--'}
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* Data Freshness Indicator (EVT 07 / NFR 04) */}
          <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-3">
            <div className="flex justify-between items-center">
              <span className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
                <Clock size={14} className="text-blue-600" /> Data Freshness (60s Gate)
              </span>
              <span className="text-[10px] text-slate-400 font-mono">EVT 07 / NFR 04</span>
            </div>

            {!selectedTask ? (
              <div className="text-xs text-slate-400">Chưa chọn hồ sơ để kiểm tra độ tươi dữ liệu.</div>
            ) : (
              <div className="flex items-center justify-between gap-4">
                <div
                  className={`px-3.5 py-2 rounded-lg border font-mono text-xs font-extrabold ${
                    isStaleData
                      ? 'bg-red-50 border-red-300 text-red-700'
                      : 'bg-emerald-50 border-emerald-300 text-emerald-700'
                  }`}
                >
                  {isStaleData
                    ? `STALE DATA (Age: ${freshnessAgeSeconds}s > 60s)`
                    : `LIVE DATA (Age: ${freshnessAgeSeconds}s)`}
                </div>
                <p className="text-xs text-slate-600 flex-1">
                  {isStaleData
                    ? 'Trạng thái hồ sơ đã vượt quá ngưỡng 60 giây (EVT 07). Cần xác minh lại trạng thái nguồn trước khi phê duyệt.'
                    : 'Trạng thái hồ sơ nằm trong cửa sổ 60 giây hợp lệ. Được phép thực hiện bước xử lý ngoại lệ.'}
                </p>
              </div>
            )}
          </div>

          {/* Permitted Staff Actions (INT 04 / CAM 05) */}
          <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-4">
            <div className="flex justify-between items-center pb-2 border-b border-slate-100">
              <span className="text-xs font-bold text-slate-700">
                Permitted Staff Actions (INT 04 / CAM 05)
              </span>
              <span className="text-[10px] font-bold text-red-600">
                No channel switch around opt-out allowed
              </span>
            </div>

            {selectedOptedOut && (
              <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-800 flex items-center gap-2 font-semibold">
                <Ban size={15} className="shrink-0" />
                <span>
                  Khách hàng đã kích hoạt từ chối liên hệ (Opt-out). Nút Duyệt gửi lại (Retry) bị
                  khóa cứng theo chính sách CAM 05 — chỉ được phép Hủy bỏ ca (Cancel).
                </span>
              </div>
            )}

            <div>
              <label className="block text-[11px] font-bold text-slate-700 mb-1">
                Operator Resolution Note &amp; Evidence (Required for Audit Log) *
              </label>
              <select
                value={note}
                onChange={(e) => {
                  const selected = RESOLUTION_REASON_OPTIONS.find(
                    (option) => option.value === e.target.value
                  );
                  setNote(selected?.value ?? '');
                }}
                disabled={!selectedTask || !isTaskOpen || isSystemBlocked}
                className="w-full px-3 py-2 text-xs border border-slate-200 rounded-lg focus:outline-none focus:border-blue-500 disabled:bg-slate-100"
              >
                <option value="">Select an approved resolution reason</option>
                {RESOLUTION_REASON_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex items-center gap-3">
              <button
                onClick={() => handleResolveTask('RETRY')}
                disabled={
                  !selectedTask ||
                  !isTaskOpen ||
                  isSystemBlocked ||
                  selectedOptedOut ||
                  isCamundaFailure ||
                  submitting
                }
                title={
                  isCamundaFailure
                    ? 'Không thể retry job Camunda đã hoàn tất; tạo process mới sau khi review.'
                    : selectedOptedOut
                      ? 'Bị chặn: Khách hàng đã từ chối liên hệ (Opt-out)'
                      : 'Duyệt gửi lại sự kiện'
                }
                className="px-4 py-2 rounded-lg text-xs font-bold text-white bg-emerald-600 hover:bg-emerald-700 disabled:bg-slate-300 flex items-center gap-1.5 transition-colors"
              >
                <Play size={14} />
                {submitting ? 'Đang xử lý...' : 'Duyệt gửi lại (Retry)'}
              </button>

              <button
                onClick={() => handleResolveTask('CANCEL')}
                disabled={!selectedTask || !isTaskOpen || isSystemBlocked || submitting}
                className="px-4 py-2 rounded-lg text-xs font-bold text-red-700 bg-red-50 border border-red-200 hover:bg-red-100 disabled:bg-slate-100 disabled:text-slate-400 disabled:border-slate-200 flex items-center gap-1.5 transition-colors"
              >
                <XCircle size={14} />
                Hủy bỏ ca lỗi (Cancel)
              </button>
            </div>
            {isCamundaFailure && (
              <p className="text-[11px] text-amber-700">
                Job Camunda đã được đóng sau khi vào queue. Chỉ khởi chạy process mới sau khi staff
                xác minh nguyên nhân.
              </p>
            )}
          </div>

          {/* Latest State Summary & Hold Evidence */}
          <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm space-y-2">
            <h4 className="text-xs font-bold text-slate-700 uppercase tracking-wider flex items-center gap-1.5">
              <AlertCircle size={14} className="text-blue-500" /> Latest State Summary &amp; Hold Evidence
            </h4>
            {!selectedTask ? (
              <div className="h-14 bg-slate-50 border border-dashed border-slate-200 rounded-lg flex items-center justify-center text-xs text-slate-400">
                Chọn một nhiệm vụ bên trái để xem lý do SAFE_HOLD và bằng chứng kiểm toán
              </div>
            ) : (
              <div className="p-3 bg-slate-50 rounded-lg border border-slate-200 text-xs space-y-1">
                <div>
                  <span className="font-bold text-slate-700">Hold Reason: </span>
                  <span className="text-slate-600">
                    {maskSensitiveText(
                      selectedTask.reason || 'Application status not found / SAFE_HOLD triggered'
                    )}
                  </span>
                </div>
                <div>
                  <span className="font-bold text-slate-700">Intake Source: </span>
                  <span className="font-mono text-slate-600">
                    {selectedTask.source || 'BANK_EVENT_STREAM'}
                  </span>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};