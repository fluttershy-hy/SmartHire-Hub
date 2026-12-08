-- Development/demo interview data. Run after the hr_agent schema is available.
-- This script is additive and idempotent: it does not delete or overwrite
-- existing business records.

START TRANSACTION;

-- Three scored candidates per existing job keep the recruitment pages populated.
CREATE TEMPORARY TABLE demo_interview_candidate_templates (
    sequence_no INT PRIMARY KEY,
    label VARCHAR(20) NOT NULL,
    score DECIMAL(5, 1) NOT NULL,
    status VARCHAR(30) NOT NULL
);

INSERT INTO demo_interview_candidate_templates (sequence_no, label, score, status) VALUES
    (1, '重点推荐', 91.5, 'RECOMMENDED'),
    (2, '建议复试', 82.0, 'PENDING_REVIEW'),
    (3, '潜力候选', 73.5, 'PENDING_REVIEW');

INSERT INTO candidate (
    name, phone, email, job_id, resume_file_url, raw_resume_text, created_time, updated_time
)
SELECT
    CONCAT('演示候选人-', job.id, '-', template.label),
    CONCAT('139000', LPAD(job.id * 10 + template.sequence_no, 5, '0')),
    CONCAT('interview-demo-', job.id, '-', template.sequence_no, '@example.com'),
    job.id,
    CONCAT('interview-demo-', job.id, '-', template.sequence_no, '.txt'),
    CONCAT('应聘 ', job.job_title, '。具备岗位相关课程、项目实践和团队协作经历；核心技能：',
           COALESCE(job.required_skills, '待在面试中进一步确认')),
    NOW(),
    NOW()
FROM recruit_job AS job
CROSS JOIN demo_interview_candidate_templates AS template
WHERE NOT EXISTS (
    SELECT 1
    FROM candidate AS existing_candidate
    WHERE existing_candidate.email = CONCAT('interview-demo-', job.id, '-', template.sequence_no, '@example.com')
);

INSERT INTO resume_profile (
    candidate_id, education_json, skills_json, projects_json, internships_json,
    certificates_json, awards_json, jd_related_evidence_json, created_time, updated_time
)
SELECT
    candidate.id,
    JSON_ARRAY('本科'),
    JSON_ARRAY(COALESCE(job.required_skills, '岗位核心技能')),
    JSON_ARRAY(CONCAT(job.job_title, ' 实战项目：负责需求拆解、核心功能开发与联调验收')),
    JSON_ARRAY('参与敏捷迭代、代码评审和问题排查'),
    JSON_ARRAY(),
    JSON_ARRAY(),
    JSON_ARRAY(CONCAT('简历包含 ', COALESCE(job.required_skills, '岗位相关'), ' 能力证据')),
    NOW(),
    NOW()
FROM candidate
JOIN recruit_job AS job ON job.id = candidate.job_id
WHERE candidate.email LIKE 'interview-demo-%@example.com'
  AND NOT EXISTS (
      SELECT 1 FROM resume_profile WHERE resume_profile.candidate_id = candidate.id
  );

INSERT INTO resume_score (
    candidate_id, job_id, skill_score, project_score, experience_score, education_score,
    bonus_score, deduction_score, final_score, screening_status, created_time, updated_time
)
SELECT
    candidate.id,
    candidate.job_id,
    template.score,
    template.score - 3,
    template.score - 8,
    85,
    3,
    0,
    template.score,
    template.status,
    NOW(),
    NOW()
FROM candidate
JOIN demo_interview_candidate_templates AS template
    ON candidate.email = CONCAT('interview-demo-', candidate.job_id, '-', template.sequence_no, '@example.com')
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
    CONCAT('与岗位要求匹配度良好，建议结合项目经历安排结构化面试。'),
    JSON_ARRAY('重点核实项目中的个人贡献和关键技术细节'),
    JSON_ARRAY('围绕项目职责、问题排查和团队协作继续追问'),
    NOW(),
    NOW()
FROM candidate
WHERE candidate.email LIKE 'interview-demo-%@example.com'
  AND NOT EXISTS (
      SELECT 1 FROM resume_recommendation WHERE resume_recommendation.candidate_id = candidate.id
  );

-- Interviewer accounts are demo-only and use the same password convention as
-- the repository's existing sample accounts.
INSERT INTO sys_user (username, password, name, department, role, manager_id, create_time)
VALUES
    ('hr_li', '123456', '李敏', '人力资源部', 'hr', NULL, NOW()),
    ('hr_zhou', '123456', '周宁', '人力资源部', 'hr', NULL, NOW()),
    ('tech_lead_wang', '123456', '王凯', '研发部', 'manager', NULL, NOW()),
    ('ai_lead_chen', '123456', '陈果', '智能平台主管', 'manager', NULL, NOW())
ON DUPLICATE KEY UPDATE
    name = VALUES(name), department = VALUES(department), role = VALUES(role);

INSERT INTO interview_room (room_name, created_time, updated_time)
SELECT room_name, NOW(), NOW()
FROM (
    SELECT '面试室 A-302' AS room_name UNION ALL
    SELECT '面试室 B-501' UNION ALL
    SELECT '视频面试室' UNION ALL
    SELECT '协作面谈室'
) AS demo_rooms
WHERE NOT EXISTS (
    SELECT 1 FROM interview_room WHERE interview_room.room_name = demo_rooms.room_name
);

CREATE TEMPORARY TABLE demo_interview_dates (
    available_date DATE PRIMARY KEY
);

INSERT INTO demo_interview_dates (available_date) VALUES
    (CURDATE() + INTERVAL 1 DAY), (CURDATE() + INTERVAL 2 DAY),
    (CURDATE() + INTERVAL 3 DAY), (CURDATE() + INTERVAL 4 DAY),
    (CURDATE() + INTERVAL 5 DAY), (CURDATE() + INTERVAL 6 DAY),
    (CURDATE() + INTERVAL 7 DAY);

CREATE TEMPORARY TABLE demo_interview_windows (
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    PRIMARY KEY (start_time)
);

INSERT INTO demo_interview_windows (start_time, end_time) VALUES
    ('09:00:00', '12:00:00'),
    ('14:00:00', '18:00:00');

INSERT INTO interviewer_availability (
    interviewer_id, available_date, start_time, end_time, created_time, updated_time
)
SELECT
    interviewer.id,
    demo_interview_dates.available_date,
    demo_interview_windows.start_time,
    demo_interview_windows.end_time,
    NOW(),
    NOW()
FROM sys_user AS interviewer
CROSS JOIN demo_interview_dates
CROSS JOIN demo_interview_windows
WHERE interviewer.username IN ('hr_li', 'hr_zhou', 'tech_lead_wang', 'ai_lead_chen')
  AND NOT EXISTS (
      SELECT 1
      FROM interviewer_availability AS existing_availability
      WHERE existing_availability.interviewer_id = interviewer.id
        AND existing_availability.available_date = demo_interview_dates.available_date
        AND existing_availability.start_time = demo_interview_windows.start_time
        AND existing_availability.end_time = demo_interview_windows.end_time
  );

-- One visible schedule for each demo candidate template makes the schedule
-- list non-empty for every job while keeping people and rooms conflict-free.
CREATE TEMPORARY TABLE demo_schedule_templates (
    sequence_no INT PRIMARY KEY,
    interviewer_username VARCHAR(50) NOT NULL,
    room_name VARCHAR(100) NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL
);

INSERT INTO demo_schedule_templates VALUES
    (1, 'hr_li', '面试室 A-302', '09:00:00', '10:00:00'),
    (2, 'tech_lead_wang', '面试室 B-501', '10:30:00', '11:30:00'),
    (3, 'ai_lead_chen', '视频面试室', '14:00:00', '15:00:00');

INSERT INTO interview_schedule (
    candidate_id, job_id, interviewer_id, room_id, interview_date,
    start_time, end_time, duration_minutes, status, created_time, updated_time
)
SELECT
    candidate.id,
    candidate.job_id,
    interviewer.id,
    room.id,
    CURDATE() + INTERVAL candidate.job_id DAY,
    template.start_time,
    template.end_time,
    60,
    'SCHEDULED',
    NOW(),
    NOW()
FROM candidate
JOIN demo_interview_candidate_templates AS candidate_template
    ON candidate.email = CONCAT('interview-demo-', candidate.job_id, '-', candidate_template.sequence_no, '@example.com')
JOIN demo_schedule_templates AS template ON template.sequence_no = candidate_template.sequence_no
JOIN sys_user AS interviewer ON interviewer.username = template.interviewer_username
JOIN interview_room AS room ON room.room_name = template.room_name
WHERE NOT EXISTS (
    SELECT 1
    FROM interview_schedule AS existing_schedule
    WHERE existing_schedule.candidate_id = candidate.id
      AND existing_schedule.interview_date = CURDATE() + INTERVAL candidate.job_id DAY
      AND existing_schedule.start_time = template.start_time
      AND existing_schedule.status = 'SCHEDULED'
);

DROP TEMPORARY TABLE demo_schedule_templates;
DROP TEMPORARY TABLE demo_interview_windows;
DROP TEMPORARY TABLE demo_interview_dates;
DROP TEMPORARY TABLE demo_interview_candidate_templates;

COMMIT;

SELECT 'candidates' AS data_type, COUNT(*) AS total
FROM candidate WHERE email LIKE 'interview-demo-%@example.com'
UNION ALL
SELECT 'interviewers', COUNT(*)
FROM sys_user WHERE username IN ('hr_li', 'hr_zhou', 'tech_lead_wang', 'ai_lead_chen')
UNION ALL
SELECT 'rooms', COUNT(*)
FROM interview_room WHERE room_name IN ('面试室 A-302', '面试室 B-501', '视频面试室', '协作面谈室')
UNION ALL
SELECT 'schedules', COUNT(*)
FROM interview_schedule
WHERE candidate_id IN (SELECT id FROM candidate WHERE email LIKE 'interview-demo-%@example.com');
