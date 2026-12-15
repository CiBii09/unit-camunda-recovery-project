import React, { useEffect, useState } from 'react';
import { AlertTriangle, PauseCircle, Power, ShieldCheck } from 'lucide-react';
import {
  fetchSafetyStateFromApi,
  getSafetyState,
  SAFETY_SYNC_EVENT,
  SafetyState,
  toggleKillSwitchApi,
  toggleQueuePauseApi,
} from '../../services/safetyAuditStore';

interface SafetyControlsProps {
  onStateUpdated?: (state: SafetyState) => void;
}

export const SafetyControls: React.FC<SafetyControlsProps> = ({ onStateUpdated }) => {
  const [safety, setSafety] = useState<SafetyState>(() => getSafetyState());
  const [confirmControl, setConfirmControl] = useState<{
    type: 'KILL_SWITCH' | 'QUEUE_PAUSE';
    nextValue: boolean;
  } | null>(null);
  const [controlReason, setControlReason] = useState<string>('');
  const [controlSubmitting, setControlSubmitting] = useState<boolean>(false);
  const [controlError, setControlError] = useState<string | null>(null);

  useEffect(() => {
    const loadState = async () => {
      try {
        const latest = await fetchSafetyStateFromApi();
        setSafety(latest);
        onStateUpdated?.(latest);
      } catch {
        setSafety(getSafetyState());
      }
    };

    loadState();

    const syncSafety = () => {
      const current = getSafetyState();
      setSafety(current);
      onStateUpdated?.(current);
    };

    window.addEventListener(SAFETY_SYNC_EVENT, syncSafety);
    return () => window.removeEventListener(SAFETY_SYNC_EVENT, syncSafety);
  }, [onStateUpdated]);

  const handleConfirmSafetyChange = async () => {
    if (!confirmControl) return;
    if (controlReason.trim().length < 10) {
      setControlError('Vui lòng nhập lý do kiểm toán tối thiểu 10 ký tự (SEC 04).');
      return;
    }

    setControlSubmitting(true);
    setControlError(null);

    try {
      const updated =
        confirmControl.type === 'KILL_SWITCH'
          ? await toggleKillSwitchApi(confirmControl.nextValue, controlReason, 'INT 04 Operator')
          : await toggleQueuePauseApi(confirmControl.nextValue, controlReason, 'INT 04 Operator');

      setSafety(updated);
      onStateUpdated?.(updated);
      setControlReason('');
      setConfirmControl(null);
    } catch (err) {
      setControlError(
        err instanceof Error ? err.message : 'Lỗi kết nối Backend khi cập nhật SafetyControls.'
      );
    } finally {
      setControlSubmitting(false);
    }
  };

  return (
    <>
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <ShieldCheck size={18} className="text-blue-600" />
          <div>
            <h3 className="text-xs font-bold text-slate-800 flex items-center gap-2">
              <span>Operational Safety Controls (ARC 07 / OPS 02)</span>
              <span
                className={`text-[10px] px-2 py-0.5 rounded-full font-extrabold ${
                  safety.globalKillSwitch
                    ? 'bg-red-100 text-red-700'
                    : safety.queuePaused
                    ? 'bg-amber-100 text-amber-800'
                    : 'bg-emerald-100 text-emerald-700'
                }`}
              >
                {safety.globalKillSwitch
                  ? 'KILL-SWITCH ON'
                  : safety.queuePaused
                  ? 'QUEUE PAUSED'
                  : 'NORMAL'}
              </span>
            </h3>
            <p className="text-[11px] text-slate-500">
              Real-time emergency stop &amp; queue pause persisted via Backend API (/api/v1/safety)
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => {
              setControlReason('');
              setControlError(null);
              setConfirmControl({
                type: 'QUEUE_PAUSE',
                nextValue: !safety.queuePaused,
              });
            }}
            disabled={safety.globalKillSwitch || controlSubmitting}
            className={`px-3.5 py-2 rounded-lg text-xs font-bold border flex items-center gap-2 transition-colors disabled:opacity-50 ${
              safety.queuePaused
                ? 'bg-amber-600 text-white border-amber-700 hover:bg-amber-700'
                : 'bg-slate-50 text-slate-700 border-slate-300 hover:bg-slate-100'
            }`}
          >
            <PauseCircle size={15} />
            {safety.queuePaused ? 'Queue Paused (Click to Resume)' : 'Pause Help Queue'}
          </button>

          <button
            type="button"
            onClick={() => {
              setControlReason('');
              setControlError(null);
              setConfirmControl({
                type: 'KILL_SWITCH',
                nextValue: !safety.globalKillSwitch,
              });
            }}
            disabled={controlSubmitting}
            className={`px-3.5 py-2 rounded-lg text-xs font-bold border flex items-center gap-2 transition-colors disabled:opacity-50 ${
              safety.globalKillSwitch
                ? 'bg-red-600 text-white border-red-700 hover:bg-red-700'
                : 'bg-red-50 text-red-700 border-red-200 hover:bg-red-100'
            }`}
          >
            <Power size={15} />
            {safety.globalKillSwitch
              ? 'KILL-SWITCH ON (Click to Restore)'
              : 'Global Kill-Switch'}
          </button>
        </div>
      </div>

      {confirmControl && (
        <div className="fixed inset-0 bg-slate-900/40 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-xl border border-slate-200 shadow-lg max-w-md w-full p-5 space-y-4">
            <div className="flex items-center gap-2 text-slate-800">
              <AlertTriangle size={18} className="text-amber-600" />
              <h4 className="text-sm font-bold">
                Confirm{' '}
                {confirmControl.type === 'KILL_SWITCH'
                  ? 'Global Kill-Switch'
                  : 'Help Queue Pause'}{' '}
                ({confirmControl.nextValue ? 'ACTIVATE' : 'RESTORE'})
              </h4>
            </div>
            <p className="text-xs text-slate-600">
              Per SEC 04 &amp; ARC 07, every operational stop or resume action requires an explicit audit
              reason (min 10 chars) persisted to Backend Audit Trail.
            </p>
            <div>
              <div className="flex justify-between items-center mb-1">
                <label className="text-[11px] font-bold text-slate-700">
                  Mandatory Audit Reason *
                </label>
                <button
                  type="button"
                  onClick={() =>
                    setControlReason(
                      confirmControl.nextValue
                        ? 'Tạm dừng khẩn cấp để kiểm tra an toàn kết nối Core Banking (OPS 02).'
                        : 'Hoàn tất kiểm tra an toàn hệ thống, khôi phục vận hành bình thường.'
                    )
                  }
                  className="text-[10px] text-blue-600 hover:underline font-semibold"
                >
                  + Điền mẫu chuẩn
                </button>
              </div>
              <textarea
                rows={3}
                value={controlReason}
                onChange={(e) => setControlReason(e.target.value)}
                placeholder="Nhập rõ lý do thực hiện thao tác kiểm soát an toàn (tối thiểu 10 ký tự)..."
                className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg focus:outline-none focus:border-blue-500"
              />
              {controlError && (
                <p className="text-[11px] text-red-600 font-semibold mt-1">{controlError}</p>
              )}
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => {
                  setConfirmControl(null);
                  setControlReason('');
                  setControlError(null);
                }}
                disabled={controlSubmitting}
                className="px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmSafetyChange}
                disabled={controlSubmitting || controlReason.trim().length < 10}
                className="px-4 py-1.5 text-xs font-bold text-white bg-blue-600 hover:bg-blue-700 disabled:bg-slate-300 rounded-lg"
              >
                {controlSubmitting ? 'Saving...' : 'Confirm & Log Audit'}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};