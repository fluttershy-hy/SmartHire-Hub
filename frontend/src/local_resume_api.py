from __future__ import annotations

import hashlib
import re
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

try:
    from src.api_client import ApiResult, BackendAPIError, _api_error, _backend_request, _friendly_error, _request, _sanitize_sensitive, _unwrap_result, logger, requests
except ModuleNotFoundError:
    from frontend.src.api_client import ApiResult, BackendAPIError, _api_error, _backend_request, _friendly_error, _request, _sanitize_sensitive, _unwrap_result, logger, requests

try:
    from src.demo_agent_adapter import analyze_resume_match
    from src.local_storage import append_jsonl_records, load_json_list, local_storage_error, write_json_file
    from src.normalizers import normalize_text_list as _normalize_text_list
    from src.resume_api import ALLOWED_UPLOAD_EXTENSIONS, MAX_UPLOAD_BYTES
except ModuleNotFoundError:
    from frontend.src.demo_agent_adapter import analyze_resume_match
    from frontend.src.local_storage import append_jsonl_records, load_json_list, local_storage_error, write_json_file
    from frontend.src.normalizers import normalize_text_list as _normalize_text_list
    from frontend.src.resume_api import ALLOWED_UPLOAD_EXTENSIONS, MAX_UPLOAD_BYTES


PROJECT_ROOT = Path(__file__).resolve().parents[2]
UPLOAD_TARGETS = {
    "企业制度文档": "policies",
    "岗位 JD": "job_descriptions",
    "候选人简历": "resumes",
}
PARSED_RESUME_DATA_PATH = PROJECT_ROOT / "data" / "parsed_resumes.json"


def upload_files(
    files: list[Any],
    upload_type: str,
    user_id: str = "u001",
    user_role: str = "employee",
    target_position: str = "",
    storage_root: Path | None = None,
    parsed_resume_data_path: Path | None = None,
) -> dict:
    target_key = UPLOAD_TARGETS.get(upload_type)
    if not target_key:
        return {
            "ok": False,
            "message": f"不支持的上传类型：{upload_type}",
            "files": [],
            "errors": [{"file_name": "", "error": "unsupported_upload_type"}],
        }

    root = storage_root or PROJECT_ROOT / "data" / "uploads"
    target_dir = root / target_key
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return {
            "ok": False,
            "message": _friendly_error(),
            "files": [],
            "errors": [local_storage_error(str(target_dir), "upload_directory_unavailable", exc)],
            "storage_root": str(root),
        }

    saved_files = []
    errors = []
    uploaded_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for file in files:
        file_name = _safe_file_name(getattr(file, "name", "uploaded_file"))
        suffix = Path(file_name).suffix.lower()
        if suffix not in ALLOWED_UPLOAD_EXTENSIONS:
            errors.append({"file_name": file_name, "error": f"不支持的文件类型：{suffix or '无扩展名'}"})
            continue

        try:
            content = file.getvalue()
        except Exception as exc:
            logger.warning("Uploaded file read failed for %s: %s", file_name, exc.__class__.__name__)
            errors.append({"file_name": file_name, "error": "file_read_failed", "message": _friendly_error()})
            continue
        if len(content) > MAX_UPLOAD_BYTES:
            errors.append({"file_name": file_name, "error": "文件超过 25MB 限制"})
            continue

        digest = hashlib.sha256(content).hexdigest()
        saved_name = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{digest[:10]}_{file_name}"
        saved_path = target_dir / saved_name
        try:
            saved_path.write_bytes(content)
        except OSError as exc:
            errors.append(local_storage_error(file_name, "file_save_failed", exc))
            continue

        record = {
            "file_name": file_name,
            "saved_name": saved_name,
            "upload_type": upload_type,
            "target_position": target_position,
            "size_bytes": len(content),
            "sha256": digest,
            "saved_path": str(saved_path),
            "uploaded_by": user_id,
            "user_role": user_role,
            "uploaded_at": uploaded_at,
            "status": "saved",
        }
        if target_key == "resumes":
            try:
                record["parsed_resume"] = parse_candidate_resume(file_name, content, target_position)
            except Exception as exc:
                logger.warning("Uploaded resume parse failed for %s: %s", file_name, exc.__class__.__name__)
                errors.append({"file_name": file_name, "error": "file_parse_failed", "message": _friendly_error()})
                continue

            record["resume_analysis"] = _analyze_uploaded_resume(record["parsed_resume"])
            parsed_resume_error = _append_parsed_resume(record["parsed_resume"], parsed_resume_data_path)
            if not parsed_resume_error.get("ok", True):
                errors.append({"file_name": file_name, **parsed_resume_error})
        saved_files.append(record)

    errors.extend(_append_upload_metadata(root / "metadata.jsonl", saved_files))

    result = {
        "ok": bool(saved_files) and not errors,
        "message": f"已保存 {len(saved_files)} 个文件" + (f"，{len(errors)} 个失败" if errors else ""),
        "files": saved_files,
        "errors": errors,
        "storage_root": str(root),
    }
    if target_key == "resumes":
        result["candidate_ranking"] = rank_uploaded_candidates(saved_files)
        result["target_position"] = target_position
    return result


def parse_candidate_resume(file_name: str, content: bytes, target_position: str = "") -> dict:
    text_result = _extract_resume_text(file_name, content)
    text = text_result.get("text", "")
    parsed = _parse_resume_text(text, target_position)
    resume_id = hashlib.sha256(content).hexdigest()[:16]
    return {
        "id": f"RES-{resume_id}",
        "file_name": file_name,
        "file_type": Path(file_name).suffix.lower().lstrip(".") or "unknown",
        "parse_status": text_result.get("status", "parsed"),
        "parse_message": text_result.get("message", ""),
        "raw_text_preview": text[:1200],
        "name": parsed["name"],
        "education": parsed["education"],
        "major": parsed["major"],
        "school": parsed["school"],
        "skills": parsed["skills"],
        "projects": parsed["projects"],
        "internships": parsed["internships"],
        "certificates": parsed["certificates"],
        "competitions": parsed["competitions"],
        "target_position": parsed["target_position"],
        "contact": parsed["contact"],
        "parsed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def rank_uploaded_candidates(files: list[dict], top_n: int | None = None) -> list[dict]:
    ranked = []
    for item in files:
        parsed = item.get("parsed_resume") or {}
        analysis = item.get("resume_analysis") or {}
        if not parsed or not analysis:
            continue
        position_match = analysis.get("position_match") or {}
        score = float(position_match.get("score") or analysis.get("score") or 0)
        ranked.append(
            {
                "rank": 0,
                "candidate_id": parsed.get("id", ""),
                "name": parsed.get("name") or Path(item.get("file_name", "")).stem,
                "file_name": item.get("file_name", ""),
                "target_position": parsed.get("target_position") or item.get("target_position", ""),
                "match_score": score,
                "match_level": position_match.get("level", "待评估"),
                "recommended_for_interview": bool(analysis.get("recommended_for_interview")),
                "education": parsed.get("education", ""),
                "major": parsed.get("major", ""),
                "school": parsed.get("school", ""),
                "skills": parsed.get("skills", []),
                "projects": parsed.get("projects", []),
                "internships": parsed.get("internships", []),
                "contact": parsed.get("contact", {}),
                "strengths": analysis.get("strengths", []),
                "risks": analysis.get("risks", []),
                "interview_questions": analysis.get("interview_questions", []),
                "interview_question_sets": analysis.get("interview_question_sets", {}),
            }
        )

    ranked.sort(
        key=lambda item: (
            item["match_score"],
            item["recommended_for_interview"],
            len(item.get("skills", [])),
        ),
        reverse=True,
    )
    for index, item in enumerate(ranked, start=1):
        item["rank"] = index
    return ranked[:top_n] if top_n else ranked


def _safe_file_name(file_name: str) -> str:
    name = Path(file_name).name.strip() or "uploaded_file"
    return re.sub(r"[^0-9A-Za-z\u4e00-\u9fff._ -]+", "_", name)


def _append_upload_metadata(metadata_path: Path, records: list[dict]) -> list[dict]:
    return append_jsonl_records(metadata_path, records)


def _append_parsed_resume(parsed_resume: dict, data_path: Path | None = None) -> dict:
    path = data_path or PARSED_RESUME_DATA_PATH
    existing = _load_parsed_resumes(path)
    existing = [item for item in existing if item.get("id") != parsed_resume.get("id")]
    existing.append(parsed_resume)
    return write_json_file(path, existing, "parsed_resume_write_failed")


def _load_parsed_resumes(data_path: Path | None = None) -> list[dict]:
    return load_json_list(data_path or PARSED_RESUME_DATA_PATH)


def _extract_resume_text(file_name: str, content: bytes) -> dict:
    suffix = Path(file_name).suffix.lower()
    if suffix in {".txt", ".md"}:
        return {"status": "parsed", "text": _decode_text(content), "message": "文本简历解析完成。"}
    if suffix == ".pdf":
        return _extract_pdf_text(content)
    if suffix == ".docx":
        return _extract_docx_text(content)
    return {"status": "unsupported", "text": "", "message": f"暂不支持的简历类型：{suffix or '无扩展名'}"}


def _decode_text(content: bytes) -> str:
    for encoding in ("utf-8", "gbk", "gb18030"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="ignore")


def _extract_pdf_text(content: bytes) -> dict:
    try:
        from io import BytesIO
        from pypdf import PdfReader

        reader = PdfReader(BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(pages).strip()
        return {
            "status": "parsed" if text else "empty",
            "text": text,
            "message": "PDF 简历解析完成。" if text else "PDF 未提取到文本，可能是扫描件。",
        }
    except Exception as exc:
        return {"status": "failed", "text": "", "message": f"PDF 解析失败：{exc}"}


def _extract_docx_text(content: bytes) -> dict:
    try:
        from io import BytesIO

        with zipfile.ZipFile(BytesIO(content)) as archive:
            xml_content = archive.read("word/document.xml")
        root = ElementTree.fromstring(xml_content)
        namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        paragraphs = []
        for paragraph in root.iter(f"{namespace}p"):
            texts = [node.text for node in paragraph.iter(f"{namespace}t") if node.text]
            if texts:
                paragraphs.append("".join(texts))
        text = "\n".join(paragraphs).strip()
        return {
            "status": "parsed" if text else "empty",
            "text": text,
            "message": "DOCX 简历解析完成。" if text else "DOCX 未提取到文本。",
        }
    except Exception as exc:
        return {"status": "failed", "text": "", "message": f"DOCX 解析失败：{exc}"}


def _parse_resume_text(text: str, target_position: str) -> dict:
    normalized = re.sub(r"\r\n?", "\n", text or "")
    return {
        "name": _extract_resume_name(normalized),
        "education": _extract_first_match(normalized, ["博士", "硕士", "研究生", "本科", "大专", "专科", "高中"]),
        "major": _extract_labeled_value(normalized, ["专业", "所学专业"]),
        "school": _extract_labeled_value(normalized, ["学校", "毕业院校", "院校"]),
        "skills": _extract_resume_skills(normalized),
        "projects": _extract_section_items(normalized, ["项目经历", "项目经验", "项目"]),
        "internships": _extract_section_items(normalized, ["实习经历", "工作经历", "实践经历", "实习"]),
        "certificates": _extract_section_items(normalized, ["证书", "证书/竞赛", "资格证书"]),
        "competitions": _extract_section_items(normalized, ["竞赛", "比赛", "获奖经历", "奖项"]),
        "target_position": target_position or _extract_labeled_value(normalized, ["求职意向", "目标岗位", "应聘岗位"]),
        "contact": _extract_contact(normalized),
    }


def _extract_resume_name(text: str) -> str:
    labeled_name = _extract_labeled_value(text, ["姓名", "候选人"])
    if labeled_name:
        return labeled_name[:20]
    for line in [item.strip() for item in text.splitlines() if item.strip()][:6]:
        if 2 <= len(line) <= 12 and not any(char.isdigit() for char in line):
            if not any(keyword in line for keyword in ("简历", "求职", "电话", "邮箱", "学校", "专业")):
                return line
    return "未识别"


def _extract_labeled_value(text: str, labels: list[str]) -> str:
    for label in labels:
        pattern = rf"{label}\s*[:：]\s*([^\n，,；;|]+)"
        match = re.search(pattern, text)
        if match:
            return match.group(1).strip()
    return ""


def _extract_first_match(text: str, candidates: list[str]) -> str:
    for candidate in candidates:
        if candidate in text:
            return "硕士" if candidate == "研究生" else "大专" if candidate == "专科" else candidate
    return "未提及"


def _extract_resume_skills(text: str) -> list[str]:
    catalog = [
        "Python",
        "Java",
        "Spring Boot",
        "Spring",
        "SQL",
        "MySQL",
        "Redis",
        "Vue",
        "React",
        "JavaScript",
        "TypeScript",
        "LangChain",
        "LangGraph",
        "RAG",
        "OpenAI",
        "大模型",
        "Docker",
        "Linux",
        "Git",
    ]
    lowered = text.lower()
    skills = [skill for skill in catalog if skill.lower() in lowered or skill in text]
    skill_line = _extract_labeled_value(text, ["技能栈", "专业技能", "技能", "技术栈"])
    if skill_line:
        skills.extend(_normalize_text_list(skill_line))
    deduped = []
    for skill in skills:
        if skill not in deduped:
            deduped.append(skill)
    if "Spring Boot" in deduped and "Spring" in deduped:
        deduped.remove("Spring")
    return deduped


def _extract_section_items(text: str, headings: list[str]) -> list[str]:
    items = []
    for heading in headings:
        pattern = rf"{heading}\s*[:：]?\s*([\s\S]{{0,500}})"
        match = re.search(pattern, text)
        if not match:
            continue
        block = re.split(r"\n(?:教育经历|实习经历|工作经历|项目经历|项目经验|技能|技能栈|证书|竞赛|求职意向|联系方式)\s*[:：]?", match.group(1), maxsplit=1)[0]
        for line in re.split(r"[\n；;]", block):
            cleaned = re.sub(r"^[\-*·\d.、\s]+", "", line).strip()
            if cleaned and len(cleaned) >= 3:
                items.append(cleaned[:120])
        if items:
            break
    return items[:6]


def _extract_contact(text: str) -> dict:
    phone = re.search(r"(?<!\d)(1[3-9]\d{9})(?!\d)", text)
    email = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    return {
        "phone": phone.group(1) if phone else "",
        "email": email.group(0) if email else "",
    }


def _resume_to_scoring_text(parsed_resume: dict) -> str:
    return "\n".join(
        [
            f"姓名：{parsed_resume.get('name', '')}",
            f"学历：{parsed_resume.get('education', '')}",
            f"专业：{parsed_resume.get('major', '')}",
            f"学校：{parsed_resume.get('school', '')}",
            f"技能栈：{'、'.join(parsed_resume.get('skills', []))}",
            f"项目经历：{'；'.join(parsed_resume.get('projects', []))}",
            f"实习经历：{'；'.join(parsed_resume.get('internships', []))}",
            f"证书/竞赛：{'；'.join(parsed_resume.get('certificates', []) + parsed_resume.get('competitions', []))}",
            f"求职意向：{parsed_resume.get('target_position', '')}",
            parsed_resume.get("raw_text_preview", ""),
        ]
    )


def _analyze_uploaded_resume(parsed_resume: dict) -> dict:
    text = _resume_to_scoring_text(parsed_resume)
    result = analyze_resume_match(text)
    if result is None:
        return {
            "status": "failed",
            "message": "简历分析失败：本地 demo Agent 工具不可用",
        }

    return {
        "status": "analyzed",
        "score": result.get("score"),
        "applied_position": result.get("applied_position"),
        "position_match": result.get("position_match", {}),
        "parsed_resume_id": parsed_resume.get("id"),
        "recommended_for_interview": result.get("recommended_for_interview"),
        "dimension_scores": result.get("dimension_scores", {}),
        "strengths": result.get("resume_analysis", {}).get("strengths", []),
        "risks": result.get("resume_analysis", {}).get("risks", []),
        "interview_focus": result.get("interview_focus", []),
        "interview_questions": result.get("interview_questions", []),
        "interview_question_sets": result.get("interview_question_sets", {}),
        "question_groups": result.get("question_groups", []),
        "recommendation": result.get("recommendation", ""),
    }
