package com.hragent;

import com.hragent.dto.ResumeParseRequestDTO;
import com.hragent.dto.ResumeParseResultDTO;
import com.hragent.service.LocalResumeParser;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class LocalResumeParserTests {

    private final LocalResumeParser parser = new LocalResumeParser();

    @Test
    void extractsStructuredEvidenceFromUploadedResumeText() {
        ResumeParseRequestDTO request = new ResumeParseRequestDTO();
        request.setCandidateId(12L);
        request.setJobTitle("AI application intern");
        request.setJobDescription("Python FastAPI RAG LangGraph");
        request.setResumeText("\u59d3\u540d\uff1a\u674e\u56db\n\u90ae\u7bb1\uff1alisi@example.com\n\u624b\u673a\uff1a13812345678\n"
                + "\u6b66\u6c49\u5927\u5b66 \u8ba1\u7b97\u673a\u79d1\u5b66\u4e0e\u6280\u672f \u672c\u79d1\n"
                + "\u6280\u80fd\u6808\uff1aPython\u3001FastAPI\u3001RAG\u3001LangGraph\n"
                + "\u9879\u76ee\u7ecf\u5386\uff1a\u4f01\u4e1a\u77e5\u8bc6\u5e93\u95ee\u7b54\n\u8d1f\u8d23\u68c0\u7d22\u6d41\u7a0b\u4e0e\u63a5\u53e3\u5f00\u53d1");

        ResumeParseResultDTO result = parser.parse(request);

        assertThat(result.getCandidateId()).isEqualTo(12L);
        assertThat(result.getCandidateName()).isEqualTo("\u674e\u56db");
        assertThat(result.getContact().getPhone()).isEqualTo("13812345678");
        assertThat(result.getContact().getEmail()).isEqualTo("lisi@example.com");
        assertThat(result.getSkills()).extracting(ResumeParseResultDTO.SkillItem::getName)
                .contains("Python", "FastAPI", "RAG", "LangGraph");
        assertThat(result.getProjects()).isNotEmpty();
        assertThat(result.getJdRelatedEvidence()).contains("Python", "FastAPI", "RAG", "LangGraph");
    }

    @Test
    void keepsInlineProjectAndInternshipContentWithoutColonHeadings() {
        ResumeParseRequestDTO request = new ResumeParseRequestDTO();
        request.setCandidateId(13L);
        request.setResumeText("\u59d3\u540d\uff1a\u738b\u4e94\n\u6280\u80fd\u6808\uff1aJava\u3001SpringBoot\u3001MySQL\n"
                + "\u9879\u76ee\u7ecf\u5386 \u62db\u8058\u7ba1\u7406\u5e73\u53f0\uff0c\u8d1f\u8d23 Spring Boot \u63a5\u53e3\u4e0e MySQL \u67e5\u8be2\u4f18\u5316\n"
                + "\u5b9e\u4e60\u7ecf\u5386 \u67d0\u79d1\u6280\u516c\u53f8\u540e\u7aef\u5b9e\u4e60\uff0c\u53c2\u4e0e\u63a5\u53e3\u5f00\u53d1\u548c\u8054\u8c03");

        ResumeParseResultDTO result = parser.parse(request);

        assertThat(result.getProjects()).isNotEmpty();
        assertThat(result.getProjects().get(0).getName()).contains("\u62db\u8058\u7ba1\u7406\u5e73\u53f0");
        assertThat(result.getInternships()).isNotEmpty();
        assertThat(result.getInternships().get(0).getCompany()).contains("\u67d0\u79d1\u6280\u516c\u53f8");
    }
}
