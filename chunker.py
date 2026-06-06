"""
文本切分模块
读取 base/knowledge_base.md，按 Markdown 标题层级进行语义切分
"""

import re
from typing import List, Dict


def read_markdown(filepath: str = "base/knowledge_base.md") -> str:
    """读取 Markdown 文件内容"""
    with open(filepath, "r", encoding="utf-8") as f:
        return f.read()


def chunk_markdown_by_headings(
    text: str,
    max_chunk_size: int = 800,
    min_chunk_size: int = 100,
) -> List[Dict[str, str]]:
    """
    按 Markdown 标题层级切分文本

    Args:
        text: Markdown 文本
        max_chunk_size: 每个 chunk 的最大字符数
        min_chunk_size: 每个 chunk 的最小字符数

    Returns:
        chunks 列表，每个 chunk 包含 text 和 source 字段
    """
    # 按标题行分割（# 开头）
    heading_pattern = re.compile(r'^(#{1,6})\s+(.+)$', re.MULTILINE)
    
    # 找到所有标题的位置
    headings = []
    for match in heading_pattern.finditer(text):
        headings.append({
            "level": len(match.group(1)),
            "title": match.group(2),
            "start": match.start(),
            "end": match.end(),
        })

    if not headings:
        # 如果没有标题，整篇作为一个 chunk
        return [{"text": text.strip(), "source": "全文"}]

    # 按标题分割文本
    sections = []
    for i, heading in enumerate(headings):
        start = heading["start"]
        if i + 1 < len(headings):
            end = headings[i + 1]["start"]
        else:
            end = len(text)

        section_text = text[start:end].strip()
        if section_text:
            sections.append({
                "text": section_text,
                "source": heading["title"],
                "level": heading["level"],
            })

    # 对过长的 section 进一步切分
    chunks = []
    for section in sections:
        if len(section["text"]) <= max_chunk_size:
            chunks.append({
                "text": section["text"],
                "source": section["source"],
            })
        else:
            # 对长 section 按段落或句子进一步切分
            sub_chunks = _split_long_section(section, max_chunk_size, min_chunk_size)
            chunks.extend(sub_chunks)

    return chunks


def _split_long_section(
    section: Dict, max_size: int, min_size: int
) -> List[Dict[str, str]]:
    """将过长的 section 进一步切分为子块"""
    text = section["text"]
    source = section["source"]
    chunks = []

    # 先按空行分割成段落
    paragraphs = re.split(r'\n\s*\n', text)
    
    current_chunk = ""
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        if len(current_chunk) + len(para) + 2 <= max_size:
            if current_chunk:
                current_chunk += "\n\n" + para
            else:
                current_chunk = para
        else:
            if current_chunk and len(current_chunk) >= min_size:
                chunks.append({"text": current_chunk, "source": source})
            # 如果段落本身超过 max_size，按句子切分
            if len(para) > max_size:
                sentences = re.split(r'(?<=[。！？.!?])\s*', para)
                temp = ""
                for sent in sentences:
                    if not sent.strip():
                        continue
                    if len(temp) + len(sent) + 1 <= max_size:
                        temp += sent
                    else:
                        if temp:
                            chunks.append({"text": temp, "source": source})
                        temp = sent
                if temp:
                    current_chunk = temp
                else:
                    current_chunk = ""
            else:
                current_chunk = para

    if current_chunk and len(current_chunk) >= min_size:
        chunks.append({"text": current_chunk, "source": source})
    elif current_chunk and chunks:
        # 合并到最后一个 chunk
        chunks[-1]["text"] += "\n\n" + current_chunk

    return chunks


def chunk_knowledge_base(
    filepath: str = "base/knowledge_base.md",
    max_chunk_size: int = 800,
) -> List[Dict[str, str]]:
    """
    对知识库文件进行切分的主函数

    Returns:
        chunks 列表，格式: [{"text": "...", "source": "..."}, ...]
    """
    text = read_markdown(filepath)
    chunks = chunk_markdown_by_headings(text, max_chunk_size=max_chunk_size)
    return chunks


if __name__ == "__main__":
    chunks = chunk_knowledge_base()
    print(f"共切分为 {len(chunks)} 个 chunks\n")
    for i, chunk in enumerate(chunks):
        print(f"[{i+1}] 来源: {chunk['source']}")
        print(f"    长度: {len(chunk['text'])} 字符")
        print(f"    内容预览: {chunk['text'][:80]}...")
        print()
