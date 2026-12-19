import React, { useState, useEffect } from 'react';
import { broadcastReach, sendResultText } from '../utils/broadcastReach';
import { 
  AlertOctagon, 
  Send, 
  X, 
  Smartphone, 
  MessageSquare, 
  Radio, 
  Users, 
  Clock, 
  CheckCircle2, 
  ShieldAlert, 
  ArrowRight,
  RefreshCw,
  Info
} from 'lucide-react';
import broadcastApi from '../api/broadcastApi';
import { RISK_LABELS } from './EventCard';
import { fmtVN } from '../utils/time';

const TEMPLATES = [
  {
    id: 'evacuation',
    title: '🚨 Di Dời & Sơ Tán Khẩn Cấp',
    text: '[KHẨN CẤP] Nguy cơ sạt lở đất cao tại {location}. Đề nghị người dân sơ tán ngay người già, trẻ nhỏ đến nơi an toàn.'
  },
  {
    id: 'advisory',
    title: '👁️ Theo Dõi & Phòng Tránh',
    text: '[THEO DÕI] Có nguy cơ sạt lở đất tại {location}. Tránh sườn dốc, khe suối và theo dõi chỉ dẫn của địa phương.'
  },
  {
    id: 'heavy_rain',
    title: '🌧️ Mưa Lũ & Nguy Cơ Lũ Bùn Đá',
    text: '[MƯA LŨ] Mưa lớn tại {location}, nguy cơ lũ quét và sạt ta-luy. Không ở lại lán trại, nương rẫy.'
  },
  {
    id: 'traffic',
    title: '⛔ Cảnh Báo Giao Thông Đèo Dốc',
    text: '[GIAO THÔNG] Đường qua {location} có điểm sạt trượt nguy hiểm. Tạm dừng qua lại đến khi có thông báo mới.'
  }
];

const PHASE_LABELS = {
  pre_incident: 'Trước sự cố (cảnh báo sớm)',
  during_incident: 'Đang xảy ra (khẩn cấp)',
  post_incident: 'Sau sự cố (thông báo)'
};

// Mã chống trùng theo nội dung lệnh, giữ cả khi đóng form: gửi lại đúng lệnh chưa rõ kết quả thì máy chủ chặn trùng.
// shortcut: mất khi tải lại trang, khi đó xem lịch sử trước khi gửi lại.
const orderIds = new Map();

/**
 * @typedef {Object} BroadcastModalProps
 * @property {boolean} isOpen - Trạng thái hiển thị modal phát tán
 * @property {function} onClose - Callback đóng modal
 * @property {Object|null} [event] - Sự cố trọng tâm cần phát thông báo
 * @property {Object[]} [allEvents] - Danh sách tất cả sự cố hiện hành
 * @property {function} [onBroadcastSuccess] - Callback khi phát lệnh thành công
 */

/**
 * Component BroadcastModal - Cửa sổ điều hành phát lệnh khẩn cấp qua đa kênh (SMS, FCM, Loa còi)
 * @param {BroadcastModalProps} props
 */
export default function BroadcastModal({ 
  isOpen, 
  onClose, 
  event, 
  allEvents = [], 
  onBroadcastSuccess 
}) {
  if (!isOpen) return null;

  // Căn cứ phát lệnh: chỉ dự báo cán bộ đã duyệt, còn hiệu lực và có dữ liệu (backend kiểm tra lại, sai thì 409).
  const approved = allEvents.filter(e => e.status === 'approved' && !e.expired && e.risk !== 'unavailable');
  const [basisId, setBasisId] = useState(() => (event && approved.some(e => e.id === event.id) ? event.id : ''));
  const basis = approved.find(e => e.id === basisId) || null;

  // Trọng tâm khu vực phát lệnh
  const activeEvent = basis || event;
  const locationName = activeEvent ? activeEvent.location : 'Vùng Tây Bắc (Yên Bái - Lào Cai)';

  // Form states
  // Khu vực phát lệnh lấy từ backend (người nhận = thuê bao đăng ký khu vực đó). 
  const [areas, setAreas] = useState([]);
  const [areaId, setAreaId] = useState('');
  const [areasError, setAreasError] = useState(null);
  const area = areas.find(a => String(a.id) === String(areaId));
  // Không chọn sẵn giai đoạn; mức nguy cơ chỉ điền sẵn từ dự báo đã duyệt (Story 4.46).
  const [incidentPhase, setIncidentPhase] = useState('');
  const [riskLevel, setRiskLevel] = useState(basis?.risk || '');
  const [selectedTemplate, setSelectedTemplate] = useState('evacuation');
  const [message, setMessage] = useState(() => {
    return TEMPLATES[0].text.replace('{location}', locationName);
  });

  // Step state: 1 = Soạn thảo & Xem trước, 2 = Xác nhận an toàn 2 bước, 3 = Đang lưu lệnh, 4 = Kết quả
  const [step, setStep] = useState(1);
  const [confirmInput, setConfirmInput] = useState('');
  const [sendError, setSendError] = useState(null);
  const [sendResult, setSendResult] = useState(null);
  const [preview, setPreview] = useState(null);
  const [previewError, setPreviewError] = useState(null);

  useEffect(() => {
    setPreview(null);
    setPreviewError(null);
    if (!areaId) return;
    let stale = false;
    broadcastApi.getPreview(areaId, riskLevel, incidentPhase)
      .then((p) => { if (!stale) setPreview(p); })
      .catch((err) => { if (!stale) setPreviewError(err.message); });
    return () => { stale = true; };
  }, [areaId, riskLevel, incidentPhase]);

  // Cập nhật nội dung khi thay đổi template hoặc sự cố
  const handleSelectTemplate = (tplId, location = locationName) => {
    setSelectedTemplate(tplId);
    const tpl = TEMPLATES.find(t => t.id === tplId);
    if (tpl) {
      setMessage(tpl.text.replace('{location}', location));
    }
  };

  // Chỉ bỏ mã khi admin đã thấy kết quả: đóng form lúc đang gửi rồi phát lại vẫn bị máy chủ chặn trùng.
  useEffect(() => { if (sendResult) orderIds.delete(sendResult.orderKey); }, [sendResult]);

  // Máy chủ gửi ở nền: đọc lại kết quả mỗi 2 giây đến khi mọi tin có kết quả (Story 4.48).
  useEffect(() => {
    if (!sendResult?.pending) return;
    let stale = false;
    const timer = setTimeout(async () => {
      const now = await broadcastApi.getBroadcastResult(sendResult.id).catch(() => ({})); // lỗi mạng: giữ số cũ, lần sau đọc lại
      if (!stale) setSendResult({ ...sendResult, ...now });
    }, 2000);
    return () => { stale = true; clearTimeout(timer); };
  }, [sendResult]);

  // Câu "sơ tán ngay" chỉ nạp sẵn khi đang xảy ra ở mức cao trở lên; tin admin đã sửa hoặc mẫu khác thì giữ nguyên.
  useEffect(() => {
    const urgent = incidentPhase === 'during_incident' && ['high', 'extreme'].includes(riskLevel);
    const [from, to] = urgent ? ['advisory', 'evacuation'] : ['evacuation', 'advisory'];
    if (message === TEMPLATES.find(t => t.id === from).text.replace('{location}', locationName)) handleSelectTemplate(to);
  }, [riskLevel, incidentPhase, basisId]);

  // Chọn ô đã duyệt: điền sẵn vùng chứa ô và nạp lại mẫu tin theo tên ô (admin vẫn sửa được).
  const handleSelectBasis = (id) => {
    setBasisId(id);
    const next = approved.find(e => e.id === id);
    if (!next) return;
    setRiskLevel(next.risk);
    if (areas.some(a => a.id === next.unit?.areaId)) setAreaId(String(next.unit.areaId));
    handleSelectTemplate(selectedTemplate, next.location);
  };

  useEffect(() => {
    broadcastApi.getAreas()
      .then((list) => {
        setAreas(list);
        // Điền sẵn khu vực của dự báo đang chọn (nếu có); admin vẫn đổi được.
        const preset = activeEvent?.unit?.areaId;
        if (preset != null && list.some(a => a.id === preset)) setAreaId(String(preset));
      })
      .catch(() => setAreasError('Không tải được danh sách khu vực. Không thể phát lệnh lúc này.'));
  }, []);

  // Giới hạn 160 ký tự của tin cảnh báo (FR4)
  const charCount = message.length;
  const isOverLimit = charCount > 160;
  const reach = broadcastReach(preview);
  const canConfirm = confirmInput.trim().toUpperCase() === 'XAC NHAN' && !!reach?.canSend && !!preview?.smsText;
  const smsBox = preview?.smsText && (
    <div style={{ background: 'rgba(2, 132, 199, 0.12)', border: '1px solid rgba(56, 189, 248, 0.35)', borderRadius: 8, padding: '10px 14px', marginBottom: 18, textAlign: 'left' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, fontWeight: 700, color: '#38bdf8', marginBottom: 6 }}>
        <span>{preview.smsSubscribers > 0 ? 'TIN SMS NGƯỜI DÂN SẼ NHẬN (ĐÚNG NGUYÊN VĂN)' : 'KHU VỰC NÀY CHƯA CÓ AI ĐĂNG KÝ SMS, TIN DƯỚI ĐÂY KHÔNG ĐƯỢC GỬI'}</span>
        <span>{preview.smsText.length}/160 ký tự</span>
      </div>
      <div data-testid="sms-text" style={{ fontSize: 12, color: '#e2e8f0', fontFamily: 'monospace' }}>{preview.smsText}</div>
    </div>
  );

  // Thực hiện phát lệnh
  const handleExecuteBroadcast = async () => {
    const order = { areaId: area.id, runId: basis ? basis.id : null, riskLevel, incidentPhase, message };
    const orderKey = JSON.stringify(order);
    try {
      setSendError(null);
      setStep(3);

      if (!orderIds.has(orderKey)) orderIds.set(orderKey, crypto.randomUUID());
      const result = await broadcastApi.sendBroadcast({
        ...order,
        requestId: orderIds.get(orderKey)
      });
      setSendResult({ ...result, orderKey });
      setStep(4);

      if (onBroadcastSuccess) {
        onBroadcastSuccess(result);
      }
    } catch (err) {
      setSendError(`Lỗi khi phát lệnh cảnh báo: ${err.message}`);
      setStep(2);
    }
  };

  // Đang gửi hoặc kết quả không trọn vẹn thì không hiện dấu tích xanh
  const problem = !sendResult ? null
    : sendResult.pending ? 'ĐANG GỬI CẢNH BÁO...'
    : sendResult.failed + sendResult.smsFailed === 0 ? null
    : sendResult.sent + sendResult.smsSent > 0 ? 'CHỈ GỬI ĐƯỢC MỘT PHẦN'
    : sendResult.appSubscribers > 0 ? 'PUSH VÀ SMS ĐỀU LỖI, LỆNH CHỈ HIỆN TRÊN WEB / APP' : 'GỬI THẤT BẠI TOÀN BỘ';

  const handleResetModal = () => {
    setStep(1);
    setSendError(null);
    setConfirmInput('');
    setSendResult(null);
    onClose();
  };

  return (
    <div style={{
      position: 'fixed',
      top: 0,
      left: 0,
      right: 0,
      bottom: 0,
      background: 'rgba(5, 8, 16, 0.88)',
      backdropFilter: 'blur(16px)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      zIndex: 1000,
      padding: 20
    }}>
      <div 
        role="dialog"
        aria-modal="true"
        aria-labelledby="broadcast-modal-heading"
        style={{
        maxWidth: 720,
        width: '100%',
        background: 'rgba(13, 19, 34, 0.98)',
        border: '1px solid rgba(239, 68, 68, 0.4)',
        borderRadius: 16,
        boxShadow: '0 25px 70px rgba(0, 0, 0, 0.85), 0 0 35px rgba(239, 68, 68, 0.2)',
        color: '#f8fafc',
        overflow: 'hidden',
        display: 'flex',
        flexDirection: 'column',
        maxHeight: '92vh'
      }}>
        {/* Modal Header */}
        <div style={{
          padding: '18px 24px',
          background: 'linear-gradient(90deg, rgba(239, 68, 68, 0.15) 0%, rgba(13, 19, 34, 0) 100%)',
          borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div style={{
              background: '#dc2626',
              padding: 8,
              borderRadius: 10,
              display: 'flex',
              boxShadow: '0 0 15px rgba(220, 38, 38, 0.6)'
            }}>
              <AlertOctagon size={24} color="#fff" />
            </div>
            <div>
              <div style={{ fontSize: 16, fontWeight: 800, letterSpacing: '0.03em', color: '#fff', display: 'flex', alignItems: 'center', gap: 8 }}>
                PHÁT LỆNH CẢNH BÁO THIÊN TAI KHẨN CẤP
                <span style={{
                  fontSize: 10,
                  background: 'rgba(239, 68, 68, 0.25)',
                  color: '#f87171',
                  padding: '2px 8px',
                  borderRadius: 4,
                  border: '1px solid rgba(239, 68, 68, 0.4)',
                  fontWeight: 700
                }}>
                  ADMIN EXCLUSIVE
                </span>
              </div>
              <div style={{ fontSize: 11, color: '#94a3b8', marginTop: 2 }}>
                Khu vực trọng điểm: <strong style={{ color: '#38bdf8' }}>{locationName}</strong>
              </div>
            </div>
          </div>

          <button
            onClick={handleResetModal}
            style={{
              background: 'rgba(255, 255, 255, 0.05)',
              border: '1px solid rgba(255, 255, 255, 0.1)',
              color: '#94a3b8',
              padding: 6,
              borderRadius: 8,
              cursor: 'pointer',
              display: 'flex'
            }}
          >
            <X size={18} />
          </button>
        </div>

        {/* Modal Body */}
        <div style={{ padding: '20px 24px', overflowY: 'auto', flex: 1 }}>
          {/* STEP 1: SOẠN THẢO VÀ CẤU HÌNH PHÁT SÓNG */}
          {step === 1 && (
            <div>
              {/* Căn cứ: ô cán bộ đã duyệt (không bắt buộc: lệnh thủ công khi chưa có dự báo vẫn được, và vẫn ghi nhật ký) */}
              <div style={{ marginBottom: 18 }}>
                <label htmlFor="broadcast-basis" style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 700, color: '#cbd5e1', marginBottom: 8 }}>
                  <CheckCircle2 size={14} color="#4ade80" /> CĂN CỨ PHÁT LỆNH: Ô ĐÃ ĐƯỢC CÁN BỘ DUYỆT
                </label>
                <select
                  id="broadcast-basis"
                  value={basisId}
                  onChange={(e) => handleSelectBasis(e.target.value)}
                  style={{ width: '100%', background: 'rgba(6, 9, 17, 0.95)', color: '#fff', border: '1px solid rgba(74, 222, 128, 0.4)', borderRadius: 8, padding: '10px 12px', fontSize: 13 }}
                >
                  <option value="">-- Không gắn dự báo (phát lệnh thủ công) --</option>
                  {approved.map(e => (
                    <option key={e.id} value={e.id}>
                      {e.location} · {RISK_LABELS[e.risk] || e.risk} · hiệu lực đến {fmtVN(e.validUntil)}
                    </option>
                  ))}
                </select>
                <div style={{ fontSize: 11, color: '#64748b', marginTop: 6 }}>
                  {approved.length === 0
                    ? 'Chưa có ô nào được duyệt và còn hiệu lực.'
                    : basis
                      ? 'Lệnh sẽ lưu dự báo này làm căn cứ và có hiệu lực theo dự báo. Chọn ô sẽ điền sẵn vùng chứa ô và nội dung tin.'
                      : `${approved.length} ô đã duyệt còn hiệu lực. Không gắn dự báo thì lệnh vẫn được ghi nhật ký nhưng không có căn cứ đính kèm.`}
                </div>
              </div>

              {/* 1. Khu vực phát lệnh (người nhận = thuê bao đăng ký khu vực này) */}
              <div style={{ marginBottom: 18 }}>
                <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 700, color: '#cbd5e1', marginBottom: 8 }}>
                  <Radio size={14} color="#38bdf8" /> 1. KHU VỰC PHÁT CẢNH BÁO:
                </label>
                <select
                  aria-label="Khu vực phát cảnh báo"
                  value={areaId}
                  onChange={(e) => setAreaId(e.target.value)}
                  style={{ width: '100%', background: 'rgba(6, 9, 17, 0.95)', color: '#fff', border: '1px solid rgba(255, 255, 255, 0.15)', borderRadius: 8, padding: '10px 12px', fontSize: 13 }}
                >
                  <option value="">-- Chọn khu vực giám sát --</option>
                  {areas.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
                </select>
                {areasError && <div style={{ fontSize: 11, color: '#f87171', marginTop: 6 }}>{areasError}</div>}
              </div>

              {/* 2. Giai đoạn và mức nguy cơ: quyết định câu chữ của tin SMS */}
              <div style={{ display: 'flex', gap: 12, marginBottom: 18 }}>
                <label style={{ flex: 1, fontSize: 12, fontWeight: 700, color: '#cbd5e1' }}>
                  2. GIAI ĐOẠN:
                  <select aria-label="Giai đoạn" required value={incidentPhase} onChange={(e) => setIncidentPhase(e.target.value)}
                    style={{ width: '100%', background: 'rgba(6, 9, 17, 0.95)', color: '#fff', border: '1px solid rgba(255, 255, 255, 0.15)', borderRadius: 8, padding: '10px 12px', fontSize: 13, marginTop: 8 }}>
                    <option value="">-- Chọn giai đoạn --</option>
                    {Object.entries(PHASE_LABELS).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
                  </select>
                </label>
                <label style={{ flex: 1, fontSize: 12, fontWeight: 700, color: '#cbd5e1' }}>
                  MỨC NGUY CƠ:
                  <select aria-label="Mức nguy cơ" required value={riskLevel} onChange={(e) => setRiskLevel(e.target.value)}
                    style={{ width: '100%', background: 'rgba(6, 9, 17, 0.95)', color: '#fff', border: '1px solid rgba(255, 255, 255, 0.15)', borderRadius: 8, padding: '10px 12px', fontSize: 13, marginTop: 8 }}>
                    <option value="">-- Chọn mức nguy cơ --</option>
                    {['low', 'medium', 'high', 'extreme'].map(r => <option key={r} value={r}>{RISK_LABELS[r]}</option>)}
                  </select>
                </label>
              </div>

              {/* 3. Kênh phát: FCM và SMS theo đăng ký của người dân */}
              <div style={{ marginBottom: 18 }}>
                <div style={{ fontSize: 11, fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase', marginBottom: 8 }}>
                  3. Kênh phát sóng:
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12, color: '#cbd5e1' }}>
                  <Smartphone size={15} color="#fb923c" />
                  <span>Thông báo đẩy <strong>FCM App Push</strong> tới người dân đã đăng ký khu vực</span>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 11, color: '#64748b', marginTop: 6 }}>
                  <MessageSquare size={14} />
                  <span>Tin nhắn <strong>SMS</strong> tới người dân bật nhận SMS cho khu vực (không cần cài app; cước khoảng 450 đ/tin).</span>
                </div>
              </div>

              {/* 4. Mẫu Tin Nhắn Tình Huống Khẩn Cấp */}
              <div style={{ marginBottom: 14 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                  <label style={{ fontSize: 12, fontWeight: 700, color: '#cbd5e1' }}>
                    4. MẪU SOẠN SẴN (TEMPLATES TÌNH HUỐNG):
                  </label>
                  <span style={{ fontSize: 10, color: '#64748b' }}>Bấm để nạp nhanh nội dung</span>
                </div>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  {TEMPLATES.map(tpl => (
                    <button
                      key={tpl.id}
                      type="button"
                      onClick={() => handleSelectTemplate(tpl.id)}
                      style={{
                        background: selectedTemplate === tpl.id ? 'rgba(239, 68, 68, 0.2)' : 'rgba(255, 255, 255, 0.04)',
                        border: `1px solid ${selectedTemplate === tpl.id ? '#ef4444' : 'rgba(255, 255, 255, 0.1)'}`,
                        color: selectedTemplate === tpl.id ? '#f87171' : '#cbd5e1',
                        padding: '6px 12px',
                        borderRadius: 6,
                        fontSize: 11,
                        fontWeight: 600,
                        cursor: 'pointer'
                      }}
                    >
                      {tpl.title}
                    </button>
                  ))}
                </div>
              </div>

              {/* 5. Nội dung thông báo app/web; tin SMS là mẫu riêng do máy chủ soạn, hiện ngay bên dưới */}
              <div style={{ marginBottom: 18 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                  <label style={{ fontSize: 12, fontWeight: 700, color: '#cbd5e1' }}>
                    5. NỘI DUNG THÔNG BÁO TRÊN APP / WEB:
                  </label>
                  <span style={{
                    fontSize: 11,
                    fontWeight: 600,
                    color: isOverLimit ? '#fb923c' : '#38bdf8'
                  }}>
                    {charCount}/160 ký tự {isOverLimit && '⚠️'}
                  </span>
                </div>

                <textarea
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  rows={4}
                  style={{
                    width: '100%',
                    background: 'rgba(6, 9, 17, 0.95)',
                    border: '1px solid rgba(255, 255, 255, 0.15)',
                    borderRadius: 8,
                    padding: '12px 14px',
                    color: '#fff',
                    fontSize: 13,
                    fontFamily: 'inherit',
                    lineHeight: 1.5,
                    resize: 'vertical',
                    outline: 'none',
                    boxShadow: 'inset 0 2px 4px rgba(0, 0, 0, 0.5)'
                  }}
                  placeholder="Nhập nội dung cảnh báo khẩn cấp gửi tới người dân..."
                />

                {isOverLimit && (
                  <div role="alert" style={{ fontSize: 10, color: '#fb923c', marginTop: 4, display: 'flex', alignItems: 'center', gap: 4 }}>
                    <Info size={12} />
                    Nội dung vượt giới hạn 160 ký tự của tin cảnh báo. Hãy rút gọn trước khi phát.
                  </div>
                )}
                {area && (
                  <div style={{ fontSize: 11, color: previewError ? '#f87171' : '#94a3b8', marginTop: 6 }}>
                    {previewError
                      || (preview
                        ? reach.summary
                        : 'Đang đếm người nhận…')}
                  </div>
                )}
              </div>

              {smsBox}

              {/* Footer Buttons Step 1 */}
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10, paddingTop: 10, borderTop: '1px solid rgba(255, 255, 255, 0.08)' }}>
                <button
                  type="button"
                  onClick={handleResetModal}
                  style={{
                    background: 'transparent',
                    border: '1px solid rgba(255, 255, 255, 0.15)',
                    color: '#94a3b8',
                    padding: '9px 18px',
                    borderRadius: 8,
                    fontSize: 12,
                    cursor: 'pointer'
                  }}
                >
                  Hủy Bỏ
                </button>
                <button
                  type="button"
                  onClick={() => setStep(2)}
                  disabled={!message.trim() || !area || !incidentPhase || !riskLevel || isOverLimit}
                  style={{
                    background: '#dc2626',
                    color: '#fff',
                    border: 'none',
                    padding: '9px 22px',
                    borderRadius: 8,
                    fontSize: 12,
                    fontWeight: 700,
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 6,
                    boxShadow: '0 4px 15px rgba(220, 38, 38, 0.4)'
                  }}
                >
                  Tiếp Tục Xác Nhận Phát Lệnh <ArrowRight size={14} />
                </button>
              </div>
            </div>
          )}

          {/* STEP 2: XÁC NHẬN AN TOÀN 2 BƯỚC (TWO-STEP SAFETY CONFIRMATION) */}
          {step === 2 && (
            <div style={{
              background: 'rgba(239, 68, 68, 0.08)',
              border: '2px solid rgba(239, 68, 68, 0.4)',
              borderRadius: 12,
              padding: 24,
              textAlign: 'center'
            }}>
              <div style={{
                width: 60,
                height: 60,
                background: 'rgba(239, 68, 68, 0.2)',
                borderRadius: '50%',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                margin: '0 auto 16px',
                border: '2px solid #ef4444'
              }}>
                <ShieldAlert size={34} color="#ef4444" />
              </div>

              {sendError && (
                <div role="alert" style={{ background: 'rgba(239, 68, 68, 0.15)', border: '1px solid rgba(239, 68, 68, 0.4)',
                  borderRadius: 8, padding: 10, color: '#fca5a5', fontSize: 13, marginBottom: 16, textAlign: 'left' }}>
                  {sendError}
                </div>
              )}

              <h3 style={{ fontSize: 18, fontWeight: 800, color: '#f87171', margin: '0 0 8px 0' }}>
                XÁC NHẬN BÁO ĐỘNG ĐỎ KHẨN CẤP
              </h3>

              <p style={{ fontSize: 13, color: '#cbd5e1', lineHeight: 1.6, maxWidth: 540, margin: '0 auto 16px' }}>
                Đồng chí đang chuẩn bị phát lệnh cảnh báo khẩn cấp tới{' '}
                <strong style={{ color: '#fff', textDecoration: 'underline' }}>
                  toàn bộ người dân đã đăng ký khu vực
                </strong>{' '}
                <strong>{area?.name}</strong> qua kênh{' '}
                <strong>[{reach?.channels.length ? reach.channels.join(' + ') : 'FCM APP PUSH + SMS'}]</strong>.
              </p>

              <p style={{ fontSize: 12, color: basis ? '#4ade80' : '#94a3b8', margin: '0 auto 16px' }}>
                {basis
                  ? `Căn cứ: dự báo đã duyệt ${basis.location} (${RISK_LABELS[basis.risk] || basis.risk}), hiệu lực đến ${fmtVN(basis.validUntil)}.`
                  : 'Căn cứ: không gắn dự báo (lệnh thủ công).'}
              </p>

              <p style={{ fontSize: 13, color: '#cbd5e1', margin: '0 auto 16px' }}>
                Giai đoạn: <strong>{PHASE_LABELS[incidentPhase]}</strong> · Mức nguy cơ: <strong>{RISK_LABELS[riskLevel]}</strong>
              </p>

              <p role="status" style={{ fontSize: 13, color: reach?.canSend ? '#fbbf24' : '#f87171', margin: '0 auto 16px', fontWeight: 700 }}>
                {previewError
                  || (!preview
                    ? 'Đang đếm người nhận…'
                    : reach.sendText)}
              </p>

              {smsBox}

              <div style={{ fontSize: 11, fontWeight: 700, color: '#94a3b8', textAlign: 'left', marginBottom: 6 }}>THÔNG BÁO TRÊN APP / WEB</div>
              <div style={{
                background: 'rgba(0, 0, 0, 0.5)',
                borderRadius: 8,
                padding: '12px 16px',
                textAlign: 'left',
                fontSize: 12,
                color: '#e2e8f0',
                borderLeft: '4px solid #ef4444',
                marginBottom: 20,
                fontFamily: 'monospace'
              }}>
                "{message}"
              </div>

              <div style={{ marginBottom: 20 }}>
                <label style={{ display: 'block', fontSize: 12, color: '#94a3b8', marginBottom: 6 }}>
                  Để tránh phát lệnh nhầm, vui lòng gõ <strong>"XAC NHAN"</strong> vào ô bên dưới:
                </label>
                <input
                  type="text"
                  value={confirmInput}
                  onChange={(e) => setConfirmInput(e.target.value)}
                  placeholder="XAC NHAN"
                  autoFocus
                  style={{
                    background: 'rgba(6, 9, 17, 0.95)',
                    border: '1px solid #ef4444',
                    borderRadius: 8,
                    padding: '10px 16px',
                    color: '#fff',
                    fontSize: 14,
                    fontWeight: 700,
                    textAlign: 'center',
                    letterSpacing: '0.1em',
                    outline: 'none',
                    width: 200
                  }}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'center', gap: 12 }}>
                <button
                  type="button"
                  onClick={() => setStep(1)}
                  style={{
                    background: 'rgba(255, 255, 255, 0.08)',
                    border: '1px solid rgba(255, 255, 255, 0.15)',
                    color: '#cbd5e1',
                    padding: '10px 20px',
                    borderRadius: 8,
                    fontSize: 12,
                    cursor: 'pointer'
                  }}
                >
                  Quay Lại Chỉnh Sửa
                </button>
                <button
                  type="button"
                  onClick={handleExecuteBroadcast}
                  disabled={!canConfirm}
                  style={{
                    background: canConfirm ? '#dc2626' : 'rgba(220, 38, 38, 0.3)',
                    color: '#fff',
                    border: 'none',
                    padding: '10px 26px',
                    borderRadius: 8,
                    fontSize: 12,
                    fontWeight: 800,
                    cursor: canConfirm ? 'pointer' : 'not-allowed',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 8,
                    boxShadow: canConfirm ? '0 0 25px rgba(220, 38, 38, 0.7)' : 'none'
                  }}
                >
                  <Send size={15} /> XÁC NHẬN PHÁT LỆNH NGAY
                </button>
              </div>
            </div>
          )}

          {/* STEP 3: ĐANG CHỜ MÁY CHỦ LƯU LỆNH */}
          {step === 3 && (
            <div style={{ padding: '40px 20px', textAlign: 'center' }}>
              <div style={{ display: 'inline-block', animation: 'spin 1.2s linear infinite', marginBottom: 16 }}>
                <RefreshCw size={36} color="#38bdf8" />
              </div>
              <h4 style={{ fontSize: 16, fontWeight: 700, color: '#fff', margin: '0 0 6px 0' }}>
                Đang lưu lệnh cảnh báo...
              </h4>
            </div>
          )}

          {/* STEP 4: KẾT QUẢ, CẬP NHẬT ĐẾN KHI GỬI XONG */}
          {step === 4 && sendResult && (
            <div style={{ padding: '24px 20px', textAlign: 'center' }}>
              <div style={{
                width: 56,
                height: 56,
                background: problem ? 'rgba(251, 191, 36, 0.2)' : 'rgba(34, 197, 94, 0.2)',
                borderRadius: '50%',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                margin: '0 auto 16px',
                border: `2px solid ${problem ? '#fbbf24' : '#22c55e'}`
              }}>
                {problem ? <Info size={32} color="#fbbf24" /> : <CheckCircle2 size={32} color="#22c55e" />}
              </div>

              <h4 style={{ fontSize: 18, fontWeight: 800, color: problem ? '#fbbf24' : '#4ade80', margin: '0 0 8px 0' }}>
                {problem || 'ĐÃ GỬI LỆNH CẢNH BÁO'}
              </h4>

              <p style={{ fontSize: 13, color: '#cbd5e1', margin: '0 0 16px 0' }}>
                Mã điều phối: <strong style={{ color: '#38bdf8', fontFamily: 'monospace' }}>BC-{sendResult.id.slice(0, 8)}</strong>
              </p>

              <div style={{
                background: 'rgba(0, 0, 0, 0.4)',
                border: '1px solid rgba(255, 255, 255, 0.08)',
                borderRadius: 8,
                padding: '12px 18px',
                display: 'inline-block',
                fontSize: 12,
                color: '#94a3b8',
                marginBottom: 20
              }}>
                {sendResultText(sendResult)}
                {sendResult.pending && <div style={{ marginTop: 6 }}>Lệnh đã được lưu. Có thể đóng cửa sổ, tin vẫn được gửi tiếp; xem kết quả trong "Lịch sử lệnh".</div>}
              </div>

              <div>
                <button
                  type="button"
                  onClick={handleResetModal}
                  style={{
                    background: '#0284c7',
                    border: 'none',
                    color: '#fff',
                    padding: '9px 24px',
                    borderRadius: 8,
                    fontSize: 12,
                    fontWeight: 700,
                    cursor: 'pointer'
                  }}
                >
                  Hoàn Tất & Đóng
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
