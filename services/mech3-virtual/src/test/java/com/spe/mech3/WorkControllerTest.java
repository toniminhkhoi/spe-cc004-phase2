package com.spe.mech3;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {"mech3.threads=4", "mech3.extra-fields=false"})
class WorkControllerTest {

    @LocalServerPort
    private int port;

    private final HttpClient client = HttpClient.newHttpClient();

    private HttpResponse<String> send(String method, String path) throws Exception {
        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create("http://127.0.0.1:" + port + path))
                .method(method, HttpRequest.BodyPublishers.noBody())
                .build();
        return client.send(req, HttpResponse.BodyHandlers.ofString());
    }

    private static double extractNumber(String json, String key) {
        Matcher m = Pattern.compile("\"" + key + "\"\\s*:\\s*([0-9eE.+\\-]+)").matcher(json);
        assertTrue(m.find(), "Missing numeric key '" + key + "' in: " + json);
        return Double.parseDouble(m.group(1));
    }

    @Test
    void workEndpointMatchesContract() throws Exception {
        HttpResponse<String> r1 = send("GET", "/work?cpu_ms=1&io_ms=0");
        assertEquals(200, r1.statusCode());
        assertTrue(extractNumber(r1.body(), "cpu_ms") >= 0.0);
        assertEquals(0.0, extractNumber(r1.body(), "io_ms"));
        assertFalse(r1.body().contains("\"worker\""), "worker must be off by default");
        assertFalse(r1.body().contains("\"cpu_wait_ms\""), "cpu_wait_ms must be off by default");

        HttpResponse<String> r2 = send("GET", "/work?cpu_ms=0&io_ms=1");
        assertEquals(200, r2.statusCode());
        assertTrue(extractNumber(r2.body(), "cpu_ms") >= 0.0);
        assertEquals(1.0, extractNumber(r2.body(), "io_ms"));
    }

    @Test
    void invalidInputsReturn400AndUnknownRoutesReturn404Or405() throws Exception {
        for (String bad : new String[] {
            "/work?cpu_ms=nan&io_ms=0",
            "/work?cpu_ms=-1&io_ms=0",
            "/work?cpu_ms=1",
            "/work?cpu_ms=1&cpu_ms=2&io_ms=0"
        }) {
            HttpResponse<String> resp = send("GET", bad);
            assertEquals(400, resp.statusCode(), "Expected 400 for " + bad);
            assertTrue(resp.body().contains("\"error\""), "Expected error field in: " + resp.body());
        }

        HttpResponse<String> notFound = send("GET", "/missing");
        assertEquals(404, notFound.statusCode());
        assertTrue(notFound.body().contains("\"error\""));

        HttpResponse<String> methodNotAllowed = send("POST", "/work?cpu_ms=1&io_ms=0");
        assertEquals(405, methodNotAllowed.statusCode());
        assertTrue(methodNotAllowed.body().contains("\"error\""));
    }

    @Test
    void healthConfirmsVirtualThreadsAreActive() throws Exception {
        HttpResponse<String> work = send("GET", "/work?cpu_ms=0&io_ms=0");
        assertEquals(200, work.statusCode());

        HttpResponse<String> health = send("GET", "/health");
        assertEquals(200, health.statusCode());
        assertTrue(health.body().contains("\"mechanism\":\"mech3_java_loom\""));
        assertTrue(health.body().contains("\"virtual_threads_enabled\":true"));
        assertTrue(extractNumber(health.body(), "virtual_thread_requests") >= 1.0);
        assertEquals(0.0, extractNumber(health.body(), "non_virtual_thread_requests"));
    }

    @Test
    void healthReportsCpuTimeActuallyUsed() throws Exception {
        for (int i = 0; i < 5; i++) {
            assertEquals(200, send("GET", "/work?cpu_ms=2&io_ms=0").statusCode());
        }
        HttpResponse<String> health = send("GET", "/health");
        assertEquals(200, health.statusCode());
        assertTrue(health.body().contains("\"cpu_work_stats\""));
        assertTrue(extractNumber(health.body(), "count") >= 5.0);
        double target = extractNumber(health.body(), "target_ms_sum");
        double used = extractNumber(health.body(), "cpu_ms_sum");
        assertTrue(target > 0.0);
        // The loop stops as soon as the CPU clock passes the target, so used >= target.
        assertTrue(used >= target, "cpu_ms_sum " + used + " < target_ms_sum " + target);
    }

    @Test
    void configPrecedenceAndValidation(@TempDir Path tmp) throws Exception {
        Path envFile = tmp.resolve(".env");
        Files.writeString(envFile, "PORT=8082\nTHREADS=2\nBACKLOG=99\nEXTRA_FIELDS=1\n");

        Mech3Application.Config cfg = Mech3Application.parseConfig(
                new String[] {"--env_file", envFile.toString(), "--port", "8084"},
                Map.of("PORT", "8083", "THREADS", "4"));
        assertEquals(8084, cfg.port());
        assertEquals(4, cfg.threads());
        assertEquals(99, cfg.backlog());
        assertTrue(cfg.extraFields());

        assertThrows(IllegalArgumentException.class, () ->
                Mech3Application.parseConfig(new String[] {"--env_file", envFile.toString() + ".missing"}, Map.of()));
        assertThrows(IllegalArgumentException.class, () ->
                Mech3Application.parseConfig(new String[] {}, Map.of("PORT", "8080")));
        assertThrows(IllegalArgumentException.class, () ->
                Mech3Application.parseConfig(new String[] {}, Map.of("THREADS", "4")));
    }
}
