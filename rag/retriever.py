from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from .loader import load_directory
from .rag_config import EMBEDDING_API_KEY_ENV, KNOWLEDGE_DIR
from .splitter import PolicySplitter
from .vector_store import InMemoryVectorStore, SearchResult, VectorStore, tokenize

logger = logging.getLogger(__name__)

MAX_QUESTION_LENGTH = 2000


@dataclass
class RAGAnswer:
    answer: str
    source: str
    sources: list[dict[str, Any]]
    contexts: list[str]


class PolicyRetriever:
    """Load local PDF knowledge files and answer policy questions by retrieval."""

    def __init__(self, knowledge_dir: str | Path | None = None) -> None:
        self.knowledge_dir = Path(knowledge_dir) if knowledge_dir else KNOWLEDGE_DIR
        self.fallback_store = InMemoryVectorStore()
        self.store = self.fallback_store
        self.retrieval_mode = "memory"
        self._build_index()

    def query(self, question: str, top_k: int = 4) -> RAGAnswer:
        search_question = _expand_search_question(question)
        # List answers can span several sections, so keep a wider candidate pool,
        # but do not pass that whole pool to the answer composer.
        search_limit = max(top_k * 12, 48) if _is_list_question(question) else max(top_k * 4, 12)
        try:
            raw_results = self.store.search(search_question, top_k=search_limit)
        except Exception:
            raw_results = self.fallback_store.search(search_question, top_k=search_limit)
            self.store = self.fallback_store
            self.retrieval_mode = "memory"

        ranked_results = _filter_results_with_topic_evidence(
            question,
            _rerank_by_domain(question, raw_results),
        )
        results = _select_final_results(question, ranked_results, top_k=top_k)
        if not results:
            return RAGAnswer(
                answer="知识库中暂未检索到高度相关内容，可补充制度文档后再试。",
                source="RAG知识库",
                sources=[],
                contexts=[],
            )

        answer = _compose_answer(question, results)
        sources = []
        for result in results:
            source_files = result.metadata.get("source_files")
            if not isinstance(source_files, list) or not source_files:
                source_files = [result.metadata.get("file_name", "unknown")]
            for file_name in source_files:
                sources.append(
                    {
                        "file_name": file_name,
                        "section_title": result.metadata.get("section_title", ""),
                        "section_titles": result.metadata.get("section_titles", []),
                        "chunk_index": result.metadata.get("chunk_index"),
                        "score": result.score,
                    }
                )
        source_names = []
        for source in sources:
            name = str(source["file_name"])
            if name not in source_names:
                source_names.append(name)

        return RAGAnswer(
            answer=answer,
            source="、".join(source_names) or "RAG知识库",
            sources=sources,
            contexts=[result.text for result in results],
        )

    def _build_index(self) -> None:
        docs = load_directory(self.knowledge_dir)
        splitter = PolicySplitter()
        chunks = []
        for doc in docs:
            chunks.extend(splitter.split_document(doc))
        self.fallback_store.add_texts(chunks)

        if chunks and os.environ.get(EMBEDDING_API_KEY_ENV, "").strip():
            try:
                vector_store = VectorStore()
                vector_store.build_index(chunks, force_rebuild=False)
                self.store = vector_store
                self.retrieval_mode = "vector"
                return
            except Exception:
                self.store = self.fallback_store
                self.retrieval_mode = "memory"

#缓存提高了速度，但缺少刷新机制，运行期间修改知识文件后可能仍然使用旧索引
#_build_index() 根本没有重新执行
@lru_cache(maxsize=1)
def get_policy_retriever() -> PolicyRetriever:
    return PolicyRetriever()


def answer_policy_question(question: str, top_k: int = 4) -> dict[str, Any]:
    normalized_question = question.strip()
    if not normalized_question:
        return {
            "answer": "问题不能为空，请输入需要查询的企业制度问题。",
            "source": "RAG知识库",
            "sources": [],
            "contexts": [],
        }
    if len(normalized_question) > MAX_QUESTION_LENGTH:
        return {
            "answer": f"问题内容过长，请精简到 {MAX_QUESTION_LENGTH} 个字符以内后再试。",
            "source": "RAG知识库",
            "sources": [],
            "contexts": [],
        }

    answer = get_policy_retriever().query(normalized_question, top_k=top_k)
    return {
        "answer": answer.answer,
        "source": answer.source,
        "sources": answer.sources,
        "contexts": answer.contexts,
    }


def _compose_answer(question: str, results: list[SearchResult]) -> str:
    llm_answer = _compose_answer_with_llm(question, results)
    if llm_answer:
        return llm_answer

    annual_leave_answer = _compose_annual_leave_entitlement_answer(question, results)
    if annual_leave_answer:
        return annual_leave_answer

    list_answer = _compose_list_answer(question, results)
    if list_answer:
        return list_answer

    return _compose_extractive_answer(question, results)


def _is_list_question(question: str) -> bool:
    return any(
        word in question
        for word in ("有哪些", "类型", "种类", "包括什么", "包括哪些", "分为", "由哪些")
    )


def _expand_search_question(question: str) -> str:
    if "年假" in question and ("工作" in question or re.search(r"[0-9一二三四五六七八九十]+\s*年", question)):
        return question + " 年假核定标准 累计工作 满 年 不足 年 每年带薪年假"
    if _is_list_question(question) and any(word in question for word in ("请假", "休假", "假期")):
        return question + " 各类假期规定 假类形式"
    return question


def _compose_annual_leave_entitlement_answer(question: str, results: list[SearchResult]) -> str:
    """Produce a precise fallback for service-year entitlement questions.

    The LLM remains the preferred answer composer. This deterministic fallback
    prevents the generic sentence picker from selecting the first range in a
    policy table when the model service is temporarily unavailable.
    """
    if "年假" not in question:
        return ""

    year_match = re.search(r"(?:工作)?(?:满)?\s*([0-9]+|[一二三四五六七八九十]+)\s*年", question)
    if not year_match:
        return ""
    years = _parse_small_number(year_match.group(1))
    if years is None:
        return ""

    policy_text = " ".join(result.text for result in results)
    ranged_rules = re.findall(
        r"累计工作满\s*(\d+)\s*年不足\s*(\d+)\s*年[^；。]*?(\d+)\s*天",
        policy_text,
    )
    for lower, upper, days in ranged_rules:
        if int(lower) <= years < int(upper):
            return (
                f"根据公司《员工年假管理办法》，累计工作满 {lower} 年但不足 {upper} 年，"
                f"每年可享受 {days} 天带薪年假。你工作满 {years} 年，因此年假为 {days} 天。"
            )

    open_ended_rules = re.findall(
        r"累计工作满\s*(\d+)\s*年及以上[^；。]*?(\d+)\s*天",
        policy_text,
    )
    for lower, days in open_ended_rules:
        if years >= int(lower):
            return (
                f"根据公司《员工年假管理办法》，累计工作满 {lower} 年及以上，"
                f"每年可享受 {days} 天带薪年假。你工作满 {years} 年，因此年假为 {days} 天。"
            )
    return ""


def _parse_small_number(value: str) -> int | None:
    if value.isdigit():
        return int(value)
    digits = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
    if value == "十":
        return 10
    if "十" in value:
        left, right = value.split("十", 1)
        tens = digits.get(left, 1) if left else 1
        ones = digits.get(right, 0) if right else 0
        return tens * 10 + ones
    return digits.get(value)


def _compose_list_answer(question: str, results: list[SearchResult]) -> str:
    if not (_is_list_question(question) and any(word in question for word in ("请假", "休假", "假期"))):
        return ""

    categories: list[str] = []
    for result in results:
        file_name = str(result.metadata.get("file_name", ""))
        source_files = result.metadata.get("source_files", [])
        has_annual_source = file_name == "annual_leave_policy" or (
            isinstance(source_files, list) and "annual_leave_policy" in source_files
        )
        if has_annual_source and "年假" not in categories:
            categories.append("年假")

        searchable = " ".join(
            [
                str(result.metadata.get("section_title", "")),
                *[str(item) for item in result.metadata.get("section_titles", [])],
                result.text,
            ]
        )
        for match in re.finditer(
            r"[一二三四五六七八九十]+[、.]\s*([\u4e00-\u9fff]{1,8}假|调休)(?=\s|$|[（(:：])",
            searchable,
        ):
            category = match.group(1)
            if category not in categories:
                categories.append(category)

    if not categories:
        return ""
    return "根据知识库中的假期分类，公司请假类型包括：" + "、".join(categories) + "。具体条件和天数以对应制度条款为准。"


def _compose_extractive_answer(question: str, results: list[SearchResult]) -> str:
    query_tokens = tokenize(question)
    snippets: list[str] = []

    for result in results:
        snippet = _pick_relevant_sentence(result.text, query_tokens)
        if snippet and snippet not in snippets:
            snippets.append(snippet)
        if len(snippets) >= 3:
            break

    if not snippets:
        snippets = [_compact_text(results[0].text)]

    return "根据知识库检索结果：" + " ".join(snippets)


def _compose_answer_with_llm(question: str, results: list[SearchResult]) -> str:
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        return ""

    contexts = []
    for index, result in enumerate(results[:4], start=1):
        file_name = result.metadata.get("file_name", "unknown")
        section_title = result.metadata.get("section_title", "")
        context = _compact_text(result.text, limit=520)
        contexts.append(
            f"[{index}] 来源：{file_name}；章节：{section_title}\n{context}"
        )

    if not contexts:
        return ""

    base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = (
        os.environ.get("HR_AGENT_RAG_MODEL")
        or os.environ.get("HR_AGENT_PARSE_MODEL")
        or os.environ.get("HR_AGENT_INTENT_MODEL")
        or os.environ.get("OPENAI_MODEL")
        or "glm-4.7-flash"
    )

    system_prompt = (
        "你是企业 HR 政策助手。只根据给定的知识库片段回答，不要编造未出现的信息。"
        "回答要自然、简洁、面向员工；如果片段不足以确定答案，要明确说明。"
        "最后用“依据：文件名”列出主要来源。"
    )
    user_prompt = (
        f"用户问题：{question}\n\n"
        "知识库片段：\n"
        + "\n\n".join(contexts)
        + "\n\n请用中文给出直接答案。"
    )

    try:
        from openai import OpenAI

        timeout = float(os.environ.get("HR_AGENT_RAG_TIMEOUT", "30"))
        max_retries = int(os.environ.get("HR_AGENT_RAG_MAX_RETRIES", "1"))
        client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
        )
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            max_tokens=500,
        )
        content = response.choices[0].message.content
        answer = content.strip() if content else ""
        if answer and _is_chinese_response(answer):
            return answer
        if answer:
            logger.warning("RAG LLM returned a non-Chinese answer; falling back to retrieved policy text")
        return ""
    except Exception as exc:
        logger.warning("RAG LLM 答案生成失败，回退到片段式回答: %s", exc)
        return ""


def _is_chinese_response(text: str) -> bool:
    """Keep the chat contract Chinese even when an upstream model ignores its prompt."""
    chinese_count = len(re.findall(r"[\u4e00-\u9fff]", text))
    latin_count = len(re.findall(r"[A-Za-z]", text))
    return chinese_count >= 4 and chinese_count >= latin_count


def _rerank_by_domain(question: str, results: list[SearchResult]) -> list[SearchResult]:
    preferred_sources = _preferred_sources(question)
    reranked: list[SearchResult] = []
    for result in results:
        text_boost = _domain_text_boost(question, result.text)
        evidence_boost = _query_evidence_boost(question, result)
        list_structure_boost = _list_structure_boost(question, result)
        source_boost = 0.8 if str(result.metadata.get("file_name", "")) in preferred_sources else 0.0
        reranked.append(
            SearchResult(
                text=result.text,
                metadata=result.metadata,
                score=round(
                    result.score
                    + text_boost
                    + evidence_boost
                    + list_structure_boost
                    + source_boost,
                    4,
                ),
            )
        )

    reranked.sort(key=lambda item: item.score, reverse=True)
    return reranked


_GENERIC_QUERY_TOKENS = {
    "公司", "企业", "制度", "规定", "规则", "流程", "标准", "要求", "申请",
    "什么", "怎么", "如何", "哪些", "是否", "可以", "需要", "详细", "相关",
    "计算", "处理", "介绍", "说明", "包括", "以及", "或者", "和", "与", "及",
}

_LEAVE_CATEGORY_HEADING = re.compile(
    r"[一二三四五六七八九十]+[、.]\s*([\u4e00-\u9fff]{1,8}假|调休)(?=\s|$|[（(:：])"
)


def _query_text_without_generic_terms(question: str) -> str:
    topic_text = question.lower()
    for generic in sorted(_GENERIC_QUERY_TOKENS, key=len, reverse=True):
        topic_text = topic_text.replace(generic, " ")
    return re.sub(r"\s+", " ", topic_text).strip()


def _query_evidence_boost(question: str, result: SearchResult) -> float:
    """Boost title evidence and the question's final information focus.

    This is deliberately domain-independent: for questions such as 病假证明、
    薪资构成 or 评分维度, the last meaningful phrase normally identifies the
    evidence the user actually wants.
    """
    topic_text = _query_text_without_generic_terms(question)
    query_tokens = {token for token in tokenize(topic_text) if len(token) >= 2}
    if not query_tokens:
        return 0.0

    primary_title = str(result.metadata.get("section_title", "")).lower()
    title_tokens = tokenize(primary_title)
    text_tokens = tokenize(result.text.lower())
    title_coverage = len(query_tokens & title_tokens) / len(query_tokens)
    text_coverage = len(query_tokens & text_tokens) / len(query_tokens)

    topic_parts = topic_text.split()
    focus_phrase = topic_parts[-1] if topic_parts else ""
    focus_tokens = {token for token in tokenize(focus_phrase) if len(token) >= 2}
    anchor_tokens = {
        token for token in tokenize(" ".join(topic_parts[:-1])) if len(token) >= 2
    }
    has_anchor = not anchor_tokens or bool(anchor_tokens & (title_tokens | text_tokens))
    focus_title_coverage = (
        len(focus_tokens & title_tokens) / len(focus_tokens)
        if has_anchor and focus_tokens
        else 0.0
    )
    focus_text_coverage = (
        len(focus_tokens & text_tokens) / len(focus_tokens)
        if has_anchor and focus_tokens
        else 0.0
    )
    return (
        title_coverage * 2.5
        + text_coverage * 1.0
        + focus_title_coverage * 6.0
        + focus_text_coverage * 4.0
    )


def _list_structure_boost(question: str, result: SearchResult) -> float:
    """Prefer chunks that directly summarize a list over incidental mentions."""
    if not _is_list_question(question):
        return 0.0
    text = result.text
    summary_markers = sum(
        marker in text for marker in ("包括", "主要由", "组成", "构成", "分为")
    )
    numbered_rows = len(re.findall(r"(?m)^\s*\d+\s+\S+", text))
    item_markers = text.count("、") + text.count("；") + numbered_rows
    topic_parts = _query_text_without_generic_terms(question).split()
    focus_tokens = {
        token for token in tokenize(topic_parts[-1]) if len(token) >= 2
    } if topic_parts else set()
    text_tokens = tokenize(text)
    focus_coverage = (
        len(focus_tokens & text_tokens) / len(focus_tokens) if focus_tokens else 0.0
    )
    has_summary_sentence = bool(summary_markers) and item_markers >= 2
    has_focused_table = focus_coverage >= 0.5 and numbered_rows >= 2
    if has_summary_sentence or has_focused_table:
        return 8.0 + min(item_markers, 6) * 0.5
    return 0.0


def _is_list_summary_evidence(question: str, result: SearchResult) -> bool:
    return _list_structure_boost(question, result) > 0.0


def _has_direct_focus_evidence(question: str, result: SearchResult) -> bool:
    topic_parts = _query_text_without_generic_terms(question).split()
    if len(topic_parts) < 2:
        return False
    focus_tokens = {token for token in tokenize(topic_parts[-1]) if len(token) >= 2}
    anchor_tokens = {
        token for token in tokenize(" ".join(topic_parts[:-1])) if len(token) >= 2
    }
    searchable_tokens = tokenize(
        str(result.metadata.get("section_title", "")) + " " + result.text
    )
    if not focus_tokens or not anchor_tokens or not (anchor_tokens & searchable_tokens):
        return False
    return len(focus_tokens & searchable_tokens) / len(focus_tokens) >= 0.5


def _select_final_results(
    question: str,
    results: list[SearchResult],
    top_k: int,
) -> list[SearchResult]:
    deduplicated = _deduplicate_sections(results)
    if _is_leave_list_question(question):
        evidence = _select_leave_list_evidence(deduplicated, max_results=max(top_k, 8))
        if evidence:
            return evidence
    if _is_list_question(question):
        summary_results = [
            result
            for result in deduplicated
            if _is_list_summary_evidence(question, result)
        ]
        if summary_results:
            return summary_results[:1]
    else:
        direct_results = [
            result
            for result in deduplicated
            if _has_direct_focus_evidence(question, result)
        ]
        if direct_results:
            return direct_results[:top_k]
    result_limit = max(top_k, 8) if _is_list_question(question) else top_k
    return deduplicated[:result_limit]


def _deduplicate_sections(results: list[SearchResult]) -> list[SearchResult]:
    """Keep the highest-ranked chunk for the same source and primary section."""
    selected: list[SearchResult] = []
    seen: set[tuple[str, str]] = set()
    for result in results:
        source = str(result.metadata.get("file_name", ""))
        section = re.sub(
            r"\s+", " ", str(result.metadata.get("section_title", "")).strip().lower()
        )
        if not section:
            section = f"chunk:{result.metadata.get('chunk_index', id(result))}"
        identity = (source, section)
        if identity in seen:
            continue
        seen.add(identity)
        selected.append(result)
    return selected


def _is_leave_list_question(question: str) -> bool:
    return _is_list_question(question) and any(
        word in question for word in ("请假", "休假", "假期")
    )


def _select_leave_list_evidence(
    results: list[SearchResult],
    max_results: int,
) -> list[SearchResult]:
    """Compress retrieved leave-list chunks to the exact category heading lines.

    The splitter can attach a new section heading to the end of the preceding
    chunk. Returning only that verbatim heading avoids sending unrelated
    preceding paragraphs to the answer composer while preserving provenance.
    """
    grouped: dict[str, dict[str, Any]] = {}
    covered: set[str] = set()
    for result in results:
        file_name = str(result.metadata.get("file_name", ""))
        evidence_items: list[tuple[str, str]] = []
        if file_name == "annual_leave_policy":
            first_line = result.text.strip().splitlines()[0] if result.text.strip() else ""
            if "年假" in first_line or "年休假" in first_line:
                evidence_items.append(("年假", first_line))

        for match in _LEAVE_CATEGORY_HEADING.finditer(result.text):
            evidence_items.append((match.group(1), match.group(0).strip()))

        for category, evidence_text in evidence_items:
            if category in covered or not evidence_text:
                continue
            group = grouped.setdefault(
                file_name,
                {
                    "lines": [],
                    "metadata": result.metadata,
                    "score": result.score,
                },
            )
            if file_name == "attendance_process" and not group["lines"]:
                parent_titles = [
                    str(title)
                    for title in result.metadata.get("section_titles", [])
                    if "各类假期规定" in str(title)
                ]
                if parent_titles:
                    group["lines"].append(parent_titles[0])
            if evidence_text not in group["lines"]:
                group["lines"].append(evidence_text)
            group["score"] = max(float(group["score"]), result.score)
            covered.add(category)
            if len(covered) >= max_results:
                break

    populated_groups = [group for group in grouped.values() if group["lines"]]
    if not populated_groups:
        return []
    combined_lines: list[str] = []
    for group in populated_groups:
        for line in group["lines"]:
            if line not in combined_lines:
                combined_lines.append(line)
    metadata = dict(populated_groups[0]["metadata"])
    metadata["source_files"] = list(grouped)
    return [
        SearchResult(
            text="\n".join(combined_lines),
            metadata=metadata,
            score=max(float(group["score"]) for group in populated_groups),
        )
    ]


def _filter_results_with_topic_evidence(question: str, results: list[SearchResult]) -> list[SearchResult]:
    """Reject unrelated chunks while allowing new documents without code changes."""
    if _is_leave_list_question(question):
        return results

    preferred_sources = _preferred_sources(question)
    preferred_results = [
        result for result in results
        if str(result.metadata.get("file_name", "")) in preferred_sources
    ]
    if preferred_results:
        return preferred_results

    topic_text = _query_text_without_generic_terms(question)
    topic_tokens = {token for token in tokenize(topic_text) if len(token) >= 2}
    if not topic_tokens:
        return results

    filtered = []
    for result in results:
        searchable = (
            result.text + " " + " ".join(str(value) for value in result.metadata.values())
        ).lower()
        matched = sum(1 for token in topic_tokens if token in searchable)
        if matched / len(topic_tokens) >= 0.6:
            filtered.append(result)
    return filtered


def _preferred_sources(question: str) -> set[str]:
    lowered = question.lower()
    if any(word in question for word in ("薪资", "工资", "工资条", "扣款", "社保", "公积金", "个税")):
        return {"salary_calc_rule"}
    if "年假" in question:
        return {"annual_leave_policy"}
    if any(word in question for word in ("请假", "考勤", "病假", "调休")):
        return {"attendance_process"}
    if any(word in question for word in ("假期", "休假")):
        return {"annual_leave_policy", "attendance_process"}
    if "报销" in question:
        return {"expense_reimbursement_policy"}
    if any(word in question for word in ("审批", "流程")):
        return {"attendance_process"}
    if any(word in question for word in ("简历", "面试", "候选人", "评分")) or "resume" in lowered:
        return {"resume_interview_score"}
    return set()


def _domain_text_boost(question: str, text: str) -> float:
    score = 0.0
    for token in tokenize(question):
        if len(token) >= 2 and token in text.lower():
            score += 0.15
    return min(score, 1.5)


def _pick_relevant_sentence(text: str, query_tokens: set[str]) -> str:
    sentences = re.split(r"(?<=[。！？；;])\s*", text.replace("\n", " "))
    scored: list[tuple[int, str]] = []
    for sentence in sentences:
        compact = _compact_text(sentence)
        if not compact:
            continue
        tokens = tokenize(compact)
        score = len(tokens & query_tokens)
        if score:
            scored.append((score, compact))

    if scored:
        scored.sort(key=lambda item: item[0], reverse=True)
        return scored[0][1]

    return _compact_text(text)


def _compact_text(text: str, limit: int = 180) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    if len(compact) <= limit:
        return compact
    return compact[:limit].rstrip() + "..."
