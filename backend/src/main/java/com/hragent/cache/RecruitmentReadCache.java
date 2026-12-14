package com.hragent.cache;

import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.dto.RecruitmentDashboardDTO;
import com.hragent.entity.RecruitJob;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;
import java.util.function.Supplier;

/** Bounded cache-aside for two global, permission-checked recruitment read models. */
@Service
public class RecruitmentReadCache {
    public enum Region { JOBS, DASHBOARD }
    public static class BusyException extends RuntimeException {
        public BusyException() { super("招聘数据正在刷新，请稍后重试"); }
    }
    private static class RedisUnavailableException extends RuntimeException {
        private final DataAccessException failure;
        RedisUnavailableException(DataAccessException failure) { super(failure);this.failure=failure; }
    }
    private record Snapshot(String epoch,String value) {}
    private record LocalValue(long generation,long expiresAt,Object value) {}
    private static final Logger LOG=LoggerFactory.getLogger(RecruitmentReadCache.class);
    // A missing epoch is initialized with a fresh UUID, never a reusable default.
    // This also discards orphaned data after eviction or partial Redis restore.
    private static final DefaultRedisScript<List> READ=new DefaultRedisScript<>("""
        local epoch=redis.call('GET',KEYS[1])
        if not epoch then
          epoch=ARGV[1]; redis.call('SET',KEYS[1],epoch); redis.call('DEL',KEYS[2])
        end
        return {epoch,redis.call('GET',KEYS[2]) or ''}
        """,List.class);
    private static final DefaultRedisScript<Long> PUBLISH=new DefaultRedisScript<>("""
        if redis.call('GET',KEYS[1])==ARGV[1] and redis.call('GET',KEYS[3])==ARGV[2] then
          redis.call('SET',KEYS[2],ARGV[3],'PX',ARGV[4]); return 1
        end
        return 0
        """,Long.class);
    private static final DefaultRedisScript<Long> RELEASE=new DefaultRedisScript<>("""
        if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) end
        return 0
        """,Long.class);
    private static final DefaultRedisScript<Long> INVALIDATE=new DefaultRedisScript<>("""
        redis.call('SET',KEYS[1],ARGV[1]); return redis.call('DEL',KEYS[2])
        """,Long.class);

    private static class Counters {
        final LongAdder hits=new LongAdder(),misses=new LongAdder(),loads=new LongAdder(),coalesced=new LongAdder();
        final LongAdder redisErrors=new LongAdder(),rejected=new LongAdder(),invalidations=new LongAdder();
        final LongAdder publishRejected=new LongAdder(),fallbackHits=new LongAdder(),corruptValues=new LongAdder();
    }
    private final StringRedisTemplate redis;
    private final RecruitmentReadRepository source;
    private final ObjectMapper json;
    private final RecruitmentCacheSettings settings;
    private final Semaphore dbCapacity;
    private final Map<Region,Counters> counters=new EnumMap<>(Region.class);
    private final Map<Region,AtomicLong> localGenerations=new EnumMap<>(Region.class);
    private final ConcurrentHashMap<Region,LocalValue> emergency=new ConcurrentHashMap<>();
    private final ConcurrentHashMap<String,CompletableFuture<Object>> flights=new ConcurrentHashMap<>();
    private final AtomicLong redisUnavailableUntil=new AtomicLong();

    public RecruitmentReadCache(StringRedisTemplate redis,RecruitmentReadRepository source,
            ObjectMapper json,RecruitmentCacheSettings settings) {
        settings.validate(); this.redis=redis;this.source=source;this.json=json;this.settings=settings;
        dbCapacity=new Semaphore(settings.getMaxDbLoads());
        for(Region region:Region.values()) { counters.put(region,new Counters());localGenerations.put(region,new AtomicLong()); }
    }

    public List<RecruitJob> jobs() {
        return get(Region.JOBS,json.getTypeFactory().constructCollectionType(List.class,RecruitJob.class),source::jobs);
    }
    public RecruitmentDashboardDTO dashboard() {
        return get(Region.DASHBOARD,json.constructType(RecruitmentDashboardDTO.class),source::dashboard);
    }

    private <T> T get(Region region,JavaType type,Supplier<T> loader) {
        if(!settings.isEnabled()) return load(region,loader);
        if(redisAvailable()) {
            try {
                Snapshot snapshot=read(region); T value=decode(region,snapshot.value(),type);
                if(value!=null) { counters.get(region).hits.increment();return value; }
                counters.get(region).misses.increment();
                return coalesce(region,region+":"+snapshot.epoch(),()->rebuild(region,type,loader));
            } catch(RedisUnavailableException error) { redisFailure(region,error.failure); }
        }
        return fallback(region,loader);
    }

    private <T> T rebuild(Region region,JavaType type,Supplier<T> loader) {
        long deadline=System.nanoTime()+TimeUnit.MILLISECONDS.toNanos(settings.getWaitMillis());
        while(true) {
            Snapshot before=read(region); T cached=decode(region,before.value(),type);
            if(cached!=null) { counters.get(region).hits.increment();return cached; }
            String token=UUID.randomUUID().toString();
            if(acquire(region,token)) {
                try {
                    // Another owner may have published just before this lock was acquired.
                    Snapshot current=read(region); T existing=decode(region,current.value(),type);
                    if(existing!=null) { counters.get(region).hits.increment();return existing; }
                    T value=load(region,loader);
                    try {
                        long ttl=TimeUnit.SECONDS.toMillis(settings.getTtlSeconds());
                        ttl+=ThreadLocalRandom.current().nextLong(settings.getJitterSeconds()*1000L+1);
                        Long accepted=redis.execute(PUBLISH,keys(region),current.epoch(),token,encode(value),Long.toString(ttl));
                        if(!Long.valueOf(1).equals(accepted)) counters.get(region).publishRejected.increment();
                    } catch(DataAccessException error) { redisFailure(region,error); }
                    return value;
                } finally {
                    try { redis.execute(RELEASE,List.of(key(region,"lock")),token); }
                    catch(DataAccessException error) { redisFailure(region,error); }
                }
            }
            if(System.nanoTime()>=deadline) throw busy(region);
            try { Thread.sleep(15); }
            catch(InterruptedException error) { Thread.currentThread().interrupt();throw busy(region); }
        }
    }

    private <T> T fallback(Region region,Supplier<T> loader) {
        long generation=localGenerations.get(region).get();
        return coalesce(region,region+":local:"+generation,()->{
            LocalValue previous=emergency.get(region);
            if(previous!=null && previous.generation()==generation && System.nanoTime()<previous.expiresAt()) {
                counters.get(region).fallbackHits.increment();return cast(previous.value());
            }
            T value=load(region,loader);
            if(localGenerations.get(region).get()==generation)
                emergency.put(region,new LocalValue(generation,System.nanoTime()+TimeUnit.MILLISECONDS.toNanos(settings.getFallbackTtlMillis()),value));
            return value;
        });
    }

    private <T> T load(Region region,Supplier<T> loader) {
        if(!dbCapacity.tryAcquire()) throw busy(region);
        try { counters.get(region).loads.increment();return loader.get(); }
        finally { dbCapacity.release(); }
    }

    private <T> T coalesce(Region region,String flightKey,Supplier<T> action) {
        CompletableFuture<Object> own=new CompletableFuture<>();
        CompletableFuture<Object> current=flights.putIfAbsent(flightKey,own);
        if(current!=null) {
            counters.get(region).coalesced.increment();
            try { return cast(current.get(settings.getWaitMillis()+2L*settings.getRedisTimeoutMillis(),TimeUnit.MILLISECONDS)); }
            catch(ExecutionException error) {
                if(error.getCause() instanceof RuntimeException runtime) throw runtime;
                throw new IllegalStateException("读取招聘数据失败",error.getCause());
            } catch(InterruptedException error) { Thread.currentThread().interrupt();throw busy(region); }
            catch(TimeoutException error) { throw busy(region); }
        }
        try { T value=action.get();own.complete(value);return value; }
        catch(RuntimeException error) { own.completeExceptionally(error);throw error; }
        finally { flights.remove(flightKey,own); }
    }

    private boolean redisAvailable() { return System.nanoTime()>=redisUnavailableUntil.get(); }
    private void redisFailure(Region region,RuntimeException error) {
        counters.get(region).redisErrors.increment();
        long now=System.nanoTime();
        long prior=redisUnavailableUntil.getAndSet(now+TimeUnit.MILLISECONDS.toNanos(settings.getRedisCooldownMillis()));
        if(now>=prior) LOG.warn("Recruitment cache using bounded fallback region={} type={}",region,error.getClass().getSimpleName());
    }

    public void invalidateAfterCommit(Region... regions) {
        if(!settings.isEnabled()) return;
        Set<Region> changed=Set.copyOf(Arrays.asList(regions));
        Runnable invalidate=()->changed.forEach(this::invalidate);
        if(TransactionSynchronizationManager.isSynchronizationActive()) {
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override public void afterCommit() { invalidate.run(); }
            });
        } else invalidate.run();
    }

    private void invalidate(Region region) {
        localGenerations.get(region).incrementAndGet();emergency.remove(region);
        counters.get(region).invalidations.increment();
        if(!redisAvailable()) return;
        try { redis.execute(INVALIDATE,keys(region).subList(0,2),UUID.randomUUID().toString()); }
        catch(DataAccessException error) { redisFailure(region,error); }
    }

    private Snapshot read(Region region) {
        List<?> row;
        try { row=redis.execute(READ,keys(region).subList(0,2),UUID.randomUUID().toString()); }
        catch(DataAccessException error) { throw new RedisUnavailableException(error); }
        if(row==null || row.size()!=2) throw new IllegalStateException("Invalid cache response");
        return new Snapshot(row.get(0).toString(),row.get(1).toString());
    }
    private boolean acquire(Region region,String token) {
        try { return Boolean.TRUE.equals(redis.opsForValue().setIfAbsent(key(region,"lock"),token,Duration.ofMillis(settings.getLockMillis()))); }
        catch(DataAccessException error) { throw new RedisUnavailableException(error); }
    }
    private String encode(Object value) {
        try { return json.writeValueAsString(value); }
        catch(Exception error) { throw new IllegalStateException("无法序列化招聘数据",error); }
    }
    private <T> T decode(Region region,String value,JavaType type) {
        if(value==null || value.isEmpty()) return null;
        try { return json.readValue(value,type); }
        catch(Exception error) { counters.get(region).corruptValues.increment();return null; }
    }
    private List<String> keys(Region region) { return List.of(key(region,"epoch"),key(region,"data"),key(region,"lock")); }
    private String key(Region region,String part) { return settings.getNamespace()+":{"+region.name().toLowerCase(Locale.ROOT)+"}:"+part; }
    private BusyException busy(Region region) { counters.get(region).rejected.increment();return new BusyException(); }
    @SuppressWarnings("unchecked") private static <T> T cast(Object value) { return (T)value; }

    public Map<String,Object> metrics() {
        Map<String,Object> result=new LinkedHashMap<>();result.put("enabled",settings.isEnabled());
        result.put("availableDbSlots",dbCapacity.availablePermits());
        for(Region region:Region.values()) {
            Counters c=counters.get(region);Map<String,Long> row=new LinkedHashMap<>();
            row.put("cacheHits",c.hits.sum());row.put("cacheMisses",c.misses.sum());row.put("dbLoads",c.loads.sum());
            row.put("coalescedRequests",c.coalesced.sum());row.put("redisErrors",c.redisErrors.sum());
            row.put("rejectedRequests",c.rejected.sum());row.put("invalidations",c.invalidations.sum());
            row.put("rejectedPublications",c.publishRejected.sum());row.put("fallbackHits",c.fallbackHits.sum());
            row.put("corruptValues",c.corruptValues.sum());result.put(region.name().toLowerCase(Locale.ROOT),row);
        }
        return result;
    }
}
