# Implementation Plan: Day09 Multi-Agent Shopping Assistant

## Context

Dự án yêu cầu xây dựng một `shopping assistant` theo kiến trúc multi-agent dùng LangGraph. Hiện tại repo đã có sẵn phần infrastructure (provider abstraction, embedding loader, config, state), nhưng toàn bộ logic nghiệp vụ còn là stub với `raise NotImplementedError`. Cần hoàn thiện 6 file để hệ thống chạy được end-to-end.

---

## Files Cần Triển Khai (theo thứ tự)

### 1. `src/rag/parser.py` — Policy Chunker

**Hàm:** `parse_policy_markdown(markdown_text: str) -> list[dict]`

Logic:
- Duyệt từng dòng, track heading H2 (`##`) và H3 (`###`) hiện tại
- Khi gặp H3 mới (hoặc H2 mới), đóng chunk trước, mở chunk mới
- Mỗi chunk: `{"section_h2": str, "section_h3": str, "citation": "H2 > H3", "rendered_text": "H2\nH3\ncontent"}`
- Chunk nội dung H2 không có H3 cũng cần lưu (dùng `section_h3 = ""`)
- Bỏ qua các dòng chỉ có `---`, code fences không thuộc content
- Trả về list các chunks, mỗi chunk có 4 fields trên

### 2. `src/rag/vector_store.py` — ChromaPolicyStore

**Class:** `ChromaPolicyStore(persist_directory, embedding_model, collection_name="policy_chunks")`

- `__init__`: `chromadb.PersistentClient(path=str(persist_directory))`, `get_or_create_collection(collection_name)`, lưu `embedding_model`
- `ensure_index(markdown_path)`: nếu `collection.count() == 0` thì gọi `rebuild()`
- `rebuild(markdown_path)`: parse → embed → `collection.add(ids, documents, metadatas, embeddings)`. Trước khi add, `collection.delete(where={"section_h2": {"$ne": ""}})` hoặc xoá và recreate collection để tránh duplicate
- `search(query, top_k)`: `embed_query(query)` → `collection.query(query_embeddings, n_results=top_k)` → trả `[{"citation": ..., "content": ..., "distance": ...}]`

Reuse: `src/rag/embeddings.py:SentenceTransformerEmbeddings` (đã implemented)
Reuse: `parse_policy_markdown` từ `src/rag/parser.py`

### 3. `src/app/data_access.py` — ShoppingDataStore + Tools

**Class:** `ShoppingDataStore(json_path)`
- `__init__`: load JSON một lần, build 4 indexes:
  - `self.customer_by_id: dict[str, dict]`
  - `self.order_by_id: dict[str, dict]`
  - `self.orders_by_customer_id: dict[str, list]`
  - `self.vouchers_by_customer_id: dict[str, list]`
- 4 methods với format trả về `{"status": "ok", ...}` hoặc `{"status": "not_found", "message": "..."}`

**Hàm:** `build_data_tools(store) -> list`
- Dùng `@tool` decorator của LangChain để wrap 4 methods
- Mô tả tool rõ ràng bằng docstring để LLM chọn đúng

### 4. `src/app/prompts.py` — 4 Agent Prompts

**SUPERVISOR_PROMPT:** Hướng dẫn supervisor đọc câu hỏi và trả về JSON routing. Ví dụ pattern nhận dạng: câu có `order_id` (số) hoặc `customer_id` (C001) → cần data worker; câu hỏi về chính sách/quy định → cần policy worker; câu kết hợp → cả hai. Nếu thiếu order_id/customer_id khi cần → `clarification_needed`.

**POLICY_WORKER_PROMPT:** Worker 1 phải gọi RAG tool trước, đọc chunks, tóm tắt tiếng Việt, trả JSON với `summary`, `facts[]`, `citations[]`.

**DATA_WORKER_PROMPT:** Worker 2 dùng các lookup tools nhỏ, xử lý `not_found` và `clarification_needed`.

**RESPONSE_WORKER_PROMPT:** Worker 3 tổng hợp, tuân thủ đúng 3 format output (Success/Clarification/Not found).

### 5. `src/app/graph.py` — LangGraph Orchestration

**`build_graph()`:** 
```python
StateGraph(ShoppingState)
  .add_node("supervisor", supervisor_node)
  .add_node("policy_worker", worker_1_policy_node)
  .add_node("data_worker", worker_2_data_node)
  .add_node("response_worker", worker_3_response_node)
  .add_edge(START, "supervisor")
  .add_conditional_edges("supervisor", route_after_supervisor, {...})
  → response_worker → END
```

Routing logic sau supervisor:
- `clarification_needed` → thẳng `response_worker`
- `needs_policy=True, needs_data=False` → `policy_worker` → `response_worker`
- `needs_policy=False, needs_data=True` → `data_worker` → `response_worker`
- `needs_policy=True, needs_data=True` → cần cả hai (dùng `Send` API hoặc tuần tự)

**Node implementations:**
- `supervisor_node`: gọi LLM với `SUPERVISOR_PROMPT`, parse JSON từ response dùng `utils.extract_json_payload()`
- `worker_1_policy_node`: dùng `create_react_agent(llm, [search_policy_tool])` hoặc gọi tool trực tiếp
- `worker_2_data_node`: dùng `create_react_agent(llm, data_tools)`  
- `worker_3_response_node`: gọi LLM với context từ `state.policy_result` + `state.data_result`

**`ShoppingAssistant.__init__`:**
- `get_chat_model(settings)` → lưu `self.llm`
- `ShoppingDataStore(settings.orders_path)` → `build_data_tools(store)` → lưu tools
- `SentenceTransformerEmbeddings(settings.embedding_model_name)` → `ChromaPolicyStore(...)` → lưu
- `build_graph()` → `self.graph`

**`ShoppingAssistant.ask()`:**
- Invoke graph: `self.graph.invoke({"question": question, "trace": []})`
- Save trace JSON nếu `trace_file` được cung cấp
- Trả về dict với các keys: `route, policy_result, data_result, final_answer, trace`

**`ShoppingAssistant.run_batch()`:**
- Đọc `test_file` JSON, chạy từng case qua `ask()`
- Lưu trace riêng: `output_dir / f"trace_{case_id}.json"`
- Sinh `summary.json` với `{question, expected_route, actual_route, status, passed}`

### 6. `src/app/cli.py` — CLI Entry Point

**`main()`:**
- Nếu `--batch`: gọi `assistant.run_batch(Path(args.test_file), traces_dir)`
- Nếu `--question`: gọi `assistant.ask(args.question, trace_file=Path(args.trace_file) if args.trace_file else None)`
- In `final_answer` ra terminal

---

## Reuse / Dependencies

| Cần dùng | Từ file |
|---|---|
| `Settings.load()` | `src/app/config.py` |
| `ShoppingState` TypedDict | `src/app/state.py` |
| `get_chat_model(settings)` | `src/provider/__init__.py` |
| `SentenceTransformerEmbeddings` | `src/rag/embeddings.py` |
| `extract_json_payload()`, `dump_json()`, `get_last_ai_content()` | `src/app/utils.py` |

---

## Thứ Tự Triển Khai

1. `src/rag/parser.py` — không dependency nào
2. `src/rag/vector_store.py` — depends on parser + embeddings
3. `src/app/data_access.py` — không dependency nào
4. `src/app/prompts.py` — không dependency nào
5. `src/app/graph.py` — depends on tất cả trên
6. `src/app/cli.py` — depends on graph

---

## Verification

```bash
# 1. Syntax check
python -m py_compile src/app/*.py src/provider/*.py src/rag/*.py

# 2. Test data lookup tool
PYTHONPATH=src python -c "
from app.data_access import ShoppingDataStore, build_data_tools
from pathlib import Path
store = ShoppingDataStore(Path('data/order_customer_mock_data.json'))
print(store.get_order_detail_by_order_id('1971'))
print(store.get_customer_by_id('C001'))
print(store.get_order_detail_by_order_id('9999'))
"

# 3. Test RAG indexing
PYTHONPATH=src python -c "
from rag.parser import parse_policy_markdown
from pathlib import Path
chunks = parse_policy_markdown(Path('data/policy_mock_vi.md').read_text())
print(f'{len(chunks)} chunks parsed')
print(chunks[0])
"

# 4. Single question
PYTHONPATH=src python -m app.cli --question 'Chính sách hoàn trả hàng ra sao?'

# 5. Hybrid question
PYTHONPATH=src python -m app.cli --question 'Đơn hàng 1971 có được hoàn trả không?'

# 6. Clarification case
PYTHONPATH=src python -m app.cli --question 'Đơn hàng của tôi bao giờ giao?'

# 7. Batch test
PYTHONPATH=src python -m app.cli --batch --test-file data/test.json
```

Expected outcomes:
- Parser tạo ra ~30-50 chunks từ policy markdown
- Order 1971 có status `in_transit`, `can_return_now=false`
- Order 9999 trả `{"status": "not_found"}`
- Câu hỏi không có order_id → supervisor trả `clarification_needed`
- Batch test: route accuracy và status accuracy kiểm tra qua `summary.json`
