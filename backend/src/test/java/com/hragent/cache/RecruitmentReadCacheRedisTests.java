package com.hragent.cache;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.dto.RecruitmentDashboardDTO;
import com.hragent.entity.RecruitJob;
import io.lettuce.core.resource.DefaultClientResources;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.data.redis.connection.RedisStandaloneConfiguration;
import org.springframework.data.redis.connection.lettuce.*;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.transaction.support.*;
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@EnabledIfEnvironmentVariable(named="RUN_REDIS_INTEGRATION_TESTS",matches="true")
class RecruitmentReadCacheRedisTests {
    static LettuceConnectionFactory factory;
    static DefaultClientResources resources;
    static StringRedisTemplate redis;
    RecruitmentCacheSettings settings;
    RecruitmentReadRepository source;
    RecruitmentReadCache cache;

    static LettuceConnectionFactory connection(int port) {
        var standalone=new RedisStandaloneConfiguration("127.0.0.1",port);
        standalone.setPassword(System.getenv("SPRING_DATA_REDIS_PASSWORD"));
        var client=LettuceClientConfiguration.builder().clientResources(resources).commandTimeout(Duration.ofMillis(150)).build();
        var result=new LettuceConnectionFactory(standalone,client);result.afterPropertiesSet();result.start();return result;
    }
    @BeforeAll static void connect() {
        resources=DefaultClientResources.builder().ioThreadPoolSize(2).computationThreadPoolSize(2).build();
        factory=connection(Integer.parseInt(System.getenv().getOrDefault("SPRING_DATA_REDIS_PORT","16379")));
        redis=new StringRedisTemplate(factory);redis.afterPropertiesSet();
        assertEquals("PONG",redis.getConnectionFactory().getConnection().ping());
    }
    @AfterAll static void disconnect() { factory.destroy();resources.shutdown(); }
    @BeforeEach void setup() {
        settings=new RecruitmentCacheSettings();settings.setEnabled(true);settings.setNamespace("test:"+UUID.randomUUID());
        settings.setJitterSeconds(0);settings.setWaitMillis(1500);
        source=mock(RecruitmentReadRepository.class);cache=another();
    }
    @AfterEach void cleanup() {
        for(var region:RecruitmentReadCache.Region.values())
            for(String part:List.of("epoch","data","lock")) redis.delete(key(region,part));
    }
    RecruitmentReadCache another() { return new RecruitmentReadCache(redis,source,new ObjectMapper().findAndRegisterModules(),settings); }
    String key(RecruitmentReadCache.Region region,String part) { return settings.getNamespace()+":{"+region.name().toLowerCase(Locale.ROOT)+"}:"+part; }
    RecruitmentDashboardDTO dto(long count) {
        var result=new RecruitmentDashboardDTO();result.setCandidateCount(count);result.setAverageScore(80.0);
        result.setScoreDistribution(Map.of("high",count,"middle",0L,"low",0L));return result;
    }
    long metric(String name) { return ((Number)((Map<?,?>)cache.metrics().get("dashboard")).get(name)).longValue(); }

    @Test void typedJobsAndEmptyListsAreCachedAcrossCacheInstances() {
        var job=new RecruitJob();job.setId(9L);job.setJobTitle("Java");job.setCreatedTime(LocalDateTime.of(2026,12,14,9,0));
        when(source.jobs()).thenReturn(List.of(job));assertEquals(9L,cache.jobs().get(0).getId());
        assertEquals(job.getCreatedTime(),another().jobs().get(0).getCreatedTime());verify(source,times(1)).jobs();
        cache.invalidateAfterCommit(RecruitmentReadCache.Region.JOBS);
        when(source.jobs()).thenReturn(List.of());assertTrue(cache.jobs().isEmpty());assertTrue(another().jobs().isEmpty());
        verify(source,times(2)).jobs();
    }

    @Test void twoInstancesCoalesceConcurrentColdReadsIntoOneDatabaseLoad() throws Exception {
        when(source.dashboard()).thenAnswer(call->{Thread.sleep(200);return dto(20);});
        var other=another();var pool=Executors.newFixedThreadPool(32);
        try {
            var start=new CountDownLatch(1);List<Future<RecruitmentDashboardDTO>> results=new ArrayList<>();
            for(int n=0;n<32;n++) { var target=n%2==0?cache:other;results.add(pool.submit(()->{start.await();return target.dashboard();})); }
            start.countDown();for(var result:results) assertEquals(20L,result.get(5,TimeUnit.SECONDS).getCandidateCount());
            verify(source,times(1)).dashboard();
        } finally { pool.shutdownNow(); }
    }

    @Test void expirationTriggersRebuildAndHasFiniteTtl() throws Exception {
        settings.setTtlSeconds(1);when(source.dashboard()).thenReturn(dto(1),dto(2));cache.dashboard();
        Long ttl=redis.getExpire(key(RecruitmentReadCache.Region.DASHBOARD,"data"),TimeUnit.MILLISECONDS);
        assertNotNull(ttl);assertTrue(ttl>0 && ttl<=1000);
        Thread.sleep(1100);assertEquals(2L,cache.dashboard().getCandidateCount());verify(source,times(2)).dashboard();
    }

    @Test void invalidationRejectsAQueryStartedBeforeTheWrite() throws Exception {
        var entered=new CountDownLatch(1);var release=new CountDownLatch(1);var calls=new AtomicInteger();
        when(source.dashboard()).thenAnswer(call->{
            if(calls.incrementAndGet()==1) { entered.countDown();assertTrue(release.await(5,TimeUnit.SECONDS));return dto(1); }
            return dto(2);
        });
        var pool=Executors.newSingleThreadExecutor();
        try {
            var first=pool.submit(cache::dashboard);assertTrue(entered.await(3,TimeUnit.SECONDS));
            another().invalidateAfterCommit(RecruitmentReadCache.Region.DASHBOARD);release.countDown();
            assertEquals(1L,first.get(3,TimeUnit.SECONDS).getCandidateCount());assertEquals(1,metric("rejectedPublications"));
            assertEquals(2L,cache.dashboard().getCandidateCount());assertEquals(2L,another().dashboard().getCandidateCount());
        } finally { release.countDown();pool.shutdownNow(); }
    }

    @Test void evictedEpochCannotResurrectAnOldPublication() throws Exception {
        var entered=new CountDownLatch(1);var release=new CountDownLatch(1);
        when(source.dashboard()).thenAnswer(call->{entered.countDown();release.await(3,TimeUnit.SECONDS);return dto(1);});
        var pool=Executors.newSingleThreadExecutor();
        try {
            var first=pool.submit(cache::dashboard);assertTrue(entered.await(3,TimeUnit.SECONDS));
            redis.delete(key(RecruitmentReadCache.Region.DASHBOARD,"epoch"));release.countDown();first.get(3,TimeUnit.SECONDS);
            assertNull(redis.opsForValue().get(key(RecruitmentReadCache.Region.DASHBOARD,"data")));
            assertEquals(1,metric("rejectedPublications"));
        } finally { release.countDown();pool.shutdownNow(); }
    }

    @Test void lockLoserWaitsBoundedlyWithoutDeletingAnotherOwnersLockOrLoadingDatabase() {
        settings.setWaitMillis(80);String lock=key(RecruitmentReadCache.Region.DASHBOARD,"lock");
        redis.opsForValue().set(lock,"another-owner",Duration.ofSeconds(10));
        assertThrows(RecruitmentReadCache.BusyException.class,cache::dashboard);
        assertEquals("another-owner",redis.opsForValue().get(lock));verifyNoInteractions(source);
    }

    @Test void expiredLockOwnerCannotOverwriteNewOwnersResult() throws Exception {
        settings.setLockMillis(100);var entered=new CountDownLatch(1);var release=new CountDownLatch(1);var calls=new AtomicInteger();
        when(source.dashboard()).thenAnswer(call->{
            if(calls.incrementAndGet()==1) { entered.countDown();release.await(3,TimeUnit.SECONDS);return dto(1); }
            return dto(2);
        });
        var pool=Executors.newSingleThreadExecutor();
        try {
            var first=pool.submit(cache::dashboard);assertTrue(entered.await(3,TimeUnit.SECONDS));Thread.sleep(150);
            assertEquals(2L,another().dashboard().getCandidateCount());release.countDown();first.get(3,TimeUnit.SECONDS);
            assertEquals(2L,cache.dashboard().getCandidateCount());assertEquals(1,metric("rejectedPublications"));
        } finally { release.countDown();pool.shutdownNow(); }
    }

    @Test void invalidationWaitsForCommitAndRollbackKeepsCache() {
        when(source.dashboard()).thenReturn(dto(1),dto(2));cache.dashboard();
        TransactionSynchronizationManager.initSynchronization();
        try {
            cache.invalidateAfterCommit(RecruitmentReadCache.Region.DASHBOARD);
            assertEquals(1L,cache.dashboard().getCandidateCount());
            TransactionSynchronizationUtils.triggerAfterCompletion(TransactionSynchronization.STATUS_ROLLED_BACK);
        } finally { TransactionSynchronizationManager.clearSynchronization(); }
        assertEquals(1L,cache.dashboard().getCandidateCount());
        TransactionSynchronizationManager.initSynchronization();
        try {
            cache.invalidateAfterCommit(RecruitmentReadCache.Region.DASHBOARD);
            assertEquals(1L,cache.dashboard().getCandidateCount());TransactionSynchronizationUtils.triggerAfterCommit();
        } finally { TransactionSynchronizationManager.clearSynchronization(); }
        assertEquals(2L,cache.dashboard().getCandidateCount());
    }

    @Test void corruptCacheValueIsRebuiltAndSourceFailureIsNotCached() {
        when(source.dashboard()).thenThrow(new IllegalStateException("dependency failed")).thenReturn(dto(2));
        assertThrows(IllegalStateException.class,cache::dashboard);
        assertEquals(2L,cache.dashboard().getCandidateCount());
        redis.opsForValue().set(key(RecruitmentReadCache.Region.DASHBOARD,"data"),"invalid",Duration.ofSeconds(10));
        assertEquals(2L,cache.dashboard().getCandidateCount());assertTrue(metric("corruptValues")>0);
        verify(source,times(3)).dashboard();
    }

    @Test void databaseBulkheadRejectsAdditionalLoads() throws Exception {
        settings.setEnabled(false);settings.setMaxDbLoads(1);cache=another();
        var entered=new CountDownLatch(1);var release=new CountDownLatch(1);
        when(source.dashboard()).thenAnswer(call->{entered.countDown();release.await(3,TimeUnit.SECONDS);return dto(1);});
        var pool=Executors.newSingleThreadExecutor();
        try {
            var first=pool.submit(cache::dashboard);assertTrue(entered.await(3,TimeUnit.SECONDS));
            assertThrows(RecruitmentReadCache.BusyException.class,cache::jobs);verify(source,never()).jobs();
            release.countDown();first.get(3,TimeUnit.SECONDS);
        } finally { release.countDown();pool.shutdownNow(); }
    }

    @Test void databaseTimeoutIsNotMisclassifiedAsRedisFailureOrRetriedThroughFallback() {
        when(source.dashboard()).thenThrow(new org.springframework.dao.QueryTimeoutException("database timeout")).thenReturn(dto(2));
        assertThrows(org.springframework.dao.QueryTimeoutException.class,cache::dashboard);
        verify(source,times(1)).dashboard();assertEquals(0,metric("redisErrors"));
        assertEquals(2L,cache.dashboard().getCandidateCount());assertEquals(2L,another().dashboard().getCandidateCount());
        verify(source,times(2)).dashboard();assertEquals(0,metric("redisErrors"));
    }

    @Test void redisUnavailableUsesShortLocalFallbackAndCoalescesSourceLoads() {
        var brokenFactory=connection(1);
        try {
            var broken=new StringRedisTemplate(brokenFactory);broken.afterPropertiesSet();
            var isolated=new RecruitmentReadCache(broken,source,new ObjectMapper(),settings);
            when(source.dashboard()).thenReturn(dto(1));assertEquals(1L,isolated.dashboard().getCandidateCount());
            for(int n=0;n<20;n++) assertEquals(1L,isolated.dashboard().getCandidateCount());
            verify(source,times(1)).dashboard();
            assertEquals(20L,((Map<?,?>)isolated.metrics().get("dashboard")).get("fallbackHits"));
        } finally { brokenFactory.destroy(); }
    }
}
