package vn.terrawatch.core.config;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import vn.terrawatch.core.client.EsmsSender;
import vn.terrawatch.core.client.SmsGateSender;
import vn.terrawatch.core.client.SmsSender;
import vn.terrawatch.core.client.TwilioSmsSender;

@Configuration
public class SmsConfig {
    private static final Logger log = LoggerFactory.getLogger(SmsConfig.class);

    @Bean
    public SmsSender smsSender(@Value("${sms.provider:}") String provider,
                               @Value("${twilio.account-sid:}") String twilioSid,
                               @Value("${twilio.auth-token:}") String twilioToken,
                               @Value("${twilio.from-number:}") String twilioFrom,
                               @Value("${esms.api-key:}") String esmsApiKey,
                               @Value("${esms.secret-key:}") String esmsSecretKey,
                               @Value("${esms.brandname:}") String esmsBrandname,
                               @Value("${esms.sandbox:1}") String esmsSandbox,
                               @Value("${smsgate.username:}") String smsgateUser,
                               @Value("${smsgate.password:}") String smsgatePassword,
                               ObjectMapper json) {
        String prov = provider == null ? "" : provider.trim().toLowerCase();

        // 0. Android phone as gateway (SMS Gateway for Android, cloud): its own SIM sends, text untouched (Story 4.42)
        if ("smsgate".equals(prov) && !smsgateUser.isBlank() && !smsgatePassword.isBlank()) {
            log.info("SMS enabled via SMS Gateway for Android (phone SIM, cloud user {})", smsgateUser);
            return new SmsGateSender(smsgateUser, smsgatePassword, json);
        }

        // 1. eSMS.vn Gateway (Domestic VN SMS)
        if ("esms".equals(prov) || (prov.isBlank() && !esmsApiKey.isBlank())) {
            if (!esmsApiKey.isBlank() && !esmsSecretKey.isBlank()) {
                String s = esmsSandbox.trim(); // live only on an explicit 0/false: empty or a typo stays sandbox
                boolean sandbox = !("0".equals(s) || "false".equalsIgnoreCase(s));
                log.info("SMS enabled via eSMS (brandname: {}, sandbox: {})", esmsBrandname.isBlank() ? "none, fixed number" : esmsBrandname, sandbox);
                return new EsmsSender(esmsApiKey, esmsSecretKey, esmsBrandname, sandbox, json);
            }
        }

        // 2. Twilio Gateway (International SMS)
        if ("twilio".equals(prov) || (prov.isBlank() && !twilioSid.isBlank())) {
            if (!twilioSid.isBlank() && !twilioToken.isBlank() && !twilioFrom.isBlank()) {
                log.info("SMS enabled via Twilio (from {})", twilioFrom);
                return new TwilioSmsSender(twilioSid, twilioToken, twilioFrom, json);
            }
        }

        // 3. Fallback mock lambda (AC7)
        log.warn("SMS not configured; broadcasts store but no SMS sent");
        return (phone, body) -> SmsSender.Result.failed("SMS not configured");
    }
}
