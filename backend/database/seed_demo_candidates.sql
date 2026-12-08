-- Development/demo data only. Run this after selecting the hr-agent database.
-- It never drops or truncates tables. Each existing recruit_job will have at
-- least three candidates after the script finishes.

START TRANSACTION;

CREATE TEMPORARY TABLE demo_candidate_templates (
    sequence_no INT PRIMARY KEY,
    label VARCHAR(20) NOT NULL
);

INSERT INTO demo_candidate_templates (sequence_no, label) VALUES
    (1, '高匹配'),
    (2, '待复核'),
    (3, '潜力型');

CREATE TEMPORARY TABLE demo_job_deficits AS
SELECT
    job.id AS job_id,
    job.job_title,
    job.required_skills,
    GREATEST(0, 3 - COUNT(candidate.id)) AS missing_count
FROM recruit_job AS job
LEFT JOIN candidate ON candidate.job_id = job.id
GROUP BY job.id, job.job_title, job.required_skills;

-- Only add the shortfall. Existing candidates are kept untouched.
INSERT INTO candidate (
    name, phone, email, job_id, resume_file_url, raw_resume_text, created_time, updated_time
)
SELECT
    CONCAT('演示候选人-', deficit.job_id, '-', template.label),
    NULL,
    CONCAT('demo-candidate-', deficit.job_id, '-', template.sequence_no, '@example.com'),
    deficit.job_id,
    CONCAT('demo-candidate-', deficit.job_id, '-', template.sequence_no, '.txt'),
    CONCAT(
        '【演示数据】应聘 ', deficit.job_title,
        '。已完成相关课程与项目实践，掌握岗位所需技能：',
        COALESCE(deficit.required_skills, '待面试确认')
    ),
    NOW(),
    NOW()
FROM demo_job_deficits AS deficit
JOIN demo_candidate_templates AS template ON template.sequence_no <= deficit.missing_count
WHERE NOT EXISTS (
    SELECT 1
    FROM candidate AS existing_candidate
    WHERE existing_candidate.email = CONCAT('demo-candidate-', deficit.job_id, '-', template.sequence_no, '@example.com')
);

-- Add resume evidence so interview-question generation has material to use.
INSERT INTO resume_profile (
    candidate_id, education_json, skills_json, projects_json, internships_json,
    certificates_json, awards_json, jd_related_evidence_json, created_time, updated_time
)
SELECT
    candidate.id,
    JSON_ARRAY('本科'),
    JSON_ARRAY(COALESCE(job.required_skills, '岗位核心技能待确认')),
    JSON_ARRAY(CONCAT(job.job_title, ' 实战项目：负责需求分析、核心功能开发与验收')),
    JSON_ARRAY('参与团队协作、代码评审和问题排查'),
    JSON_ARRAY(),
    JSON_ARRAY(),
    JSON_ARRAY(CONCAT('简历包含 ', COALESCE(job.required_skills, '岗位相关'), ' 能力证据')),
    NOW(),
    NOW()
FROM candidate
JOIN recruit_job AS job ON job.id = candidate.job_id
WHERE candidate.email LIKE 'demo-candidate-%@example.com'
  AND NOT EXISTS (
      SELECT 1 FROM resume_profile WHERE resume_profile.candidate_id = candidate.id
  );

-- Give the three demo profiles distinct outcomes for sorting and workflow demos.
INSERT INTO resume_score (
    candidate_id, job_id, skill_score, project_score, experience_score, education_score,
    bonus_score, deduction_score, final_score, screening_status, created_time, updated_time
)
SELECT
    candidate.id,
    candidate.job_id,
    CASE demo_rank WHEN '1' THEN 92 WHEN '2' THEN 76 ELSE 62 END,
    CASE demo_rank WHEN '1' THEN 90 WHEN '2' THEN 72 ELSE 58 END,
    CASE demo_rank WHEN '1' THEN 86 WHEN '2' THEN 68 ELSE 55 END,
    CASE demo_rank WHEN '1' THEN 85 WHEN '2' THEN 78 ELSE 70 END,
    CASE demo_rank WHEN '1' THEN 4 WHEN '2' THEN 2 ELSE 0 END,
    CASE demo_rank WHEN '3' THEN 3 ELSE 0 END,
    CASE demo_rank WHEN '1' THEN 90.5 WHEN '2' THEN 74.0 ELSE 60.5 END,
    CASE demo_rank WHEN '1' THEN 'RECOMMENDED' WHEN '2' THEN 'PENDING_REVIEW' ELSE 'NOT_RECOMMENDED' END,
    NOW(),
    NOW()
FROM (
    SELECT
        candidate.*,
        SUBSTRING_INDEX(SUBSTRING_INDEX(candidate.email, '@', 1), '-', -1) AS demo_rank
    FROM candidate
    WHERE candidate.email LIKE 'demo-candidate-%@example.com'
) AS candidate
WHERE NOT EXISTS (
    SELECT 1 FROM resume_score WHERE resume_score.candidate_id = candidate.id
);

INSERT INTO resume_recommendation (
    candidate_id, job_id, recommendation_reason, risk_notes_json,
    interview_suggestions_json, created_time, updated_time
)
SELECT
    candidate.id,
    candidate.job_id,
    CASE demo_rank
        WHEN '1' THEN '核心技能和项目经历与岗位高度匹配，建议优先安排面试。'
        WHEN '2' THEN '具备基础技能，建议围绕项目深度和岗位关键技能进一步复核。'
        ELSE '基础能力可培养，但关键技能证据不足，建议在面试中重点验证。'
    END,
    CASE demo_rank
        WHEN '1' THEN JSON_ARRAY('核实项目个人贡献和复杂场景处理能力')
        WHEN '2' THEN JSON_ARRAY('核实项目深度、技术选型和学习路径')
        ELSE JSON_ARRAY('核实关键技能掌握程度和岗位适配意愿')
    END,
    JSON_ARRAY('结合候选人项目经历追问职责、问题排查与协作方式'),
    NOW(),
    NOW()
FROM (
    SELECT
        candidate.*,
        SUBSTRING_INDEX(SUBSTRING_INDEX(candidate.email, '@', 1), '-', -1) AS demo_rank
    FROM candidate
    WHERE candidate.email LIKE 'demo-candidate-%@example.com'
) AS candidate
WHERE NOT EXISTS (
    SELECT 1
    FROM resume_recommendation
    WHERE resume_recommendation.candidate_id = candidate.id
);

DROP TEMPORARY TABLE demo_job_deficits;
DROP TEMPORARY TABLE demo_candidate_templates;

COMMIT;

SELECT
    job.id AS job_id,
    job.job_title,
    COUNT(candidate.id) AS candidate_count
FROM recruit_job AS job
LEFT JOIN candidate ON candidate.job_id = job.id
GROUP BY job.id, job.job_title
ORDER BY job.id;
