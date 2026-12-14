package com.hragent.tools;

import org.springframework.stereotype.Service;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import java.time.LocalDate;
import java.util.*;

@Service
public class ReservationStore {
    private final JdbcTemplate jdbc;
    private final ExecutionJson json;
    public ReservationStore(JdbcTemplate jdbc, ExecutionJson json) { this.jdbc = jdbc; this.json = json; }

    public String begin(String key, Object arguments) {
        if (!TransactionSynchronizationManager.isActualTransactionActive())
            throw new IllegalStateException("Reservation requires a transaction");
        if (key == null || key.isBlank()) key = UUID.randomUUID().toString();
        if (key.length() > 128) throw new IllegalArgumentException("Idempotency key is too long");
        String hash = json.hash(arguments);
        jdbc.update("INSERT IGNORE INTO interview_request(request_key,argument_hash) VALUES(?,?)", key, hash);
        Map<String,Object> row = jdbc.queryForMap("SELECT * FROM interview_request WHERE request_key=? FOR UPDATE", key);
        if (!hash.equals(row.get("argument_hash"))) throw new IllegalArgumentException("幂等键已用于其他参数");
        return key;
    }
    public Long previous(String key) {
        return jdbc.queryForObject("SELECT schedule_id FROM interview_request WHERE request_key=?", Long.class, key);
    }
    public void complete(String key, Long id) {
        jdbc.update("UPDATE interview_request SET schedule_id=? WHERE request_key=?", id, key);
    }

    public void lock(Long candidate, List<Long> interviewers, List<Long> rooms, LocalDate first, LocalDate last) {
        if (first.isAfter(last)) throw new IllegalArgumentException("排期日期范围无效");
        TreeSet<String> resources = new TreeSet<>();
        resources.add("candidate:" + candidate);
        for (Long id : interviewers) resources.add("interviewer:" + id);
        for (Long id : rooms) resources.add("room:" + id);
        // Every entry point takes the complete resource set in the same total order.
        for (String resource : resources) {
            String[] parts = resource.split(":");
            for (LocalDate date = first; !date.isAfter(last); date = date.plusDays(1)) {
                jdbc.update("INSERT IGNORE INTO interview_resource_lock(resource_type,resource_id,resource_date) VALUES(?,?,?)",
                        parts[0], Long.valueOf(parts[1]), date);
                jdbc.queryForObject("SELECT resource_id FROM interview_resource_lock WHERE resource_type=? AND resource_id=? AND resource_date=? FOR UPDATE",
                        Long.class, parts[0], Long.valueOf(parts[1]), date);
            }
        }
    }
}
