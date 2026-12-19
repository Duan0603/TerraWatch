import assert from 'node:assert/strict';
import { toHistoryEntry } from '../src/api/broadcastHistory.js';

// Story 4.5: lịch sử phát lệnh đọc từ máy chủ (GET /notifications/broadcasts), không còn từ localStorage.
export async function testBroadcastHistory() {
  console.log('\n▶ testBroadcastHistory');
  const base = {
    broadcastId: '67136a62-ac18-4124-b36e-bc9319d6f916',
    sentAt: '2026-11-07T08:00:00Z',
    areaId: 1,
    areaName: 'Vùng trọng điểm 1: Mù Cang Chải (Yên Bái)',
    severity: 'extreme',
    message: 'Sơ tán ngay',
    senderName: 'Demo Admin',
    runId: null,
    recipients: 3,
    sent: 3,
    failed: 0,
    status: 'active'
  };

  const ok = toHistoryEntry(base);
  assert.equal(ok.id, 'BC-67136a62');
  assert.equal(ok.broadcastId, base.broadcastId);
  assert.equal(ok.location, base.areaName);
  assert.equal(ok.issuedBy, 'Demo Admin');
  assert.equal(ok.urgency, 'EXTREME');
  assert.equal(ok.recipientsTotal, 3);
  assert.equal(ok.deliveredCount, 3);
  assert.equal(ok.status, 'ĐÃ GỬI');
  assert.equal(ok.timestamp, '15:00 07/11/2026 (UTC+7)'); // 08:00 UTC hiển thị theo giờ Việt Nam
  console.log('  ✓ server row maps to the history view in Vietnam time');

  assert.equal(toHistoryEntry({ ...base, sent: 0, failed: 3 }).status, 'GỬI THẤT BẠI');
  assert.equal(toHistoryEntry({ ...base, sent: 2, failed: 1 }).status, 'GỬI MỘT PHẦN');
  assert.equal(toHistoryEntry({ ...base, status: 'revoked' }).status, 'ĐÃ THU HỒI');
  const expired = toHistoryEntry({ ...base, status: 'expired', sent: 0, failed: 3 });
  assert.equal(expired.status, 'GỬI THẤT BẠI'); // hết hạn không che kết quả gửi
  assert.equal(expired.expired, true);
  assert.equal(ok.expired, false);
  console.log('  ✓ delivery status: sent / failed / partial / revoked');

  // Story 4.46: SMS counts too, else an SMS-only order that fully failed reads as sent
  const smsFailed = toHistoryEntry({ ...base, recipients: 0, sent: 0, smsRecipients: 2, smsSent: 0, smsFailed: 2 });
  assert.equal(smsFailed.status, 'GỬI THẤT BẠI');
  assert.deepEqual(smsFailed.channels, ['sms']);
  assert.equal(smsFailed.failedCount, 2);
  const mixed = toHistoryEntry({ ...base, smsRecipients: 2, smsSent: 1, smsFailed: 1 });
  assert.equal(mixed.status, 'GỬI MỘT PHẦN');
  assert.deepEqual(mixed.channels, ['fcm', 'sms']);
  assert.deepEqual([mixed.deliveredCount, mixed.recipientsTotal, mixed.failedCount], [4, 5, 1]);
  assert.deepEqual(ok.channels, ['fcm']);
  console.log('  ✓ SMS counts in the status, the totals and the channels');

  // Story 4.48: sent in the background
  const sending = toHistoryEntry({ ...base, sent: 1, failed: 1 });
  assert.equal(sending.status, 'ĐANG GỬI');
  assert.equal(sending.failedCount, 1); // a message still waiting is not a failed one
  assert.equal(toHistoryEntry({ ...base, smsRecipients: 2, smsSent: 0, smsFailed: 0 }).status, 'ĐANG GỬI');
  assert.equal(toHistoryEntry({ ...base, sent: 1, failed: 1, status: 'revoked' }).status, 'ĐÃ THU HỒI');
  assert.equal(toHistoryEntry({ ...base, sent: 0, failed: 0, status: 'expired' }).status, 'GỬI THẤT BẠI'); // cut off before 4.48
  console.log('  ✓ an unfinished order reads as being sent');

  const noArea = toHistoryEntry({ ...base, areaName: null, areaId: 7, senderName: null });
  assert.equal(noArea.location, 'Khu vực #7');
  assert.equal(noArea.issuedBy, 'Không rõ');
  console.log('  ✓ missing area or sender is labelled, not left blank');
  console.log('✅ testBroadcastHistory PASSED!');
}
