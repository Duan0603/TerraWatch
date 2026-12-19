package vn.terrawatch.core.client;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Domestic Vietnamese SMS gateway via eSMS.vn REST API.
 * Uses JDK HttpClient + Jackson ObjectMapper (ponytail: zero external SDK).
 */
public class EsmsSender implements SmsSender {
    private static final Duration TIMEOUT = Duration.ofSeconds(10);
    private static final URI ENDPOINT = URI.create("https://rest.esms.vn/MainService.svc/json/SendMultipleMessage_V4_post_json/");

    private final String apiKey;
    private final String secretKey;
    private final String brandname;
    private final boolean sandbox;
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(TIMEOUT).build();
    private final ObjectMapper json;

    public EsmsSender(String apiKey, String secretKey, String brandname, boolean sandbox, ObjectMapper json) {
        this.apiKey = apiKey;
        this.secretKey = secretKey;
        this.brandname = brandname;
        this.sandbox = sandbox;
        this.json = json;
    }

    @Override
    public Result send(String phoneNumber, String body) {
        if (apiKey == null || apiKey.isBlank() || secretKey == null || secretKey.isBlank()) return Result.failed("eSMS credentials missing");
        String phone = normalizeLocal(phoneNumber);
        if (phone.isEmpty()) return Result.failed("eSMS: phone number is blank");
        // The alert text goes out as written: a brandname whose carrier template would disguise it is rejected by eSMS, not rewritten.
        return doSend(phone, body);
    }

    private Result doSend(String phone, String content) {
        try {
            String payload = json.writeValueAsString(request(apiKey, secretKey, brandname, sandbox, phone, content));

            HttpRequest req = HttpRequest.newBuilder(ENDPOINT).timeout(TIMEOUT)
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(payload))
                    .build();

            HttpResponse<String> resp = http.send(req, HttpResponse.BodyHandlers.ofString());
            if (resp.statusCode() == 429 || resp.statusCode() == 503) return Result.retry("eSMS HTTP " + resp.statusCode());
            JsonNode node = json.readTree(resp.body());
            String code = node.path("CodeResult").asText();
            if ("100".equals(code)) {
                if (sandbox) return Result.failed("eSMS chế độ thử (sandbox): không gửi tin thật");
                return Result.sent(node.path("SMSID").asText());
            }
            String err = node.path("ErrorMessage").asText();
            if (code.isBlank()) return Result.failed("eSMS reply has no CodeResult" + (err.isBlank() ? "" : ": " + err));
            return Result.failed("eSMS " + code + (err.isBlank() ? "" : ": " + err));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return Result.failed("SMS request interrupted");
        } catch (Exception e) {
            return Result.unreachable("eSMS unreachable: " + e.getMessage(), e);
        }
    }

    /** No brandname = eSMS fixed number (SmsType 8): free text, needs no registered brandname; otherwise brandname customer care (SmsType 2). */
    static boolean fixedNumber(String brandname) {
        return brandname == null || brandname.isBlank();
    }

    static Map<String, String> request(String apiKey, String secretKey, String brandname, boolean sandbox, String phone, String content) {
        Map<String, String> m = new LinkedHashMap<>();
        m.put("ApiKey", apiKey);
        m.put("SecretKey", secretKey);
        m.put("Phone", phone);
        m.put("Content", content);
        m.put("SmsType", fixedNumber(brandname) ? "8" : "2");
        if (!fixedNumber(brandname)) m.put("Brandname", brandname);
        m.put("IsUnicode", "0");
        m.put("Sandbox", sandbox ? "1" : "0");
        return m;
    }

    /** Vietnamese local phone format 0xxx (eSMS expects standard local VN format). */
    public static String normalizeLocal(String phone) {
        if (phone == null || phone.isBlank()) return "";
        String p = phone.strip().replaceAll("[^0-9]", "");
        if (p.startsWith("84") && p.length() > 9) return "0" + p.substring(2);
        if (!p.startsWith("0")) return "0" + p;
        return p;
    }
}
