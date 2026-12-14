package com.hragent.service.impl;

import com.hragent.cache.RecruitmentReadCache;
import com.hragent.cache.RecruitmentReadCache.Region;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.dto.RecruitCreateDTO;
import com.hragent.entity.RecruitJob;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.service.RecruitService;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.text.PDFTextStripper;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

@Service
public class RecruitServiceImpl implements RecruitService {

    private final RecruitJobMapper recruitJobMapper;
    private final ObjectMapper objectMapper;
    private final RecruitmentReadCache cache;

    public RecruitServiceImpl(RecruitJobMapper recruitJobMapper, ObjectMapper objectMapper, RecruitmentReadCache cache) {
        this.cache=cache;
        this.recruitJobMapper = recruitJobMapper;
        this.objectMapper = objectMapper;
    }

    @Override
    @org.springframework.transaction.annotation.Transactional
    public RecruitJob createRecruitJob(RecruitCreateDTO recruitCreateDTO) {
        RecruitJob recruitJob = toRecruitJob(recruitCreateDTO);
        recruitJobMapper.insert(recruitJob);
        cache.invalidateAfterCommit(Region.JOBS, Region.DASHBOARD);
        return recruitJob;
    }

    @Override
    @org.springframework.transaction.annotation.Transactional
    public RecruitJob updateRecruitJob(Long jobId, RecruitCreateDTO recruitCreateDTO) {
        if (jobId == null) {
            throw new RuntimeException("岗位 ID 不能为空");
        }
        if (recruitJobMapper.selectById(jobId) == null) {
            throw new RuntimeException("招聘岗位不存在");
        }

        RecruitJob recruitJob = toRecruitJob(recruitCreateDTO);
        recruitJob.setId(jobId);
        recruitJobMapper.updateById(recruitJob);
        cache.invalidateAfterCommit(Region.JOBS, Region.DASHBOARD);
        return recruitJobMapper.selectById(jobId);
    }

    @Override
    public RecruitJob importRecruitJob(MultipartFile file) {
        if (file == null || file.isEmpty()) {
            throw new RuntimeException("请选择非空的岗位 JD 文件");
        }

        String fileName = file.getOriginalFilename() == null ? "岗位JD" : file.getOriginalFilename();
        String text = extractText(file, fileName);
        if (text.isBlank()) {
            throw new RuntimeException("未能从岗位 JD 文件中提取有效文本");
        }

        RecruitCreateDTO dto = new RecruitCreateDTO();
        dto.setJobTitle(extractJobTitle(text, fileName));
        dto.setJobDescription(text.trim());
        dto.setRequiredSkills(toJson(extractSkills(text, "必备技能", "任职要求", "职位要求", "技能要求")));
        dto.setPreferredSkills(toJson(extractSkills(text, "加分技能", "优先条件", "优先技能", "加分项")));
        return createRecruitJob(dto);
    }

    @Override
    public List<RecruitJob> listRecruitJobs() {
        return cache.jobs();
    }

    private RecruitJob toRecruitJob(RecruitCreateDTO dto) {
        if (dto == null) {
            throw new RuntimeException("岗位信息不能为空");
        }
        String title = dto.getJobTitle() == null ? "" : dto.getJobTitle().trim();
        String description = dto.getJobDescription() == null ? "" : dto.getJobDescription().trim();
        if (title.isEmpty()) {
            throw new RuntimeException("岗位名称不能为空");
        }
        if (description.isEmpty()) {
            throw new RuntimeException("岗位描述不能为空");
        }

        RecruitJob recruitJob = new RecruitJob();
        recruitJob.setJobTitle(title);
        recruitJob.setJobDescription(description);
        recruitJob.setRequiredSkills(normalizeJsonArray(dto.getRequiredSkills()));
        recruitJob.setPreferredSkills(normalizeJsonArray(dto.getPreferredSkills()));
        return recruitJob;
    }

    private String normalizeJsonArray(String value) {
        if (value == null || value.isBlank()) {
            return "[]";
        }
        try {
            List<String> skills = objectMapper.readValue(value,
                    objectMapper.getTypeFactory().constructCollectionType(List.class, String.class));
            return toJson(skills);
        } catch (Exception ignored) {
            return toJson(Arrays.stream(value.split("[,，、\\n]"))
                    .map(String::trim)
                    .filter(item -> !item.isEmpty())
                    .toList());
        }
    }

    private String extractText(MultipartFile file, String fileName) {
        String suffix = fileName.contains(".")
                ? fileName.substring(fileName.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT)
                : "";
        try {
            return switch (suffix) {
                case "txt", "md" -> new String(file.getBytes(), StandardCharsets.UTF_8);
                case "pdf" -> extractPdfText(file);
                case "docx" -> extractDocxText(file);
                default -> throw new RuntimeException("仅支持 PDF、DOCX、TXT、MD 格式的岗位 JD 文件");
            };
        } catch (IOException exception) {
            throw new RuntimeException("读取岗位 JD 文件失败", exception);
        }
    }

    private String extractPdfText(MultipartFile file) throws IOException {
        try (PDDocument document = PDDocument.load(file.getBytes())) {
            return new PDFTextStripper().getText(document);
        }
    }

    private String extractDocxText(MultipartFile file) throws IOException {
        try (ZipInputStream zip = new ZipInputStream(file.getInputStream())) {
            ZipEntry entry;
            while ((entry = zip.getNextEntry()) != null) {
                if ("word/document.xml".equals(entry.getName())) {
                    String xml = new String(zip.readAllBytes(), StandardCharsets.UTF_8);
                    return xml.replace("</w:p>", "\n")
                            .replaceAll("<[^>]+>", "")
                            .replace("&amp;", "&")
                            .replace("&lt;", "<")
                            .replace("&gt;", ">")
                            .replace("&#39;", "'");
                }
            }
        }
        throw new RuntimeException("DOCX 文件不包含可读取的正文");
    }

    private String extractJobTitle(String text, String fileName) {
        Matcher matcher = Pattern.compile("(?im)^(?:岗位名称|职位名称|职位|岗位|job\\s*title)\\s*[:：]\\s*(.+)$").matcher(text);
        if (matcher.find() && !matcher.group(1).trim().isEmpty()) {
            return matcher.group(1).trim();
        }
        for (String line : text.split("\\R")) {
            String candidate = line.replaceFirst("^[#\\-*\\s]+", "").trim();
            if (!candidate.isEmpty() && candidate.length() <= 80 && !candidate.matches(".*[:：]$")) {
                return candidate;
            }
        }
        return fileName.replaceFirst("\\.[^.]+$", "").trim();
    }

    private List<String> extractSkills(String text, String... headings) {
        List<String> skills = new ArrayList<>();
        Pattern headingPattern = Pattern.compile("(?i)(" + String.join("|", headings) + ")\\s*[:：]?");
        for (String line : text.split("\\R")) {
            Matcher matcher = headingPattern.matcher(line);
            if (matcher.find()) {
                String tail = line.substring(matcher.end()).trim();
                if (!tail.isEmpty()) {
                    skills.addAll(Arrays.stream(tail.split("[,，、；;\\s]+"))
                            .map(String::trim)
                            .filter(item -> !item.isEmpty() && item.length() <= 40)
                            .toList());
                }
            }
        }
        return skills.stream().distinct().toList();
    }

    private String toJson(List<String> values) {
        try {
            return objectMapper.writeValueAsString(values == null ? List.of() : values);
        } catch (JsonProcessingException exception) {
            throw new RuntimeException("岗位技能字段序列化失败", exception);
        }
    }
}
