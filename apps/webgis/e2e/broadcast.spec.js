import { test, expect } from '@playwright/test';
import { mockBackend, forecastItem } from './helpers.js';

const SMS = (q) => `[TERRAWATCH-TEST] ${q.riskLevel} ${q.incidentPhase} area ${q.areaId}`;
const preview = (q) => ({ subscribers: 3, devices: 5, smsSubscribers: 2, smsText: q.riskLevel ? SMS(q) : null });

// Mocked API. The test stops at the confirmation step and proves nothing was posted: no FCM is ever sent.

test('admin previews recipients and reaches the confirmation, without sending', async ({ page }) => {
  const calls = await mockBackend(page, 'admin', ({ path, query }) => {
    if (path === '/forecasts/review-queue') return [forecastItem('run-high', 'Mù Cang Chải - E2E', 'high', { reviewStatus: 'approved' })];
    if (path === '/monitoring-areas') return [{ area_id: 1, name: 'Khu E2E Yên Bái', is_active: true, geometry_geojson: null }];
    if (path === '/notifications/broadcast/preview') return preview(query);
    if (path.includes('/broadcast')) return [500, {}]; // any real send would fail loudly
  });

  await page.goto('/');
  await page.getByRole('button', { name: 'Phát cảnh báo' }).click();

  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText('PHÁT LỆNH CẢNH BÁO THIÊN TAI KHẨN CẤP');
  await dialog.getByLabel('Khu vực phát cảnh báo').selectOption({ label: 'Khu E2E Yên Bái' });
  await expect(dialog).toContainText('Người nhận dự kiến: 3 người đăng ký Push, 5 thiết bị; 2 người nhận SMS.');

  // Story 4.46: the phase is never assumed; the risk comes from the approved forecast; the exact SMS is shown
  const next = dialog.getByRole('button', { name: /Tiếp Tục Xác Nhận Phát Lệnh/ });
  await expect(dialog.getByLabel('Giai đoạn')).toHaveValue('');
  await expect(dialog.getByLabel('Mức nguy cơ')).toHaveValue('high');
  await expect(next).toBeDisabled();
  await dialog.getByLabel('Giai đoạn').selectOption('pre_incident');
  const text = '[TERRAWATCH-TEST] high pre_incident area 1';
  await expect(dialog.getByTestId('sms-text')).toHaveText(text);
  await expect(dialog).toContainText(`${text.length}/160 ký tự`);

  await dialog.getByRole('button', { name: /Tiếp Tục Xác Nhận Phát Lệnh/ }).click();
  await expect(dialog).toContainText('XÁC NHẬN BÁO ĐỘNG ĐỎ KHẨN CẤP');
  await expect(dialog).toContainText('Sẽ gửi tới 5 thiết bị nhận Push và 2 người nhận SMS.');
  await expect(dialog.getByTestId('sms-text')).toHaveText(text);

  // Two-step safety: the send button needs the typed phrase. We unlock it, then stop.
  const send = dialog.getByRole('button', { name: /XÁC NHẬN PHÁT LỆNH NGAY/ });
  await expect(send).toBeDisabled();
  await dialog.getByPlaceholder('XAC NHAN').fill('XAC NHAN');
  await expect(send).toBeEnabled();

  expect(calls.filter((c) => c.method === 'POST')).toEqual([]);
});

test('the basis list offers only approved, unexpired forecasts; picking one fills its area and message and is sent as runId', async ({ page }) => {
  const second = forecastItem('run-b', 'Ô Thứ Hai E2E', 'medium', { reviewStatus: 'approved' });
  second.unit.areaId = 2;
  const calls = await mockBackend(page, 'admin', ({ method, path, query }) => {
    if (path === '/forecasts/review-queue') return [
      forecastItem('run-a', 'Ô Đã Duyệt E2E', 'high', { reviewStatus: 'approved' }),
      second,
      forecastItem('run-p', 'Ô Chờ E2E', 'high'),
      forecastItem('run-x', 'Ô Hết Hạn E2E', 'high', { reviewStatus: 'approved', expired: true })
    ];
    if (path === '/monitoring-areas') return [
      { area_id: 1, name: 'Khu E2E Yên Bái', is_active: true, geometry_geojson: null },
      { area_id: 2, name: 'Khu E2E Lào Cai', is_active: true, geometry_geojson: null }
    ];
    if (path === '/notifications/broadcast/preview') return preview(query);
    if (method === 'POST' && path === '/core/notifications/broadcast') {
      return { broadcast_id: 'b-1', timestamp: new Date().toISOString(), recipients_estimated: 5, status: 'QUEUED' };
    }
  });

  await page.goto('/');
  await page.getByRole('button', { name: 'Phát cảnh báo' }).click();
  const dialog = page.getByRole('dialog');
  const basis = dialog.getByLabel(/CĂN CỨ PHÁT LỆNH/);
  const options = await basis.locator('option').allTextContents();
  expect(options.some((o) => o.includes('Ô Đã Duyệt E2E'))).toBe(true);
  expect(options.some((o) => o.includes('Ô Thứ Hai E2E'))).toBe(true);
  expect(options.some((o) => o.includes('Ô Chờ E2E') || o.includes('Ô Hết Hạn E2E'))).toBe(false);
  await expect(basis).toHaveValue('run-a'); // the selected approved forecast is preset

  await basis.selectOption('run-b');
  await expect(dialog.getByLabel('Khu vực phát cảnh báo')).toHaveValue('2');
  await expect(dialog.locator('textarea')).toHaveValue(/Ô Thứ Hai E2E/);
  await expect(dialog.getByLabel('Mức nguy cơ')).toHaveValue('medium');
  await dialog.getByLabel('Giai đoạn').selectOption('during_incident');
  // the ready-made app text only says "evacuate now" at high risk while it is happening
  await expect(dialog.locator('textarea')).toHaveValue(/THEO DÕI.*Ô Thứ Hai E2E/);
  await dialog.getByLabel('Mức nguy cơ').selectOption('high');
  await expect(dialog.locator('textarea')).toHaveValue(/sơ tán ngay/);
  await dialog.getByLabel('Mức nguy cơ').selectOption('medium');
  await expect(dialog.locator('textarea')).toHaveValue(/THEO DÕI/);

  await dialog.getByRole('button', { name: /Tiếp Tục Xác Nhận Phát Lệnh/ }).click();
  await expect(dialog).toContainText('Căn cứ: dự báo đã duyệt Ô Thứ Hai E2E');
  await dialog.getByPlaceholder('XAC NHAN').fill('XAC NHAN');
  await dialog.getByRole('button', { name: /XÁC NHẬN PHÁT LỆNH NGAY/ }).click();
  await expect.poll(() => calls.find((c) => c.method === 'POST' && c.path === '/core/notifications/broadcast')?.body)
    .toMatchObject({ runId: 'run-b', areaId: 2, riskLevel: 'medium', incidentPhase: 'during_incident' });
});

async function order(page, message) {
  await page.getByRole('button', { name: 'Phát cảnh báo' }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Khu vực phát cảnh báo').selectOption('1');
  await dialog.getByLabel('Giai đoạn').selectOption('during_incident');
  await dialog.getByLabel('Mức nguy cơ').selectOption('high');
  await dialog.locator('textarea').fill(message);
  await dialog.getByRole('button', { name: /Tiếp Tục Xác Nhận Phát Lệnh/ }).click();
  await dialog.getByPlaceholder('XAC NHAN').fill('XAC NHAN');
  await dialog.getByRole('button', { name: /XÁC NHẬN PHÁT LỆNH NGAY/ }).click();
  return dialog;
}

test('a lost answer is reported as unknown; the same order keeps its id after reopening, another order gets a new one', async ({ page }) => {
  const calls = await mockBackend(page, 'admin', ({ method, path, query }) => {
    if (path === '/monitoring-areas') return [{ area_id: 1, name: 'Khu E2E Yên Bái', is_active: true, geometry_geojson: null }];
    if (path === '/notifications/broadcast/preview') return preview(query);
    if (method === 'POST' && path === '/core/notifications/broadcast') return [504, {}];
  });
  await page.goto('/');
  for (const message of ['Lệnh A', 'Lệnh B', 'Lệnh A']) {
    const dialog = await order(page, message);
    await expect(dialog.getByRole('alert')).toContainText('Chưa rõ lệnh đã được phát hay chưa');
    await expect(dialog.getByRole('alert')).not.toContainText('Chưa có tin nào được phát');
    await dialog.getByRole('button').first().click(); // X: close and reopen
    await expect(dialog).toHaveCount(0);
  }
  const [a, b, again] = calls.filter((c) => c.path === '/core/notifications/broadcast').map((c) => c.body.eventId);
  expect(again).toBe(a);
  expect(b).not.toBe(a);
});

test('the result screen says "sending" until every message has a result, then shows the final counts and the SMS error', async ({ page }) => {
  let rows = [{ sent: 2, failed: 0, smsSent: 0, smsFailed: 0 }, { sent: 5, failed: 0, smsSent: 0, smsFailed: 2 }];
  const calls = await mockBackend(page, 'admin', ({ method, path, query }) => {
    if (path === '/monitoring-areas') return [{ area_id: 1, name: 'Khu E2E Yên Bái', is_active: true, geometry_geojson: null }];
    if (path === '/notifications/broadcast/preview') return preview(query);
    if (method === 'POST' && path === '/core/notifications/broadcast') {
      return { broadcast_id: 'b-partial-1', timestamp: new Date().toISOString(), recipients_estimated: 5, sms_recipients: 2, status: 'QUEUED' };
    }
    if (path === '/notifications/broadcasts' && query.limit === '20') {
      // revoked while messages are in flight: still not finished
      return [{ broadcastId: 'b-partial-1', status: 'revoked', recipients: 5, smsRecipients: 2, ...(rows.length > 1 ? rows.shift() : rows[0]) }];
    }
    if (path === '/notifications/broadcast/b-partial-1/deliveries') return [
      { channel: 'app_push', status: 'sent', errorMessage: null }, { channel: 'sms', status: 'failed', errorMessage: 'eSMS 103' }];
  });
  await page.goto('/');
  const dialog = await order(page, 'Lệnh C');
  await expect(dialog).toContainText('ĐANG GỬI CẢNH BÁO');
  await expect(dialog).not.toContainText('ĐÃ GỬI LỆNH CẢNH BÁO');
  await expect(dialog).toContainText('Thông báo app: 2/5 thiết bị. SMS: 0/2 tin.'); // live counts, still sending
  await expect(dialog).toContainText('ĐANG GỬI CẢNH BÁO');
  await expect(dialog).toContainText('CHỈ GỬI ĐƯỢC MỘT PHẦN');
  await expect(dialog).toContainText('SMS: 0/2 tin (2 lỗi: eSMS 103)');
  await expect(dialog).not.toContainText('ĐÃ GỬI LỆNH CẢNH BÁO');
  // finished: no more polling
  const polls = () => calls.filter((c) => c.path === '/notifications/broadcasts' && c.query?.limit === '20').length;
  const done = polls();
  await page.waitForTimeout(2500);
  expect(polls()).toBe(done);
});

test('closing the form while sending keeps the order id until the result was seen, so a resend is not a second alert', async ({ page }) => {
  await mockBackend(page, 'admin', ({ path, query }) => {
    if (path === '/monitoring-areas') return [{ area_id: 1, name: 'Khu E2E Yên Bái', is_active: true, geometry_geojson: null }];
    if (path === '/notifications/broadcast/preview') return preview(query);
    if (path === '/notifications/broadcasts') return [{ broadcastId: 'b-slow-12', status: 'active', recipients: 5, sent: 5, failed: 0, smsRecipients: 0, smsSent: 0, smsFailed: 0 }];
  });
  const ids = [];
  let release;
  await page.route('**/api/v1/core/notifications/broadcast', async (route) => {
    if (route.request().method() === 'OPTIONS') return route.fallback();
    ids.push(route.request().postDataJSON().eventId);
    if (ids.length === 1) await new Promise((r) => { release = r; });
    await route.fulfill({ status: 200, headers: { 'access-control-allow-origin': '*' }, contentType: 'application/json',
      body: JSON.stringify({ broadcast_id: 'b-slow-12', timestamp: new Date().toISOString(), recipients_estimated: 5, status: 'QUEUED' }) });
  });
  await page.goto('/');
  let dialog = await order(page, 'Lệnh D');
  await expect.poll(() => ids.length).toBe(1);
  await dialog.getByRole('button').first().click();
  await expect(dialog).toHaveCount(0);
  const answered = page.waitForResponse((r) => r.url().endsWith('/core/notifications/broadcast') && r.request().method() === 'POST');
  release();
  await answered;

  for (let i = 0; i < 2; i++) {
    dialog = await order(page, 'Lệnh D');
    await expect(dialog).toContainText('ĐÃ GỬI LỆNH CẢNH BÁO');
    await dialog.getByRole('button', { name: 'Hoàn Tất & Đóng' }).click();
  }
  expect(ids[1]).toBe(ids[0]); // result never seen: same order
  expect(ids[2]).not.toBe(ids[1]); // result seen: a deliberate new order
});
