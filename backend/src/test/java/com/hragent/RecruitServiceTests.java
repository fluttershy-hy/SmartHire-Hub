package com.hragent;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.dto.RecruitCreateDTO;
import com.hragent.entity.RecruitJob;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.service.impl.RecruitServiceImpl;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.mock.web.MockMultipartFile;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RecruitServiceTests {

    @Test
    void importsTextJdIntoRecruitJobTable() {
        RecruitJobMapper mapper = mock(RecruitJobMapper.class);
        RecruitServiceImpl service = new RecruitServiceImpl(mapper, new ObjectMapper(), mock(com.hragent.cache.RecruitmentReadCache.class));
        doAnswer(invocation -> {
            RecruitJob job = invocation.getArgument(0);
            job.setId(25L);
            return 1;
        }).when(mapper).insert(any(RecruitJob.class));

        MockMultipartFile file = new MockMultipartFile(
                "file",
                "数据工程师.txt",
                "text/plain",
                "岗位名称：数据工程师\n岗位职责：建设数据处理任务\n必备技能：Python、SQL、Spark\n加分技能：Airflow、Docker".getBytes(StandardCharsets.UTF_8)
        );

        RecruitJob imported = service.importRecruitJob(file);

        assertEquals(25L, imported.getId());
        ArgumentCaptor<RecruitJob> captor = ArgumentCaptor.forClass(RecruitJob.class);
        verify(mapper).insert(captor.capture());
        assertEquals("数据工程师", captor.getValue().getJobTitle());
        assertTrue(captor.getValue().getJobDescription().contains("建设数据处理任务"));
        assertEquals("[\"Python\",\"SQL\",\"Spark\"]", captor.getValue().getRequiredSkills());
        assertEquals("[\"Airflow\",\"Docker\"]", captor.getValue().getPreferredSkills());
    }

    @Test
    void updatesExistingJobInDatabase() {
        RecruitJobMapper mapper = mock(RecruitJobMapper.class);
        RecruitServiceImpl service = new RecruitServiceImpl(mapper, new ObjectMapper(), mock(com.hragent.cache.RecruitmentReadCache.class));
        RecruitJob existing = new RecruitJob();
        existing.setId(8L);
        RecruitJob updated = new RecruitJob();
        updated.setId(8L);
        updated.setJobTitle("更新后的岗位");
        when(mapper.selectById(8L)).thenReturn(existing, updated);

        RecruitCreateDTO dto = new RecruitCreateDTO();
        dto.setJobTitle("更新后的岗位");
        dto.setJobDescription("更新后的 JD 正文");
        dto.setRequiredSkills("Python、SQL");
        dto.setPreferredSkills("Docker");

        RecruitJob result = service.updateRecruitJob(8L, dto);

        ArgumentCaptor<RecruitJob> captor = ArgumentCaptor.forClass(RecruitJob.class);
        verify(mapper).updateById(captor.capture());
        assertEquals(8L, captor.getValue().getId());
        assertEquals("[\"Python\",\"SQL\"]", captor.getValue().getRequiredSkills());
        assertEquals("更新后的岗位", result.getJobTitle());
    }
}
