package com.hragent.service;

import com.hragent.dto.ResumeParseRequestDTO;
import com.hragent.dto.ResumeParseResultDTO;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Parses the text extracted from an uploaded resume inside the Java backend.
 * This keeps the core upload/parse/score path available when no external AI
 * service is running. It records only evidence found in the uploaded text.
 */
@Service
public class LocalResumeParser {
    private static final Map<String, String> SKILL_CATALOG = skillCatalog();
    private static final Pattern PHONE = Pattern.compile("(?<!\\d)(1[3-9]\\d{9})(?!\\d)");
    private static final Pattern EMAIL = Pattern.compile("[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}");

    public ResumeParseResultDTO parse(ResumeParseRequestDTO request) {
        String text = normalize(request.getResumeText());
        List<String> skills = extractSkills(text);

        ResumeParseResultDTO result = new ResumeParseResultDTO();
        result.setCandidateId(request.getCandidateId());
        result.setCandidateName(extractLabeledValue(text, "\u59d3\u540d", "Name", "\u5019\u9009\u4eba"));
        result.setContact(extractContact(text));
        result.setEducation(extractEducation(text));
        result.setSkills(toSkillItems(skills, text));
        result.setProjects(extractProjects(text, skills));
        result.setInternships(extractInternships(text));
        result.setCertificates(extractTaggedItems(text, "\u8bc1\u4e66", "CET", "\u8f6f\u8003"));
        result.setAwards(extractTaggedItems(text, "\u83b7\u5956", "\u5956\u9879", "\u7ade\u8d5b"));
        result.setJdRelatedEvidence(extractJdEvidence(request, skills));
        return result;
    }

    private String normalize(String value) {
        return value == null ? "" : value.replace('\r', '\n').replaceAll("\\n{2,}", "\\n").trim();
    }

    private ResumeParseResultDTO.Contact extractContact(String text) {
        ResumeParseResultDTO.Contact contact = new ResumeParseResultDTO.Contact();
        Matcher phone = PHONE.matcher(text);
        Matcher email = EMAIL.matcher(text);
        contact.setPhone(phone.find() ? phone.group(1) : "");
        contact.setEmail(email.find() ? email.group() : "");
        return contact;
    }

    private List<ResumeParseResultDTO.EducationItem> extractEducation(String text) {
        String degree = firstPresent(text, "\u535a\u58eb", "\u7855\u58eb", "\u7814\u7a76\u751f", "\u672c\u79d1", "\u5927\u4e13", "\u4e13\u79d1");
        String major = extractLabeledValue(text, "\u4e13\u4e1a", "Major");
        String school = extractLabeledValue(text, "\u5b66\u6821", "\u6bd5\u4e1a\u9662\u6821", "\u9662\u6821", "University");
        if (school.isBlank()) {
            for (String line : text.split("\\n")) {
                if (line.contains("\u5927\u5b66") || line.contains("\u5b66\u9662")) {
                    school = clean(line);
                    break;
                }
            }
        }
        if (degree.isBlank() && major.isBlank() && school.isBlank()) return List.of();
        ResumeParseResultDTO.EducationItem item = new ResumeParseResultDTO.EducationItem();
        item.setDegree(degree);
        item.setMajor(major);
        item.setSchool(school);
        return List.of(item);
    }

    private List<ResumeParseResultDTO.SkillItem> toSkillItems(List<String> skills, String text) {
        List<ResumeParseResultDTO.SkillItem> items = new ArrayList<>();
        for (String skill : skills) {
            ResumeParseResultDTO.SkillItem item = new ResumeParseResultDTO.SkillItem();
            item.setName(skill);
            item.setType(SKILL_CATALOG.getOrDefault(skill, "general"));
            item.setEvidence(findEvidenceLine(text, skill));
            items.add(item);
        }
        return items;
    }

    private List<ResumeParseResultDTO.ProjectItem> extractProjects(String text, List<String> skills) {
        List<String> lines = extractSection(text, "\u9879\u76ee\u7ecf\u5386", "\u9879\u76ee\u7ecf\u9a8c", "\u9879\u76ee");
        if (lines.isEmpty()) return List.of();
        ResumeParseResultDTO.ProjectItem item = new ResumeParseResultDTO.ProjectItem();
        item.setName(lines.get(0));
        item.setDescription(String.join(" ", lines).substring(0, Math.min(600, String.join(" ", lines).length())));
        item.setTechnologies(skills);
        item.setResponsibilities(lines.size() > 1 ? lines.subList(1, Math.min(lines.size(), 4)) : List.of());
        item.setEvidence(String.join(" ", lines));
        return List.of(item);
    }

    private List<ResumeParseResultDTO.InternshipItem> extractInternships(String text) {
        List<String> lines = extractSection(text, "\u5b9e\u4e60\u7ecf\u5386", "\u5de5\u4f5c\u7ecf\u5386", "\u5b9e\u8df5\u7ecf\u5386");
        if (lines.isEmpty()) return List.of();
        ResumeParseResultDTO.InternshipItem item = new ResumeParseResultDTO.InternshipItem();
        item.setCompany(lines.get(0));
        item.setPosition(extractLabeledValue(String.join(" ", lines), "\u804c\u4f4d", "\u5c97\u4f4d"));
        item.setDescription(String.join(" ", lines));
        return List.of(item);
    }

    private List<String> extractJdEvidence(ResumeParseRequestDTO request, List<String> skills) {
        String jd = (safe(request.getJobTitle()) + " " + safe(request.getJobDescription())).toLowerCase(Locale.ROOT);
        List<String> evidence = new ArrayList<>();
        for (String skill : skills) if (jd.contains(skill.toLowerCase(Locale.ROOT))) evidence.add(skill);
        return evidence;
    }

    private List<String> extractSkills(String text) {
        String lower = text.toLowerCase(Locale.ROOT);
        LinkedHashSet<String> skills = new LinkedHashSet<>();
        for (String skill : SKILL_CATALOG.keySet()) if (lower.contains(skill.toLowerCase(Locale.ROOT))) skills.add(skill);
        String listedSkills = extractLabeledValue(text, "\u6280\u80fd\u6808", "\u4e13\u4e1a\u6280\u80fd", "\u6280\u80fd", "Skills");
        for (String skill : listedSkills.split("[,\uff0c\u3001;\uff1b/|\\s]+")) if (!skill.isBlank() && skill.length() <= 40) skills.add(skill.trim());
        return new ArrayList<>(skills);
    }

    private List<String> extractSection(String text, String... headings) {
        String[] lines = text.split("\\n");
        boolean collecting = false;
        List<String> result = new ArrayList<>();
        for (String rawLine : lines) {
            String line = clean(rawLine);
            if (line.isBlank()) continue;
            String heading = matchingHeading(line, headings);
            if (!collecting && heading != null) {
                collecting = true;
                String tail = line.substring(heading.length()).replaceFirst("^[\\s:\uff1a—-]+", "").trim();
                if (!tail.isBlank()) result.add(tail);
                continue;
            }
            if (collecting && isSectionHeading(line)) break;
            if (collecting) result.add(line);
            if (result.size() >= 6) break;
        }
        return result;
    }

    private List<String> extractTaggedItems(String text, String... tags) {
        List<String> matches = new ArrayList<>();
        for (String line : text.split("\\n")) if (containsAny(line, tags)) matches.add(clean(line));
        return matches.stream().distinct().limit(5).toList();
    }

    private String extractLabeledValue(String text, String... labels) {
        for (String label : labels) {
            Pattern pattern = Pattern.compile(Pattern.quote(label) + "\\s*[:\uff1a]\\s*([^\\n,\uff0c;\uff1b|]+)", Pattern.CASE_INSENSITIVE);
            Matcher matcher = pattern.matcher(text);
            if (matcher.find()) return clean(matcher.group(1));
        }
        return "";
    }

    private String findEvidenceLine(String text, String term) {
        for (String line : text.split("\\n")) if (line.toLowerCase(Locale.ROOT).contains(term.toLowerCase(Locale.ROOT))) return clean(line);
        return term;
    }

    private boolean isSectionHeading(String value) {
        return startsWithAny(value, "\u6559\u80b2\u7ecf\u5386", "\u6559\u80b2\u80cc\u666f", "\u9879\u76ee\u7ecf\u5386", "\u9879\u76ee\u7ecf\u9a8c", "\u5b9e\u4e60\u7ecf\u5386", "\u5b9e\u4e60\u7ecf\u9a8c", "\u5de5\u4f5c\u7ecf\u5386", "\u5de5\u4f5c\u7ecf\u9a8c", "\u6280\u80fd", "\u8bc1\u4e66", "\u83b7\u5956", "\u6c42\u804c\u610f\u5411");
    }
    private String matchingHeading(String value, String... headings) {
        for (String heading : headings) if (value.startsWith(heading)) return heading;
        return null;
    }
    private boolean startsWithAny(String value, String... terms) { for (String term : terms) if (value.startsWith(term)) return true; return false; }
    private boolean containsAny(String value, String... terms) { for (String term : terms) if (value.contains(term)) return true; return false; }
    private String firstPresent(String text, String... values) { for (String value : values) if (text.contains(value)) return "\u7814\u7a76\u751f".equals(value) ? "\u7855\u58eb" : value; return ""; }
    private String clean(String value) { return value == null ? "" : value.replaceAll("^[\\s*·\\-•\\d.、]+", "").trim(); }
    private String safe(String value) { return value == null ? "" : value; }

    private static Map<String, String> skillCatalog() {
        Map<String, String> catalog = new LinkedHashMap<>();
        catalog.put("Python", "programming"); catalog.put("Java", "programming"); catalog.put("SQL", "database");
        catalog.put("MySQL", "database"); catalog.put("Redis", "database"); catalog.put("Spring Boot", "backend");
        catalog.put("FastAPI", "backend"); catalog.put("Vue", "frontend"); catalog.put("Vue3", "frontend");
        catalog.put("TypeScript", "frontend"); catalog.put("JavaScript", "frontend"); catalog.put("React", "frontend");
        catalog.put("RAG", "ai"); catalog.put("LangGraph", "ai"); catalog.put("LangChain", "ai");
        catalog.put("Docker", "devops"); catalog.put("Git", "engineering"); catalog.put("Linux", "devops");
        return catalog;
    }
}
