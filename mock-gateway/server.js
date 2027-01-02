const http = require("http");
const { createHash } = require("crypto");
const PORT = process.env.PORT || 4500;
const JSON_HEADER = { "Content-Type": "application/json" };

let localCart = [];
const dbRecords = new Map(); // Lưu trạng thái giao dịch + attemptKey + DLR (key: requestId)
const gatewayIdToRequestId = new Map(); // Tra cứu nhanh theo gatewayMessageId cho DLR trễ/lặp
const dlrSeenEvents = new Set(); // Chống xử lý trùng lặp từng sự kiện DLR
const auditLogs = [];
const rateLimitWindow = [];
const gatewayFaultPlan = [];
const RATE_LIMIT_MAX = 15; // Tối đa 15 request / 5 giây
const RATE_LIMIT_MS = 5000;

const DLR_STATUS_PRIORITY = {
  SENT: 1,
  FAILED: 2,
  DELIVERED: 3,
  OPT_OUT: 3
};
const SAFE_AUDIT_REASONS = new Set([
  "EMERGENCY_SAFETY_REVIEW",
  "CORE_BANKING_RECONCILIATION",
  "SYSTEM_RECOVERY_COMPLETE",
  "OTHER_OPERATIONAL_CONTROL"
]);

function createInitialSafetyState() {
  return {
    killSwitchActive: false,
    queuePaused: false,
    dataFreshnessSeconds: 12,
    isDataStale: false,
    lastUpdatedBy: "CB",
    lastUpdatedAt: new Date().toISOString()
  };
}

let safetyState = createInitialSafetyState();

function readBody(req) {
  return new Promise((resolve) => {
    let raw = "";
    req.on("data", (c) => (raw += c));
    req.on("end", () => {
      try {
        resolve(raw ? JSON.parse(raw) : {});
      } catch {
        resolve({});
      }
    });
  });
}

function checkRateLimit() {
  const now = Date.now();
  while (rateLimitWindow.length > 0 && now - rateLimitWindow[0] > RATE_LIMIT_MS) {
    rateLimitWindow.shift();
  }
  if (rateLimitWindow.length >= RATE_LIMIT_MAX) {
    return false;
  }
  rateLimitWindow.push(now);
  return true;
}

function calculateBackoffMs(retryCount = 0, baseDelayMs = 500, maxDelayMs = 8000) {
  const safeRetry = Math.max(0, Number(retryCount) || 0);
  const exponential = baseDelayMs * Math.pow(2, safeRetry);
  const jitter = Math.floor(Math.random() * 150);
  return Math.min(exponential + jitter, maxDelayMs);
}

function appendAuditLog(actionType, actor, reason) {
  const auditLogId = `AUD-${Date.now()}-${Math.floor(100 + Math.random() * 900)}`;
  const entry = {
    auditLogId,
    actionType,
    actor: safeAuditActor(actor),
    reason: safeAuditReason(reason),
    timestamp: new Date().toISOString()
  };
  auditLogs.push(entry);
  return entry;
}

function safeAuditActor(actor) {
  const value = typeof actor === "string" ? actor.trim() : "";
  if (!value || value === "SYSTEM") {
    return "SYSTEM";
  }
  if (/^OP-[0-9A-F]{16}$/.test(value)) {
    return value;
  }
  const digest = createHash("sha256").update(value, "utf8").digest("hex");
  return `OP-${digest.slice(0, 16).toUpperCase()}`;
}

function safeAuditReason(reason) {
  return SAFE_AUDIT_REASONS.has(reason) ? reason : "OTHER_OPERATIONAL_CONTROL";
}

function findRecordByDlrPayload(body) {
  const requestId = body.idempotencyKey || body.requestId;
  if (requestId && dbRecords.has(requestId)) {
    return dbRecords.get(requestId);
  }
  if (body.gatewayMessageId && gatewayIdToRequestId.has(body.gatewayMessageId)) {
    const reqId = gatewayIdToRequestId.get(body.gatewayMessageId);
    return dbRecords.get(reqId) || null;
  }
  return null;
}

async function sendReceiptToBackend(record, deliveryStatus) {
  const backendUrl = process.env.GATEWAY_RECEIPT_BASE_URL;
  const token = process.env.GATEWAY_WEBHOOK_TOKEN;
  if (!backendUrl && !token) {
    return;
  }
  if (!backendUrl || !token) {
    throw new Error("Gateway receipt callback configuration is incomplete");
  }
  if (!record.idempotencyKey || !record.processInstanceKey
      || !Number.isInteger(record.attemptNumber)) {
    throw new Error("Gateway record has no dispatch reconciliation identity");
  }

  const response = await fetch(
    `${backendUrl.replace(/\/$/, "")}/api/v1/camunda/receipt`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        idempotencyKey: record.idempotencyKey,
        processInstanceKey: record.processInstanceKey,
        attemptNumber: record.attemptNumber,
        deliveryStatus,
        gatewayMessageId: record.gatewayMessageId
      })
    }
  );
  if (!response.ok) {
    throw new Error(`Backend receipt callback returned HTTP ${response.status}`);
  }
}

const server = http.createServer(async (req, res) => {
  const { method, url } = req;
  const cleanUrl = (url || "/").split("?")[0];

  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");

  if (method === "OPTIONS") {
    res.writeHead(204);
    return res.end();
  }

  // --- Safety Controls (API Contract v1.0 & SafetyControls.tsx) ---
  if (method === "GET" && cleanUrl === "/api/v1/safety/status") {
    res.writeHead(200, JSON_HEADER);
    return res.end(JSON.stringify(safetyState));
  }

  if (method === "POST" && cleanUrl === "/api/v1/safety/kill-switch") {
    const body = await readBody(req);
    const enabled = Boolean(body.enabled);
    const nowIso = new Date().toISOString();

    safetyState.killSwitchActive = enabled;
    if (enabled) {
      safetyState.queuePaused = true;
    }
    safetyState.lastUpdatedBy = safeAuditActor(body.operatorId);
    safetyState.lastUpdatedAt = nowIso;

    const logEntry = appendAuditLog(
      enabled ? "KILL_SWITCH_ENABLED" : "KILL_SWITCH_DISABLED",
      safetyState.lastUpdatedBy,
      body.reason
    );

    res.writeHead(200, JSON_HEADER);
    return res.end(JSON.stringify({
      status: "SUCCESS",
      killSwitchActive: safetyState.killSwitchActive,
      queuePaused: safetyState.queuePaused,
      auditLogId: logEntry.auditLogId,
      timestamp: nowIso
    }));
  }

  if (method === "POST" && cleanUrl === "/api/v1/safety/queue-pause") {
    const body = await readBody(req);
    const paused = Boolean(body.paused);
    const nowIso = new Date().toISOString();

    if (safetyState.killSwitchActive && !paused) {
      const actor = safeAuditActor(body.operatorId);
      safetyState.lastUpdatedBy = actor;
      safetyState.lastUpdatedAt = nowIso;
      const logEntry = appendAuditLog(
        "QUEUE_RESUME_BLOCKED_BY_KILL_SWITCH",
        body.operatorId,
        body.reason
      );

      res.writeHead(423, JSON_HEADER);
      return res.end(JSON.stringify({
        status: "QUEUE_RESUME_BLOCKED_BY_KILL_SWITCH",
        errorCode: "KILL_SWITCH_ACTIVE",
        queuePaused: true,
        auditLogId: logEntry.auditLogId,
        timestamp: nowIso
      }));
    }

    safetyState.queuePaused = paused;
    safetyState.lastUpdatedBy = safeAuditActor(body.operatorId);
    safetyState.lastUpdatedAt = nowIso;

    const logEntry = appendAuditLog(
      paused ? "QUEUE_PAUSED" : "QUEUE_RESUMED",
      safetyState.lastUpdatedBy,
      body.reason
    );

    res.writeHead(200, JSON_HEADER);
    return res.end(JSON.stringify({
      status: "SUCCESS",
      queuePaused: safetyState.queuePaused,
      auditLogId: logEntry.auditLogId,
      timestamp: nowIso
    }));
  }

  if (method === "GET" && cleanUrl === "/api/v1/safety/audit-logs") {
    res.writeHead(200, JSON_HEADER);
    return res.end(JSON.stringify({
      total: auditLogs.length,
      logs: auditLogs
    }));
  }

  // --- Cart & Checkout Flow ---
  if (method === "POST" && cleanUrl === "/cart/items") {
    const b = await readBody(req);
    localCart.push({ name: b.name || "Iphone 18", price: b.price ?? 999, qty: b.qty ?? 1 });
    res.writeHead(201, JSON_HEADER);
    return res.end(JSON.stringify({ items: localCart }));
  }

  if (method === "GET" && cleanUrl === "/cart") {
    res.writeHead(200, JSON_HEADER);
    return res.end(JSON.stringify({ items: localCart }));
  }

  if (method === "POST" && cleanUrl === "/checkout") {
    if (!localCart.length) {
      res.writeHead(400, JSON_HEADER);
      return res.end(JSON.stringify({ error: "Cart is empty." }));
    }
    const checkedOutItems = [...localCart];
    localCart = [];
    res.writeHead(201, JSON_HEADER);
    return res.end(JSON.stringify({ orderId: `order-${Date.now()}`, items: checkedOutItems, status: "confirmed" }));
  }

  // --- Direct SMS Gateway ---
  if (method === "POST" && cleanUrl === "/api/v1/sms/send") {
    if (safetyState.killSwitchActive) {
      res.writeHead(503, JSON_HEADER);
      return res.end(JSON.stringify({
        errorCode: "KILL_SWITCH_ACTIVE",
        message: "Hệ thống đang bật Global Kill-Switch, từ chối xử lý gửi tin mới.",
        timestamp: new Date().toISOString()
      }));
    }

    const body = await readBody(req);
    if (safetyState.queuePaused && body.bypassQueuePause !== true) {
      res.writeHead(423, JSON_HEADER);
      return res.end(JSON.stringify({
        status: "QUEUE_PAUSED",
        errorCode: "QUEUE_PAUSED",
        requestId: body.requestId || "DEFAULT_REQUEST_ID",
        message: "Hàng đợi gửi SMS đang tạm dừng (Queue Paused)."
      }));
    }

    const content = body.content ?? body.messageContent ?? "";
    const isUnicode = body.isUnicode ?? true;
    const gatewayMessageId = `GW-MSG-${Math.floor(10000 + Math.random() * 90000)}`;
    const sentAt = new Date().toISOString();

    res.writeHead(200, JSON_HEADER);
    return res.end(JSON.stringify({
      status: "SUCCESS",
      errorCode: "00",
      requestId: body.requestId || "DEFAULT_REQUEST_ID",
      gatewayMessageId,
      messageId: gatewayMessageId,
      attemptKey: body.requestId || "DEFAULT_ATTEMPT_KEY",
      deliveryStatus: "SENT",
      sentAt,
      isUnicode,
      totalCharacters: content.length,
      description: "Khao sat API SMS Gateway thanh cong"
    }));
  }

  // --- DLR Webhook (Chống trùng lặp & chống ghi đè lùi trạng thái cuối) ---
  if (method === "POST" && cleanUrl === "/api/v1/sms/webhook/dlr") {
    const body = await readBody(req);
    const deliveredAt = body.deliveredAt || new Date().toISOString();
    const incomingStatus = body.status || "DELIVERED";
    const incomingPriority = DLR_STATUS_PRIORITY[incomingStatus] ?? 1;

    const corrKey = body.requestId || body.gatewayMessageId || body.phoneNumber || "UNKNOWN";
    const dedupKey = `${corrKey}::${incomingStatus}::${deliveredAt}`;

    if (dlrSeenEvents.has(dedupKey)) {
      const existingRecord = findRecordByDlrPayload(body);
      res.writeHead(200, JSON_HEADER);
      return res.end(JSON.stringify({
        code: "00",
        success: true,
        duplicate: true,
        lateOrOutOfOrder: false,
        gatewayMessageId: body.gatewayMessageId || existingRecord?.gatewayMessageId || null,
        requestId: body.requestId || existingRecord?.requestId || null,
        status: existingRecord?.deliveryStatus || incomingStatus,
        deliveredAt: existingRecord?.deliveredAt || deliveredAt,
        errorDetail: existingRecord?.errorDetail ?? (body.errorDetail ?? null),
        description: "Webhook DLR trùng lặp đã được bỏ qua an toàn, giữ nguyên trạng thái."
      }));
    }
    const record = findRecordByDlrPayload(body);
    let effectiveStatus = incomingStatus;
    let effectiveDeliveredAt = deliveredAt;
    let effectiveErrorDetail = body.errorDetail ?? null;
    let lateOrOutOfOrder = false;

    if (record) {
      const currentPriority = DLR_STATUS_PRIORITY[record.deliveryStatus] ?? 0;
      if (currentPriority > incomingPriority) {
        // Webhook đến trễ mang trạng thái cấp thấp hơn (vd SENT về sau DELIVERED/OPT_OUT) -> không ghi đè lùi
        lateOrOutOfOrder = true;
        effectiveStatus = record.deliveryStatus;
        effectiveDeliveredAt = record.deliveredAt;
        effectiveErrorDetail = record.errorDetail;
        record.dlrHistory = record.dlrHistory || [];
        record.dlrHistory.push({
          status: incomingStatus,
          deliveredAt,
          lateOrOutOfOrder: true,
          receivedAt: new Date().toISOString()
        });
      } else if (currentPriority === incomingPriority && record.deliveryStatus === incomingStatus) {
        // Trạng thái trùng mức ưu tiên (vd DELIVERED gửi lặp với timestamp khác hoặc OPT_OUT giữ nguyên)
        lateOrOutOfOrder = true;
        effectiveDeliveredAt = record.deliveredAt || deliveredAt;
        record.dlrHistory = record.dlrHistory || [];
        record.dlrHistory.push({
          status: incomingStatus,
          deliveredAt,
          lateOrOutOfOrder: true,
          receivedAt: new Date().toISOString()
        });
      } else {
        // Nâng cấp lên trạng thái cao hơn (vd SENT -> DELIVERED hoặc OPT_OUT)
        record.deliveryStatus = incomingStatus;
        record.deliveredAt = deliveredAt;
        record.errorDetail = body.errorDetail ?? null;
        record.dlrHistory = record.dlrHistory || [];
        record.dlrHistory.push({
          status: incomingStatus,
          deliveredAt,
          lateOrOutOfOrder: false,
          receivedAt: new Date().toISOString()
        });
      }
      dbRecords.set(record.requestId, record);
    }

    try {
      if (record) {
        await sendReceiptToBackend(record, incomingStatus);
      }
    } catch {
      res.writeHead(503, JSON_HEADER);
      return res.end(JSON.stringify({
        code: "RECONCILIATION_UNAVAILABLE",
        success: false,
        requestId: record.requestId,
        gatewayMessageId: record.gatewayMessageId,
        status: record.deliveryStatus
      }));
    }
    dlrSeenEvents.add(dedupKey);

    res.writeHead(200, JSON_HEADER);
    return res.end(JSON.stringify({
      code: "00",
      success: true,
      duplicate: false,
      lateOrOutOfOrder,
      gatewayMessageId: body.gatewayMessageId || record?.gatewayMessageId || null,
      requestId: body.requestId || record?.requestId || null,
      status: effectiveStatus,
      deliveredAt: effectiveDeliveredAt,
      errorDetail: effectiveErrorDetail,
      description: lateOrOutOfOrder
        ? "Nhận DLR trễ/lệch thứ tự, bảo toàn trạng thái cuối không thất thoát."
        : "Cap nhat DLR thanh cong"
    }));
  }

  // =========================================================================
  // ADAPTER SMS GATEWAY (REC 08, Backoff, Timeout Reconciliation, Idempotency & Rate Limit)
  // =========================================================================
  if (method === "POST" && cleanUrl === "/api/v1/sms/adapter/send") {
    if (safetyState.killSwitchActive) {
      res.writeHead(503, JSON_HEADER);
      return res.end(JSON.stringify({
        errorCode: "KILL_SWITCH_ACTIVE",
        message: "Hệ thống đang bật Global Kill-Switch, từ chối xử lý gửi tin mới.",
        timestamp: new Date().toISOString()
      }));
    }

    const body = await readBody(req);
    const requestId = body.idempotencyKey || body.requestId || "REQ_DEFAULT_001";
    const retryCount = body.retryCount ?? 0;
    const attemptNumber = body.attemptNumber;
    const processInstanceKey = body.processInstanceKey;
    const applicationId = body.applicationId;
    const maxRetries = 3;
    const attemptKey = `ATTEMPT-${requestId}-${retryCount}-${Date.now()}`;

    const plannedFault = gatewayFaultPlan[0];
    if (plannedFault) {
      plannedFault.remaining -= 1;
      if (plannedFault.remaining === 0) {
        gatewayFaultPlan.shift();
      }
      res.setHeader("Retry-After", String(plannedFault.retryAfterSeconds));
      if (plannedFault.statusCode !== 429) {
        res.setHeader("X-Request-Processed", "false");
      }
      res.writeHead(plannedFault.statusCode, JSON_HEADER);
      return res.end(JSON.stringify({
        status: "SIMULATED_GATEWAY_FAILURE",
        requestId,
        retryAfterSeconds: plannedFault.retryAfterSeconds
      }));
    }

    // 1. Chặn hành động "retry mù" khi vượt quá giới hạn (REC 08)
    if (retryCount > maxRetries) {
      res.writeHead(422, JSON_HEADER);
      return res.end(JSON.stringify({
        status: "FAILED_MAX_RETRIES_EXCEEDED",
        errorCode: "REC08_VIOLATION_PREVENTED",
        exceptionReason: "SMS_GATEWAY_MAX_RETRY_EXCEEDED",
        requestId,
        retryCount,
        action: "MOVE_TO_DEAD_LETTER_QUEUE_AND_RECONCILE",
        description: "Chan hanh dong Blind Retry (REC 08): Vuot qua so lan thu cho phep."
      }));
    }

    // 2. Xử lý khi nhà cung cấp timeout, gợi ý exponential backoff & kích hoạt đối soát
    if (body.simulateTimeout === true) {
      const nextRetryCount = retryCount + 1;
      const canRetryWithBackoff = nextRetryCount <= maxRetries;
      const recommendedBackoffMs = canRetryWithBackoff
        ? calculateBackoffMs(retryCount)
        : null;

      res.writeHead(504, JSON_HEADER);
      return res.end(JSON.stringify({
        status: "GATEWAY_TIMEOUT",
        errorCode: "504",
        requestId,
        retryCount,
        canRetryWithBackoff,
        recommendedBackoffMs,
        action: "TRIGGER_RECONCILIATION_JOB",
        description: "Nha cung cap timeout. Adapter dung retry mu, ap dung backoff co kiem soat va kich hoat doi soat."
      }));
    }

    // 3. Kiểm tra trùng lặp Idempotency trước khi tính Rate Limit & Queue Pause
    if (dbRecords.has(requestId)) {
      const existing = dbRecords.get(requestId);
      res.writeHead(200, JSON_HEADER);
      return res.end(JSON.stringify({
        status: "DUPLICATE_REQUEST_IGNORED",
        decision: "SUPPRESSED",
        blockReason: "DUPLICATE_REQUEST_ID",
        errorCode: "00",
        requestId,
        gatewayMessageId: existing.gatewayMessageId,
        attemptKey: existing.attemptKey,
        description: "Giao dịch đã được xử lý trước đó (Idempotent response)."
      }));
    }

    // 4. Kiểm tra hàng đợi đang tạm dừng (Queue Paused)
    if (safetyState.queuePaused && body.bypassQueuePause !== true) {
      res.writeHead(423, JSON_HEADER);
      return res.end(JSON.stringify({
        status: "QUEUE_PAUSED",
        errorCode: "QUEUE_PAUSED",
        requestId,
        message: "Hàng đợi gửi SMS đang tạm dừng (Queue Paused)."
      }));
    }

    // 5. Kiểm tra giới hạn tần suất (Rate Limiting: 429)
    if (!checkRateLimit()) {
      res.setHeader("Retry-After", "5");
      res.writeHead(429, JSON_HEADER);
      return res.end(JSON.stringify({
        status: "TOO_MANY_REQUESTS",
        errorCode: "RATE_LIMIT_EXCEEDED",
        requestId,
        message: "Vượt quá giới hạn tần suất gửi tin (Rate Limiting)."
      }));
    }

    // 6. Ghi nhận bản ghi vào DB mô phỏng và trả về kết quả
    const gatewayMessageId = `GW-MSG-${Math.floor(10000 + Math.random() * 90000)}`;
    const sentAt = new Date().toISOString();
    const recommendedBackoffMs = retryCount > 0 ? calculateBackoffMs(retryCount) : 0;

    dbRecords.set(requestId, {
      requestId,
      idempotencyKey: body.idempotencyKey || requestId,
      processInstanceKey,
      attemptNumber,
      applicationId,
      processInstanceId: body.processInstanceId || "camunda-proc-default",
      customerId: body.customerId || null,
      phoneNumber: body.phoneNumber || "0901234567",
      templateCode: body.templateCode || "TPL_PAYMENT_RETRY_01",
      content: body.content ?? body.messageContent ?? "",
      gatewayMessageId,
      attemptKey,
      deliveryStatus: "SENT",
      sentAt,
      deliveredAt: null,
      errorDetail: null,
      dlrHistory: [],
      timestamp: Date.now()
    });
    gatewayIdToRequestId.set(gatewayMessageId, requestId);

    res.writeHead(200, JSON_HEADER);
    return res.end(JSON.stringify({
      status: "ADAPTER_SUCCESS",
      errorCode: "00",
      decision: "QUEUED_FOR_SMS",
      requestId,
      gatewayMessageId,
      attemptKey,
      deliveryStatus: "SENT",
      sentAt,
      recommendedBackoffMs,
      idempotencyKeyVerified: true,
      description: "Adapter xu ly thanh cong ban tin, ghi nhan attempt key va tuan thu REC 08."
    }));
  }

  // Endpoint kiểm tra nhanh các bản ghi trong DB mô phỏng
  if (method === "GET" && cleanUrl === "/api/v1/sms/db/records") {
    res.writeHead(200, JSON_HEADER);
    return res.end(JSON.stringify({
      totalRecords: dbRecords.size,
      records: Array.from(dbRecords.values())
    }));
  }

  // Endpoint reset trạng thái tạm cho các lượt chạy test tự động
  if (method === "POST" && cleanUrl === "/api/v1/test/reset") {
    localCart = [];
    dbRecords.clear();
    gatewayIdToRequestId.clear();
    dlrSeenEvents.clear();
    auditLogs.length = 0;
    rateLimitWindow.length = 0;
    gatewayFaultPlan.length = 0;
    safetyState = createInitialSafetyState();
    res.writeHead(200, JSON_HEADER);
    return res.end(JSON.stringify({ status: "RESET_OK", timestamp: new Date().toISOString() }));
  }

  if (method === "POST" && cleanUrl === "/api/v1/test/gateway-faults") {
    const body = await readBody(req);
    const statusCode = body.statusCode;
    const count = body.count ?? 1;
    const retryAfterSeconds = body.retryAfterSeconds ?? 5;
    if (![429, 502, 503, 504].includes(statusCode)
        || !Number.isInteger(count) || count < 1 || count > 20
        || !Number.isInteger(retryAfterSeconds)
        || retryAfterSeconds < 1 || retryAfterSeconds > 3600) {
      res.writeHead(400, JSON_HEADER);
      return res.end(JSON.stringify({ error: "Invalid gateway fault plan" }));
    }
    gatewayFaultPlan.push({ statusCode, remaining: count, retryAfterSeconds });
    res.writeHead(200, JSON_HEADER);
    return res.end(JSON.stringify({
      status: "FAULT_PLAN_SET",
      statusCode,
      remaining: count,
      retryAfterSeconds
    }));
  }

  res.writeHead(404, JSON_HEADER);
  res.end(JSON.stringify({ error: "Endpoint not defined" }));
});

server.listen(PORT, () => console.log(`Mock server on port ${PORT}`));