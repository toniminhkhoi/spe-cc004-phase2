package com.spe.mech3;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * Entrypoint for Mechanism 3 (Java Spring Boot + Project Loom virtual threads).
 *
 * <p>Parses CLI arguments, environment variables, and an optional .env file
 * (precedence: CLI > shell env > .env), validates required PORT and THREADS,
 * and configures the Loom carrier-thread parallelism before Spring starts.
 */
@SpringBootApplication
public class Mech3Application {

    public record Config(
            String host,
            int port,
            int threads,
            int backlog,
            boolean extraFields,
            Long seed) {}

    public static void main(String[] args) {
        Config cfg = parseConfig(args, System.getenv());

        // Set Loom carrier parallelism and hard cap before any virtual thread is created.
        System.setProperty("jdk.virtualThreadScheduler.parallelism", String.valueOf(cfg.threads()));
        System.setProperty("jdk.virtualThreadScheduler.maxPoolSize", String.valueOf(cfg.threads()));

        SpringApplication app = new SpringApplication(Mech3Application.class);
        Map<String, Object> props = new HashMap<>();
        props.put("server.address", cfg.host());
        props.put("server.port", cfg.port());
        props.put("server.tomcat.accept-count", cfg.backlog());
        props.put("mech3.threads", cfg.threads());
        props.put("mech3.extra-fields", cfg.extraFields());
        if (cfg.seed() != null) {
            props.put("mech3.seed", cfg.seed());
        }
        app.setDefaultProperties(props);

        System.out.printf(
                "[mech3] Java %s | carrier threads (THREADS) = %d | http://%s:%d | pid = %d%n",
                System.getProperty("java.version"),
                cfg.threads(),
                cfg.host(),
                cfg.port(),
                ProcessHandle.current().pid());
        app.run(args);
    }

    static Config parseConfig(String[] args, Map<String, String> env) {
        String envFileArg = null;
        Map<String, String> cli = new HashMap<>();
        for (int i = 0; i < args.length; i++) {
            String arg = args[i];
            switch (arg) {
                case "--env_file", "--env-file" -> envFileArg = requireValue(args, ++i, arg);
                case "--port" -> cli.put("PORT", requireValue(args, ++i, arg));
                case "--threads" -> cli.put("THREADS", requireValue(args, ++i, arg));
                case "--host" -> cli.put("HOST", requireValue(args, ++i, arg));
                case "--backlog" -> cli.put("BACKLOG", requireValue(args, ++i, arg));
                case "--seed" -> cli.put("SEED", requireValue(args, ++i, arg));
                case "--extra_fields", "--extra-fields" -> cli.put("EXTRA_FIELDS", "1");
                case "--no-extra-fields" -> cli.put("EXTRA_FIELDS", "0");
                default -> {
                    if (arg.startsWith("--")) {
                        throw new IllegalArgumentException("Unknown option: " + arg);
                    }
                }
            }
        }

        Map<String, String> merged = new HashMap<>();
        Path envPath = envFileArg != null ? Path.of(envFileArg) : Path.of(".env");
        if (envFileArg != null && !Files.isRegularFile(envPath)) {
            throw new IllegalArgumentException("Env file not found: " + envPath);
        }
        if (Files.isRegularFile(envPath)) {
            loadEnvFile(envPath, merged);
        }
        merged.putAll(env);
        merged.putAll(cli);

        int port = parseRequiredInt(merged.get("PORT"), "PORT / --port", 1, 65535);
        int threads = parseRequiredInt(merged.get("THREADS"), "THREADS / --threads", 1, Integer.MAX_VALUE);
        String host = merged.getOrDefault("HOST", "127.0.0.1");
        int backlog = parseOptionalInt(merged.get("BACKLOG"), "BACKLOG / --backlog", 511, 1);
        boolean extraFields = "1".equals(merged.get("EXTRA_FIELDS"))
                || "true".equalsIgnoreCase(merged.get("EXTRA_FIELDS"));
        Long seed = parseOptionalLong(merged.get("SEED"), "SEED / --seed");

        return new Config(host, port, threads, backlog, extraFields, seed);
    }

    private static String requireValue(String[] args, int index, String flag) {
        if (index >= args.length) {
            throw new IllegalArgumentException("Missing value for " + flag);
        }
        return args[index];
    }

    private static void loadEnvFile(Path path, Map<String, String> target) {
        try {
            for (String rawLine : Files.readAllLines(path, StandardCharsets.UTF_8)) {
                String line = rawLine.trim();
                if (line.isEmpty() || line.startsWith("#")) {
                    continue;
                }
                int eq = line.indexOf('=');
                if (eq > 0) {
                    String key = line.substring(0, eq).trim();
                    String value = line.substring(eq + 1).trim();
                    target.put(key, value);
                }
            }
        } catch (IOException e) {
            throw new IllegalArgumentException("Failed to read env file: " + path, e);
        }
    }

    private static int parseRequiredInt(String raw, String name, int min, int max) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException(name + " is required (no default)");
        }
        try {
            int val = Integer.parseInt(raw.trim());
            if (val < min || val > max) {
                throw new IllegalArgumentException(name + " must be between " + min + " and " + max);
            }
            return val;
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException(name + " must be an integer: " + raw);
        }
    }

    private static int parseOptionalInt(String raw, String name, int defaultVal, int min) {
        if (raw == null || raw.isBlank()) {
            return defaultVal;
        }
        try {
            int val = Integer.parseInt(raw.trim());
            if (val < min) {
                throw new IllegalArgumentException(name + " must be >= " + min);
            }
            return val;
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException(name + " must be an integer: " + raw);
        }
    }

    private static Long parseOptionalLong(String raw, String name) {
        if (raw == null || raw.isBlank()) {
            return null;
        }
        try {
            return Long.parseLong(raw.trim());
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException(name + " must be a long integer: " + raw);
        }
    }
}
