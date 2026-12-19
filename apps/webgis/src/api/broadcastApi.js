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

  // POST /notifications/broadcast (admin-only). Backend lưu lệnh, trả lời ngay, rồi gửi FCM và SMS ở nền.
  // requestId là idempotency key: gửi lại cùng mã sẽ bị backend chặn trùng (409), không phát hai lần.
  async sendBroadcast({ requestId, areaId, runId, message, riskLevel, incidentPhase }) {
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

    // QUEUED: máy chủ đã lưu lệnh và gửi ở nền; số gửi được / lỗi đọc bằng getBroadcastResult (Story 4.48).
    return { id: res.broadcast_id, pending: res.status === 'QUEUED', total: res.recipients_estimated, sent: 0, failed: 0,
      appSubscribers: res.app_subscribers || 0, smsRecipients: res.sms_recipients || 0, smsSent: 0, smsFailed: 0 };
  },

  // Kết quả hiện tại của một lệnh vừa phát; khi có tin lỗi và đã gửi xong thì kèm lý do của từng kênh.
  async getBroadcastResult(id) {
    const row = (await axiosClient.get('/notifications/broadcasts', { params: { limit: 20 } })).find(b => b.broadcastId === id);
    const { sent, failed, smsSent, smsFailed } = row;
    const pending = sent + failed < row.recipients || smsSent + smsFailed < row.smsRecipients; // không xét status: lệnh vừa thu hồi vẫn có thể còn tin đang gửi
    if (pending || failed + smsFailed === 0) return { pending, sent, failed, smsSent, smsFailed };
    const errors = (await this.getDeliveries(id)).filter(d => d.status === 'failed');
    const reason = (channel) => errors.find(d => d.channel === channel)?.errorMessage;
    return { pending, sent, failed, smsSent, smsFailed, pushError: reason('app_push'), smsError: reason('sms') };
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
