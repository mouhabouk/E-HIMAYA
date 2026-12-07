package tn.ehimaya.keycloak.staffcode;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import tn.ehimaya.keycloak.otp.ApiSmsSender;

class ApiCodeSenderTest {

    private static final String SECRET = "test-otp-sms-secret-0000000001";
    private static final String USER = "0b9c1f7e-2d5a-4e3b-9a61-3f1c2b7d8e90";

    @Test
    void bodyCarriesOnlyTheAccountChannelCodeAndLocale() {
        assertEquals(
                "{\"user_id\":\"" + USER + "\",\"channel\":\"email\",\"code\":\"123456\",\"locale\":\"fr\"}",
                ApiCodeSender.body(USER, "email", "123456", "fr"));
    }

    @Test
    void readsEveryAnswerOfTheApi() {
        CodeSender.Result sent = ApiCodeSender.read(200, "{\"sent\":true,\"simulated\":true,\"to\":\"y***@e***.tn\"}");
        assertTrue(sent.sent());
        assertTrue(sent.simulated());
        assertEquals("y***@e***.tn", sent.to());
        assertEquals("hidden", ApiCodeSender.read(403, "{}").status());
        assertEquals("no_address", ApiCodeSender.read(409, "{}").status());
        assertEquals("unavailable", ApiCodeSender.read(503, "{}").status());
        assertEquals("unavailable", ApiCodeSender.read(502, "{}").status());
    }

    @Test
    void refusesAnIdThatIsNotAKeycloakId() {
        ApiCodeSender sender = new ApiCodeSender("http://127.0.0.1:9", SECRET);
        assertFalse(sender.send("x\",\"channel\":\"sms", "email", "123456", "ar").sent());
    }

    @Test
    void postsASignedBody() throws Exception {
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        AtomicReference<String> verdict = new AtomicReference<>();
        server.createContext("/internal/auth/staff-code", exchange -> {
            String timestamp = exchange.getRequestHeaders().getFirst("X-Timestamp");
            String body = new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
            verdict.set(exchange.getRequestHeaders().getFirst("X-Signature")
                    .equals(ApiSmsSender.signature(SECRET.getBytes(StandardCharsets.UTF_8), timestamp, body))
                    ? body : "bad");
            byte[] answer = "{\"sent\":true,\"simulated\":false,\"to\":\"+216 ** *** 444\"}".getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(200, answer.length);
            exchange.getResponseBody().write(answer);
            exchange.close();
        });
        server.start();
        try {
            String url = "http://127.0.0.1:" + server.getAddress().getPort();
            CodeSender.Result result = new ApiCodeSender(url, SECRET).send(USER, "sms", "654321", "ar");
            assertTrue(result.sent());
            assertFalse(result.simulated());
            assertEquals("+216 ** *** 444", result.to());
            assertEquals(ApiCodeSender.body(USER, "sms", "654321", "ar"), verdict.get());
        } finally {
            server.stop(0);
        }
    }
}
