import axiosClient from './axiosClient';
import { toHistoryEntry } from './broadcastHistory.js';

const ERROR_BY_STATUS = {
  400: 'Dữ liệu lệnh phát không hợp lệ.',
  401: 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.',
  403: 'Chỉ tài khoản Admin mới được phát lệnh và xem lịch sử phát lệnh.',
  404: 'Không tìm thấy khu vực giám sát này.',
  409: 'Lệnh bị từ chối: trùng mã đã xử lý, hoặc dự báo liên quan đã hết hạn / chưa được duyệt. Kiểm tra lịch sử rồi tải lại dự báo.'
};

const failWith = (err, fallback) => {
  throw new Error(ERROR_BY_STATUS[err.response?.status] || `${fallback} (${err.message}).`);
};

export const broadcastApi = {
  // Lịch sử lưu ở máy chủ (alert_broadcasts): mọi admin, mọi máy đều thấy như nhau.
  async getBroadcastHistory() {
    try {
      const rows = await axiosClient.get('/notifications/broadcasts');
      return rows.map(toHistoryEntry);
    } catch (err) {
      return failWith(err, 'Không tải được lịch sử phát lệnh');
    }
  },

  // Ai sẽ nhận nếu phát tới khu vực này; khi đã chọn cả mức nguy cơ và giai đoạn thì kèm đúng nội dung SMS sẽ gửi (smsText).
  async getPreview(areaId, riskLevel, incidentPhase) {
    try {
      return await axiosClient.get('/notifications/broadcast/preview', {
        params: { areaId, ...(riskLevel && incidentPhase ? { riskLevel, incidentPhase } : {}) }
      });
    } catch (err) {
      return failWith(err, 'Không xem trước được người nhận');
    }
  },

  // Khu vực giám sát thật: backend chọn người nhận theo thuê bao của area_id.
  async getAreas() {
    const list = await axiosClient.get('/monitoring-areas');
    return list.filter(a => a.is_active).map(a => ({ id: a.area_id, name: a.name }));
  },

  // POST /notifications/broadcast (admin-only). Backend gửi FCM và SMS.
  // requestId là idempotency key: gửi lại cùng mã sẽ bị backend chặn trùng (409), không phát hai lần.
  async sendBroadcast({ requestId, areaId, areaName, runId, message, riskLevel, incidentPhase, issuedBy }) {
    let res;
    try {
      res = await axiosClient.post('/core/notifications/broadcast', {
        eventId: requestId,
        riskLevel,
        incidentPhase,
        message,
        areaId,
        runId
      });
    } catch (err) {
      const status = err.response?.status;
      if (!status || status >= 500) {
        // Máy chủ có thể vẫn đang gửi: không được nói là chưa phát (Story 4.46).
        throw new Error(`Chưa rõ lệnh đã được phát hay chưa (${err.message}). Hãy xem "Lịch sử lệnh" trước khi gửi lại.`);
      }
      throw new Error(ERROR_BY_STATUS[status] || `Không gửi được lệnh (${err.message}). Chưa có tin nào được phát.`);
    }

    if (res.status === 'NO_RECIPIENTS') {
      throw new Error('Chưa có thuê bao nào đăng ký nhận cảnh báo ở khu vực này. Không có tin nào được gửi.');
    }

    const entry = toHistoryEntry({
      broadcastId: res.broadcast_id,
      sentAt: res.timestamp,
      areaId,
      areaName,
      runId,
      recipients: res.recipients_estimated,
      sent: res.sent,
      failed: res.failed,
      smsRecipients: res.sms_recipients,
      smsSent: res.sms_sent,
      status: 'active',
      message,
      senderName: issuedBy,
      severity: riskLevel
    });

    // push all failed, no SMS went out and nobody follows the area in the web/app inbox either
    if (res.status === 'FAILED' && !(res.sms_sent > 0) && !(res.app_subscribers > 0)) {
      // Không thiết bị nào nhận được: backend đã dùng mã chống trùng này, nên gửi lại phải dùng mã mới.
      throw Object.assign(
        new Error(`Gửi thất bại toàn bộ: ${res.recipients_estimated} thiết bị, ${res.sms_recipients || 0} SMS (${res.first_error || res.sms_first_error || 'không rõ lý do'}).`),
        { retryWithNewKey: true });
    }
    return { broadcastId: entry.id, data: entry, sent: res.sent, failed: res.failed, total: res.recipients_estimated, status: res.status,
      appSubscribers: res.app_subscribers || 0, smsRecipients: res.sms_recipients || 0, smsSent: res.sms_sent || 0, smsFailed: res.sms_failed || 0, smsError: res.sms_first_error || null };
  },

  // GET /notifications/broadcast/{id}/deliveries - Chi tiết từng người nhận và trạng thái chuyển phát
  async getDeliveries(broadcastId) {
    try {
      return await axiosClient.get(`/notifications/broadcast/${broadcastId}/deliveries`);
    } catch (err) {
      return failWith(err, 'Không tải được danh sách người nhận');
    }
  },

  // POST /notifications/broadcast/{id}/revoke - Thu hồi lệnh khẩn cấp đã phát
  async revokeBroadcast(broadcastId) {
    try {
      await axiosClient.post(`/notifications/broadcast/${broadcastId}/revoke`);
    } catch (err) {
      return failWith(err, 'Không thể thu hồi lệnh cảnh báo');
    }
  }
};

export default broadcastApi;
