package tn.ehimaya.keycloak.staffcode;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.jboss.logging.Logger;
import tn.ehimaya.keycloak.otp.ApiSmsSender;

/**
 * {@code POST <api>/internal/auth/staff-code}, signed like {@code /internal/auth/otp-sms} (same secret OTP_SMS_SECRET,
 * X-Timestamp and X-Signature). Only the account's id travels: the API reads the address from Keycloak itself, so the
 * endpoint can never be used to write to an address of the caller's choosing, and it refuses a way the system
 * administrator withholds from the member (permissions page, idea «staff_second_factor_codes»).
 */
public final class ApiCodeSender implements CodeSender {

    private static final Logger LOG = Logger.getLogger(ApiCodeSender.class);
    private static final Pattern TO = Pattern.compile("\"to\"\\s*:\\s*\"([^\"]{0,120})\"");
    private static final Pattern SIMULATED = Pattern.compile("\"simulated\"\\s*:\\s*true");

    private final URI endpoint;
    private final byte[] secret;
    private final HttpClient client;

    public ApiCodeSender(String apiUrl, String secret) {
        this.endpoint = URI.create(apiUrl.replaceAll("/+$", "") + "/internal/auth/staff-code");
        this.secret = secret.getBytes(StandardCharsets.UTF_8);
        this.client = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
    }

    static String body(String userId, String channel, String code, String locale) {
        // Every value is validated before (a Keycloak id, a fixed channel, 6 digits, a two-letter locale).
        return "{\"user_id\":\"" + userId + "\",\"channel\":\"" + channel + "\",\"code\":\"" + code
                + "\",\"locale\":\"" + locale + "\"}";
    }

    static Result read(int status, String body) {
        if (status == 200) {
            Matcher to = TO.matcher(body);
            return new Result("sent", to.find() ? to.group(1) : null, SIMULATED.matcher(body).find());
        }
        if (status == 403) {
            return new Result("hidden", null, false);
        }
        if (status == 409) {
            return new Result("no_address", null, false);
        }
        return new Result("unavailable", null, false);
    }

    private HttpResponse<String> post(String body, Duration timeout) {
        String timestamp = Long.toString(System.currentTimeMillis() / 1000);
        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(timeout)
                .header("Content-Type", "application/json")
                .header("X-Timestamp", timestamp)
                .header("X-Signature", ApiSmsSender.signature(secret, timestamp, body))
                .POST(HttpRequest.BodyPublishers.ofString(body))
                .build();
        try {
            return client.send(request, HttpResponse.BodyHandlers.ofString());
        } catch (Exception e) {
            LOG.warnf("ehimaya-staff-code: the API is unreachable (%s)", e.getClass().getSimpleName());
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            return null;
        }
    }

    @Override
    public Result send(String userId, String channel, String code, String locale) {
        if (!userId.matches("[A-Za-z0-9-]{1,64}")) {
            return new Result("unavailable", null, false);
        }
        HttpResponse<String> response = post(body(userId, channel, code, locale), Duration.ofSeconds(20));
        if (response == null) {
            return new Result("unavailable", null, false);
        }
        if (response.statusCode() != 200) {
            LOG.warnf("ehimaya-staff-code: the API refused the %s code (HTTP %d)", channel, response.statusCode());
        }
        return read(response.statusCode(), response.body());
    }
}
