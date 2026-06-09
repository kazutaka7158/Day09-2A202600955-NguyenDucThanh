from __future__ import annotations


def parse_policy_markdown(markdown_text: str) -> list[dict]:
    # TODO:
    # - parse markdown theo cấu trúc:
    #   ## 4. Chính sách giao hàng
    #   ### 4.3. Thời gian giao hàng dự kiến
    #   content...
    # - mỗi chunk cần giữ:
    #   - section_h2
    #   - section_h3
    #   - citation
    #   - rendered_text = H2 + H3 + content

    lines = markdown_text.split("\n")
    chunks = []

    current_h2 = None
    current_h3 = None
    current_content = []

    def flush_chunk():
        if current_h2 and current_content:
            rendered_text = current_h2
            if current_h3:
                rendered_text += "\n" + current_h3
            rendered_text += "\n" + "\n".join(current_content).strip()

            citation = current_h2
            if current_h3:
                citation += " > " + current_h3

            chunks.append(
                {
                    "section_h2": current_h2,
                    "section_h3": current_h3 or "",
                    "citation": citation,
                    "rendered_text": rendered_text,
                }
            )

    for line in lines:
        stripped = line.strip()

        if stripped.startswith("## "):
            flush_chunk()
            current_h2 = stripped[3:].strip()
            current_h3 = None
            current_content = []
        elif stripped.startswith("### "):
            flush_chunk()
            current_h3 = stripped[4:].strip()
            current_content = []
        elif current_h2 and stripped and not stripped.startswith("#"):
            current_content.append(line.rstrip())

    flush_chunk()
    return chunks
