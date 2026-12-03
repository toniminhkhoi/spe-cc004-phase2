package com.spe.mech3;

import com.sun.management.OperatingSystemMXBean;
import jakarta.servlet.http.HttpServletRequest;
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.DoubleAdder;
import java.util.concurrent.atomic.LongAdder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.servlet.NoHandlerFoundException;
import org.springframework.web.servlet.resource.NoResourceFoundException;

/**
 * HTTP endpoints for Mechanism 3 (Java Spring Boot + Project Loom virtual threads).
 *
 * <p>GET /work?cpu_ms=<S_ms>&io_ms=<D_ms>: samples T ~ Exp(S_ms), busy-waits until the
 * carrier thread has used T of CPU time (clock_gettime(CLOCK_THREAD_CPUTIME_ID) via FFM,
 * because ThreadMXBean returns -1 on virtual threads), then sleeps io_ms on the virtual thread.
 * GET /health: reports runtime, carrier-thread budget, process CPU time, virtual-thread counts,
 * and cpu_work_stats (sampled target and CPU time actually used, same keys as mechanisms 1 and 2).
 */
@RestController
public class WorkController {

    private static final String MECHANISM = "mech3_java_loom";

    private final int threads;
    private final boolean extraFields;
    private final Long seed;
    private final ThreadMXBean threadBean;
    private final OperatingSystemMXBean osBean;
    private final long startTimeNs;

    private final AtomicLong seedSeq = new AtomicLong(0);
    private final ThreadLocal<Random> seededRng;

    private final LongAdder totalRequests = new LongAdder();
    private final LongAdder virtualRequests = new LongAdder();
    private final LongAdder nonVirtualRequests = new LongAdder();

    // CPU work totals: sampled target T and CPU time actually used, in ms.
    // Same keys as CPU_WORK_STATS in mechanisms 1 and 2, so S can be computed from CPU time
    // instead of the wall time reported in cpu_ms (which also contains waits for a core).
    private final LongAdder cpuWorkCount = new LongAdder();
    private final DoubleAdder targetMsSum = new DoubleAdder();
    private final DoubleAdder targetMsSqSum = new DoubleAdder();
    private final DoubleAdder cpuMsSum = new DoubleAdder();
    private final DoubleAdder cpuMsSqSum = new DoubleAdder();

    public WorkController(
            @Value("${mech3.threads:4}") int threads,
            @Value("${mech3.extra-fields:false}") boolean extraFields,
            @Value("${mech3.seed:#{null}}") Long seed) {
        this.threads = threads;
        this.extraFields = extraFields;
        this.seed = seed;
        this.threadBean = ManagementFactory.getThreadMXBean();
        this.osBean = (OperatingSystemMXBean) ManagementFactory.getOperatingSystemMXBean();
        this.startTimeNs = System.nanoTime();
        this.seededRng = seed == null
                ? null
                : ThreadLocal.withInitial(() -> new Random(seed + seedSeq.getAndIncrement()));
    }

    @GetMapping("/work")
    public ResponseEntity<Map<String, Object>> work(HttpServletRequest request) {
        double cpuMs;
        double ioMs;
        try {
            cpuMs = readParam(request, "cpu_ms");
            ioMs = readParam(request, "io_ms");
        } catch (IllegalArgumentException e) {
            return ResponseEntity.badRequest().body(Map.of("error", e.getMessage()));
        }

        // 1. CPU phase: sample T_ms ~ Exp(cpuMs) and busy-wait on this thread's CPU time.
        long wallStartNs = System.nanoTime();
        double sampledMs = cpuMs > 0.0 ? -cpuMs * Math.log(1.0 - nextDouble()) : 0.0;
        long consumedNs = 0L;
        if (sampledMs > 0.0) {
            consumedNs = busyWaitCpuNanos(Math.round(sampledMs * 1_000_000.0));
        }
        double cpuElapsedMs = (System.nanoTime() - wallStartNs) / 1_000_000.0;
        double consumedMs = consumedNs / 1_000_000.0;
        cpuWorkCount.increment();
        targetMsSum.add(sampledMs);
        targetMsSqSum.add(sampledMs * sampledMs);
        cpuMsSum.add(consumedMs);
        cpuMsSqSum.add(consumedMs * consumedMs);

        // 2. I/O phase: Thread.sleep unmounts the virtual thread without holding a carrier thread.
        if (ioMs > 0.0) {
            long ioNanos = Math.round(ioMs * 1_000_000.0);
            try {
                Thread.sleep(Duration.ofNanos(ioNanos));
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                        .body(Map.of("error", "interrupted during I/O wait"));
            }
        }

        Thread current = Thread.currentThread();
        totalRequests.increment();
        if (current.isVirtual()) {
            virtualRequests.increment();
        } else {
            nonVirtualRequests.increment();
        }

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("cpu_ms", cpuElapsedMs);
        body.put("io_ms", ioMs);
        if (extraFields) {
            body.put("worker", current.threadId());
            body.put("is_virtual", current.isVirtual());
        }
        return ResponseEntity.ok(body);
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        long processCpuNs = osBean.getProcessCpuTime();
        double processCpuS = processCpuNs >= 0 ? processCpuNs / 1_000_000_000.0 : -1.0;
        double wallS = (System.nanoTime() - startTimeNs) / 1_000_000_000.0;

        String cpuClock;
        if (threadBean.getCurrentThreadCpuTime() >= 0L) {
            cpuClock = "ThreadMXBean.getCurrentThreadCpuTime";
        } else if (NativeThreadCpuClock.AVAILABLE) {
            cpuClock = "clock_gettime(CLOCK_THREAD_CPUTIME_ID)";
        } else {
            cpuClock = "System.nanoTime (wall-clock fallback)";
        }

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("status", "ok");
        body.put("mechanism", MECHANISM);
        body.put("java_version", System.getProperty("java.version"));
        body.put("virtual_threads_enabled", Thread.currentThread().isVirtual());
        body.put("cpu_clock", cpuClock);
        body.put("threads", threads);
        body.put("process_cpu_s", processCpuS);
        body.put("wall_s", wallS);
        body.put("total_requests", totalRequests.sum());
        body.put("virtual_thread_requests", virtualRequests.sum());
        body.put("non_virtual_thread_requests", nonVirtualRequests.sum());
        Map<String, Object> stats = new LinkedHashMap<>();
        stats.put("count", cpuWorkCount.sum());
        stats.put("target_ms_sum", targetMsSum.sum());
        stats.put("target_ms_sq_sum", targetMsSqSum.sum());
        stats.put("cpu_ms_sum", cpuMsSum.sum());
        stats.put("cpu_ms_sq_sum", cpuMsSqSum.sum());
        body.put("cpu_work_stats", stats);
        return body;
    }

    /**
     * Busy-waits until the running thread has used targetDurationNs of CPU time.
     * Returns the CPU time actually used, read from the same clock that stopped the loop
     * (wall time only in the last-resort fallback, which /health reports as such).
     */
    private long busyWaitCpuNanos(long targetDurationNs) {
        if (targetDurationNs <= 0L) {
            return 0L;
        }
        // ThreadMXBean.getCurrentThreadCpuTime() returns -1 on virtual threads in OpenJDK.
        long jmxStart = threadBean.getCurrentThreadCpuTime();
        if (jmxStart >= 0L) {
            long target = jmxStart + targetDurationNs;
            long now;
            while ((now = threadBean.getCurrentThreadCpuTime()) < target) {
                Thread.onSpinWait();
            }
            return now - jmxStart;
        }
        if (NativeThreadCpuClock.AVAILABLE) {
            try (Arena arena = Arena.ofConfined()) {
                MemorySegment ts = arena.allocate(NativeThreadCpuClock.TIMESPEC);
                long start = NativeThreadCpuClock.readNanos(ts);
                long target = start + targetDurationNs;
                long now;
                while ((now = NativeThreadCpuClock.readNanos(ts)) < target) {
                    Thread.onSpinWait();
                }
                return now - start;
            }
        }
        long wallStart = System.nanoTime();
        long wallTarget = wallStart + targetDurationNs;
        long now;
        while ((now = System.nanoTime()) < wallTarget) {
            Thread.onSpinWait();
        }
        return now - wallStart;
    }

    /**
     * Reads POSIX CLOCK_THREAD_CPUTIME_ID via Java 25 FFM so virtual threads
     * measure actual OS carrier-thread CPU time (unlike ThreadMXBean which returns -1).
     */
    private static final class NativeThreadCpuClock {
        private static final StructLayout TIMESPEC = MemoryLayout.structLayout(
                ValueLayout.JAVA_LONG.withName("tv_sec"),
                ValueLayout.JAVA_LONG.withName("tv_nsec"));
        private static final int CLOCK_ID =
                System.getProperty("os.name", "").toLowerCase(Locale.ROOT).contains("mac") ? 16 : 3;
        private static final MethodHandle CLOCK_GETTIME = initClockGettime();
        static final boolean AVAILABLE = CLOCK_GETTIME != null;

        private static MethodHandle initClockGettime() {
            String os = System.getProperty("os.name", "").toLowerCase(Locale.ROOT);
            if (!os.contains("linux") && !os.contains("mac")) {
                return null;
            }
            try {
                Linker linker = Linker.nativeLinker();
                return linker.defaultLookup()
                        .find("clock_gettime")
                        .map(sym -> linker.downcallHandle(
                                sym,
                                FunctionDescriptor.of(
                                        ValueLayout.JAVA_INT,
                                        ValueLayout.JAVA_INT,
                                        ValueLayout.ADDRESS)))
                        .orElse(null);
            } catch (Throwable ignored) {
                return null;
            }
        }

        static long readNanos(MemorySegment ts) {
            try {
                int rc = (int) CLOCK_GETTIME.invokeExact(CLOCK_ID, ts);
                if (rc != 0) {
                    throw new IllegalStateException("clock_gettime failed with rc=" + rc);
                }
                long sec = ts.get(ValueLayout.JAVA_LONG, 0);
                long nsec = ts.get(ValueLayout.JAVA_LONG, 8);
                return sec * 1_000_000_000L + nsec;
            } catch (Throwable e) {
                throw new IllegalStateException("Failed to read CLOCK_THREAD_CPUTIME_ID", e);
            }
        }
    }

    private double nextDouble() {
        return seededRng != null
                ? seededRng.get().nextDouble()
                : ThreadLocalRandom.current().nextDouble();
    }

    private static double readParam(HttpServletRequest request, String name) {
        String[] values = request.getParameterValues(name);
        if (values == null || values.length == 0) {
            throw new IllegalArgumentException("missing query parameter '" + name + "'");
        }
        if (values.length != 1) {
            throw new IllegalArgumentException("'" + name + "' must occur once");
        }
        String raw = values[0].trim();
        if (raw.isEmpty()) {
            throw new IllegalArgumentException("'" + name + "' must be a finite number >= 0");
        }
        double value;
        try {
            value = Double.parseDouble(raw);
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("'" + name + "' must be a finite number >= 0");
        }
        if (!Double.isFinite(value) || value < 0.0) {
            throw new IllegalArgumentException("'" + name + "' must be a finite number >= 0");
        }
        return value;
    }

    @RestControllerAdvice
    static class ContractErrorAdvice {

        @ExceptionHandler({NoHandlerFoundException.class, NoResourceFoundException.class})
        public ResponseEntity<Map<String, String>> handleNotFound() {
            return ResponseEntity.status(HttpStatus.NOT_FOUND)
                    .body(Map.of("error", "not found"));
        }

        @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
        public ResponseEntity<Map<String, String>> handleMethodNotAllowed() {
            return ResponseEntity.status(HttpStatus.METHOD_NOT_ALLOWED)
                    .body(Map.of("error", "method not allowed"));
        }
    }
}
