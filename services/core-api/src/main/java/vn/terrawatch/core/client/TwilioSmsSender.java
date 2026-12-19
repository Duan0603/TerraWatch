package vn.terrawatch.core.client;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.time.Duration;
import java.util.Base64;

/**
 * Twilio SMS via JDK HttpClient + Basic Auth. No Twilio SDK needed.
 * Also hosts phone normalizer and GSM-7 SMS templates (ponytail: no separate classes).
 */
public class TwilioSmsSender implements SmsSender {
    private static final Duration TIMEOUT = Duration.ofSeconds(10);

    private final String accountSid;
    private final String fromNumber;
    private final String authHeader;
    private final URI endpoint;
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(TIMEOUT).build();
    private final ObjectMapper json;

    public TwilioSmsSender(String accountSid, String authToken, String fromNumber, ObjectMapper json) {
        this.accountSid = accountSid;
        this.fromNumber = fromNumber;
        this.authHeader = "Basic " + Base64.getEncoder().encodeToString(
                (accountSid + ":" + authToken).getBytes(StandardCharsets.UTF_8));
        this.endpoint = URI.create("https://api.twilio.com/2010-04-01/Accounts/" + accountSid + "/Messages.json");
        this.json = json;
    }

    @Override
    public Result send(String phoneNumber, String body) {
        try {
            String form = "To=" + enc(normalizeE164(phoneNumber))
                    + "&From=" + enc(fromNumber)
                    + "&Body=" + enc(body);
            HttpRequest req = HttpRequest.newBuilder(endpoint).timeout(TIMEOUT)
                    .header("Authorization", authHeader)
                    .header("Content-Type", "application/x-www-form-urlencoded")
                    .POST(HttpRequest.BodyPublishers.ofString(form))
                    .build();
            HttpResponse<String> resp = http.send(req, HttpResponse.BodyHandlers.ofString());
            JsonNode node;
            try {
                node = json.readTree(resp.body());
            } catch (Exception notJson) {
                node = json.missingNode(); // keep the HTTP status in the error below
            }
            if (resp.statusCode() == 201) {
                String sid = node.path("sid").asText();
                return sid.isBlank() ? Result.failed("Twilio 201 without a message sid") : Result.sent(sid);
            }
            String error = "Twilio " + resp.statusCode() + ": " + node.path("message").asText(resp.body());
            return resp.statusCode() == 429 || resp.statusCode() == 503 ? Result.retry(error) : Result.failed(error);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return Result.failed("SMS request interrupted");
        } catch (Exception e) {
            return Result.unreachable("SMS unreachable: " + e.getMessage(), e);
        }
    }

    // ─── Phone normalizer ───────────────────────────────────────────────

    /** Vietnamese 0xxx → +84xxx, 84xxx → +84xxx, already +xxx → passthrough. */
    public static String normalizeE164(String phone) {
        if (phone == null || phone.isBlank()) return phone;
        String p = phone.strip().replaceAll("[^0-9+]", "");
        if (p.startsWith("+")) return p;
        if (p.startsWith("0")) return "+84" + p.substring(1);
        return "+" + p;
    }

    // ─── GSM-7 Vietnamese diacritics stripper ───────────────────────────

    /** Strip combining marks (NFD) + đ/Đ special case → GSM-7 safe ASCII. */
    public static String stripDiacritics(String s) {
        if (s == null) return "";
        return Normalizer.normalize(s, Normalizer.Form.NFD)
                .replaceAll("\\p{M}", "")
                .replace('đ', 'd').replace('Đ', 'D');
    }

    // ─── Phase-specific SMS templates (≤160 chars GSM-7) ────────────────

    /** Build SMS body for the given incident phase. Already stripped of diacritics. Evacuation is only ordered at high or extreme risk (Story 4.46). */
    public static String smsBody(String phase, String areaName, String riskLevel, String hotline) {
        String area = stripDiacritics(areaName);
        String risk = switch (riskLevel) {
            case "low" -> "THAP";
            case "medium" -> "TRUNG BINH";
            case "high" -> "CAO";
            case "extreme" -> "RAT CAO";
            default -> throw new IllegalArgumentException("Unknown risk level: " + riskLevel);
        };
        String hl = hotline == null || hotline.isBlank() ? "112" : hotline;
        String text = template(phase, area, risk, hl);
        if (text.length() > 160) { // shorten the area, never the hotline (Story 4.45)
            text = template(phase, area.substring(0, Math.max(0, area.length() - (text.length() - 160))).strip(), risk, hl);
        }
        // shortcut: only an absurd SMS_HOTLINE (> ~60 chars) still overflows here; validate it at startup if that ever happens
        return text.length() <= 160 ? text : text.substring(0, 160);
    }

    private static String template(String phase, String area, String risk, String hl) {
        boolean evacuate = risk.endsWith("CAO");
        return switch (phase) {
            case "pre_incident" ->
                "[TERRAWATCH-CANH BAO SOM] Nguy co sat lo muc " + risk + " tai " + area + " trong 24h toi. "
                    + (evacuate ? "Chu dong so tan" : "Theo doi va chuan bi san") + ". Hotline: " + hl;
            case "during_incident" -> evacuate
                ? "[TERRAWATCH-KHAN CAP] SO TAN NGAY! Nguy co sat lo muc " + risk + " tai " + area + ". Di chuyen den noi cao/diem tap trung. Cuu ho: " + hl + "!"
                : "[TERRAWATCH-CANH BAO] Nguy co sat lo muc " + risk + " tai " + area + ". Tranh suon doc, khe suoi, nghe chi dan dia phuong. Cuu ho: " + hl;
            case "post_incident" -> // never "safe": no data proves that an area is safe
                "[TERRAWATCH-THONG BAO] Giai doan khan cap tai " + area + " da qua. Van tranh suon doc, duong sat lo. Ho tro: " + hl;
            default -> throw new IllegalArgumentException("Unknown incident phase: " + phase);
        };
    }

    private static String enc(String v) {
        return URLEncoder.encode(v, StandardCharsets.UTF_8);
    }
}

