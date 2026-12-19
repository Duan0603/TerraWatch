import { fmtVN } from '../utils/time.js';

// Không phụ thuộc axios/Vite để kiểm thử được bằng Node (tests/test-broadcast-history.mjs).
// Đếm theo lượt gửi: push + SMS (Story 4.46).
const total = (b) => b.recipients + (b.smsRecipients || 0);
const sent = (b) => b.sent + (b.smsSent || 0);
const failed = (b) => b.failed + (b.smsFailed || 0);
// Story 4.48: còn tin đang chờ gửi. Lệnh hết hiệu lực thì không còn gửi nữa.
export const isSending = (b) => b.status === 'active' && sent(b) + failed(b) < total(b);
const deliveryStatus = (b) => {
  if (b.status === 'revoked') return 'ĐÃ THU HỒI';
  if (isSending(b)) return 'ĐANG GỬI';
  if (total(b) > 0 && sent(b) === 0) return 'GỬI THẤT BẠI';
  if (sent(b) < total(b)) return 'GỬI MỘT PHẦN';
  return 'ĐÃ GỬI';
};

// Một bản ghi lịch sử từ GET /notifications/broadcasts -> dạng hiển thị của BroadcastHistoryModal.
export const toHistoryEntry = (b) => ({
  id: `BC-${b.broadcastId.slice(0, 8)}`,
  broadcastId: b.broadcastId,
  sentAt: b.sentAt, // ISO gốc, để tính "đã phát trong 24h" (dải KPI)
  timestamp: fmtVN(b.sentAt),
  location: b.areaName || `Khu vực #${b.areaId ?? '?'}`,
  scope: 'area',
  scopeLabel: b.areaName || '',
  runId: b.runId,
  channels: [...(b.recipients > 0 || !b.smsRecipients ? ['fcm'] : []), ...(b.smsRecipients > 0 ? ['sms'] : [])],
  recipientsTotal: total(b),
  deliveredCount: sent(b),
  failedCount: failed(b),
  status: deliveryStatus(b),
  expired: b.status === 'expired',
  message: b.message,
  issuedBy: b.senderName || 'Không rõ',
  urgency: (b.severity || '').toUpperCase()
});
