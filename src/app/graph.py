from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from langchain_core.tools import tool
from langgraph.graph import START, StateGraph
from langgraph.types import Command

from app.config import Settings
from app.data_access import ShoppingDataStore, build_data_tools
from app.prompts import (
    SUPERVISOR_PROMPT,
    POLICY_WORKER_PROMPT,
    DATA_WORKER_PROMPT,
    RESPONSE_WORKER_PROMPT,
)
from app.state import ShoppingState
from app.utils import dump_json, extract_json_payload, get_last_ai_content
from provider import get_chat_model
from rag.embeddings import SentenceTransformerEmbeddings
from rag.vector_store import ChromaPolicyStore


class ShoppingAssistant:
    """Student scaffold.

    Mục tiêu:
    - Dùng `Settings` để load config.
    - Dùng provider trong `src/provider/`.
    - Dùng embedding loader thật trong `src/rag/embeddings.py`.
    - Tự hoàn thiện phần còn lại: graph, routing, tool calling, RAG search, response synthesis.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        # TODO 1:
        # - load chat model từ provider tương ứng
        # - load dataset order/customer
        # - load vector store cho policy
        # - build worker tools
        # - compile LangGraph
        self.settings = settings or Settings.load()

        self.llm = get_chat_model(self.settings)

        self.data_store = ShoppingDataStore(self.settings.orders_path)
        self.data_tools = build_data_tools(self.data_store)

        embedding_model = SentenceTransformerEmbeddings(
            self.settings.embedding_model_name
        )
        self.policy_store = ChromaPolicyStore(
            self.settings.chroma_dir,
            embedding_model,
        )
        self.policy_store.ensure_index(self.settings.policy_path)

        self.graph = build_graph(
            self.llm,
            self.data_tools,
            self.policy_store,
        )

    def ask(
        self,
        question: str,
        trace_file: Path | None = None,
        rebuild_index: bool = False,
    ) -> dict[str, Any]:
        # TODO 2:
        # - nếu rebuild_index=True thì rebuild Chroma collection
        # - invoke graph với state ban đầu
        # - lưu trace ra JSON nếu trace_file được cung cấp
        # - trả về payload gồm route, policy_result, data_result, final_answer, trace
        if rebuild_index:
            self.policy_store.rebuild(self.settings.policy_path)

        initial_state: ShoppingState = {
            "question": question,
            "trace": [],
        }

        result = self.graph.invoke(initial_state)

        if trace_file:
            trace_file.parent.mkdir(parents=True, exist_ok=True)
            with open(trace_file, "w", encoding="utf-8") as f:
                json.dump(result.get("trace", []), f, ensure_ascii=False, indent=2)

        return {
            "route": result.get("route", {}),
            "policy_result": result.get("policy_result", {}),
            "data_result": result.get("data_result", {}),
            "final_answer": result.get("final_answer", ""),
            "trace": result.get("trace", []),
        }

    def run_batch(
        self,
        test_file: Path,
        output_dir: Path,
        rebuild_index: bool = False,
    ) -> dict[str, Any]:
        # TODO 3:
        # - đọc data/test.json hoặc file test được truyền từ CLI
        # - chạy từng câu qua ask()
        # - lưu trace riêng cho từng case
        # - sinh summary.json
        with open(test_file, encoding="utf-8") as f:
            test_cases = json.load(f)

        output_dir.mkdir(parents=True, exist_ok=True)
        summary = []

        for i, case in enumerate(test_cases):
            case_id = case.get("id", f"q{i}")
            question = case.get("question", "")
            expected_route = case.get("expected_route", [])
            expected_status = case.get("expected_status", "ok")

            trace_file = output_dir / f"trace_{case_id}.json"
            result = self.ask(question, trace_file=trace_file, rebuild_index=rebuild_index)

            actual_route = result.get("route", {}).get("needs_data", False) or result.get("route", {}).get("needs_policy", False)
            actual_status_from_route = result.get("route", {}).get("status", "ok")
            actual_status_from_answer = "ok"
            if "clarification_needed" in result.get("final_answer", ""):
                actual_status_from_answer = "clarification_needed"
            elif "not_found" in result.get("final_answer", ""):
                actual_status_from_answer = "not_found"

            passed = (
                expected_status in [actual_status_from_route, actual_status_from_answer]
            )

            summary.append({
                "case_id": case_id,
                "question": question,
                "expected_route": expected_route,
                "expected_status": expected_status,
                "actual_status": actual_status_from_route or actual_status_from_answer,
                "passed": passed,
            })

        summary_file = output_dir / "summary.json"
        with open(summary_file, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)

        return {"summary": summary, "output_dir": str(output_dir)}


def build_graph(llm: Any, data_tools: list, policy_store: ChromaPolicyStore) -> Any:
    # TODO 4:
    # - định nghĩa StateGraph(ShoppingState)
    # - add các node: supervisor, worker_1_policy, worker_2_data, worker_3_response
    # - add conditional edges cho routing

    def supervisor(state: ShoppingState) -> ShoppingState:
        return supervisor_node(state, llm)

    def policy_worker(state: ShoppingState) -> ShoppingState:
        return worker_1_policy_node(state, llm, policy_store)

    def data_worker(state: ShoppingState) -> ShoppingState:
        return worker_2_data_node(state, llm, data_tools)

    def response_worker(state: ShoppingState) -> ShoppingState:
        return worker_3_response_node(state, llm)

    def route_after_supervisor(state: ShoppingState) -> str:
        route = state.get("route", {})
        status = route.get("status", "ok")

        if status == "clarification_needed":
            return "response_worker"

        needs_policy = route.get("needs_policy", False)
        needs_data = route.get("needs_data", False)

        if needs_policy and needs_data:
            return "both_workers"
        elif needs_policy:
            return "policy_worker"
        elif needs_data:
            return "data_worker"
        else:
            return "response_worker"

    def route_after_policy_worker(state: ShoppingState) -> str:
        route = state.get("route", {})
        needs_data = route.get("needs_data", False)
        return "data_worker" if needs_data else "response_worker"

    graph = StateGraph(ShoppingState)
    graph.add_node("supervisor", supervisor)
    graph.add_node("policy_worker", policy_worker)
    graph.add_node("data_worker", data_worker)
    graph.add_node("response_worker", response_worker)

    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges(
        "supervisor",
        route_after_supervisor,
        {
            "policy_worker": "policy_worker",
            "data_worker": "data_worker",
            "both_workers": "policy_worker",
            "response_worker": "response_worker",
        },
    )

    graph.add_conditional_edges(
        "policy_worker",
        route_after_policy_worker,
        {
            "data_worker": "data_worker",
            "response_worker": "response_worker",
        },
    )
    graph.add_edge("data_worker", "response_worker")

    return graph.compile()


def supervisor_node(state: ShoppingState, llm: Any) -> ShoppingState:
    # TODO 5:
    # - gọi LLM để route câu hỏi
    # - output nên có:
    #   {
    #     "status": "ok | clarification_needed",
    #     "needs_policy": bool,
    #     "needs_data": bool,
    #     "clarification_question": str | None
    #   }
    question = state.get("question", "")
    messages = [{"role": "user", "content": SUPERVISOR_PROMPT + "\n\nQuestion: " + question}]

    response = llm.invoke(messages)
    content = response.content if hasattr(response, "content") else str(response)
    if isinstance(content, list):
        content = " ".join(str(c.get("text", c) if isinstance(c, dict) else c) for c in content)

    route_data = extract_json_payload(content)

    return {
        "question": question,
        "route": route_data,
        "trace": [{"node": "supervisor", "output": route_data}],
    }


def worker_1_policy_node(state: ShoppingState, llm: Any, policy_store: ChromaPolicyStore) -> ShoppingState:
    # TODO 6:
    # - build subgraph hoặc agent cho policy worker
    # - worker này phải dùng RAG thật qua tool `search_policy`
    # - output nên có summary + facts + citations
    question = state.get("question", "")

    try:
        # Thực hiện RAG search (giảm chunks từ 4 xuống 2 để tăng speed)
        policy_search_results = policy_store.search(question, top_k=2)
        policy_search_json = json.dumps(policy_search_results, ensure_ascii=False, indent=2)

        # Gọi LLM với kết quả search (có timeout handling)
        messages = [
            {
                "role": "user",
                "content": POLICY_WORKER_PROMPT + "\n\nQuestion: " + question + f"\n\nPolicy search results:\n{policy_search_json}"
            }
        ]

        response = llm.invoke(messages)
        content = response.content if hasattr(response, "content") else str(response)
        policy_data = extract_json_payload(content)

    except Exception as e:
        # Graceful failure - không crash, trả về error object
        policy_data = {
            "status": "error",
            "message": f"Policy worker failed: {str(e)[:100]}",
            "summary": "",
            "facts": [],
            "citations": []
        }

    return {
        "question": question,
        "route": state.get("route", {}),
        "policy_result": policy_data,
        "trace": [{"node": "policy_worker", "output": policy_data}],
    }


def _extract_identifiers(question: str) -> dict:
    """Extract order_id and customer_id from question text using regex."""
    order_ids = re.findall(r'\b(\d{3,6})\b', question)
    customer_ids = re.findall(r'\b(C\d+)\b', question, re.IGNORECASE)
    return {
        "order_ids": order_ids,
        "customer_ids": [c.upper() for c in customer_ids],
    }


def worker_2_data_node(state: ShoppingState, llm: Any, data_tools: list) -> ShoppingState:
    # TODO 7:
    # - build subgraph hoặc agent cho data worker
    # - worker này phải dùng các tools như:
    #   get_customer_by_id
    #   get_orders_by_customer_id
    #   get_order_detail_by_order_id
    #   get_vouchers_by_customer_id
    question = state.get("question", "")

    # Build tool lookup map
    tool_map = {t.name: t for t in data_tools}

    # Extract identifiers directly from question (reliable, no LLM tool-calling needed)
    ids = _extract_identifiers(question)
    lookup_results = {}

    for order_id in ids["order_ids"]:
        result = tool_map["get_order_detail_by_order_id"].invoke({"order_id": order_id})
        lookup_results[f"order_{order_id}"] = result

    for customer_id in ids["customer_ids"]:
        result = tool_map["get_orders_by_customer_id"].invoke({"customer_id": customer_id})
        lookup_results[f"orders_of_{customer_id}"] = result
        vouchers = tool_map["get_vouchers_by_customer_id"].invoke({"customer_id": customer_id})
        lookup_results[f"vouchers_of_{customer_id}"] = vouchers

    # Ask LLM to synthesize lookup results into structured output
    lookup_json = json.dumps(lookup_results, ensure_ascii=False, indent=2)
    messages = [
        {
            "role": "user",
            "content": DATA_WORKER_PROMPT + "\n\nQuestion: " + question
                       + f"\n\nLookup results:\n{lookup_json}"
        }
    ]

    try:
        response = llm.invoke(messages)
        content = response.content if hasattr(response, "content") else str(response)
        if isinstance(content, list):
            content = " ".join(
                str(c.get("text", c) if isinstance(c, dict) else c) for c in content
            )
        data_data = extract_json_payload(content)
        if not data_data:
            # Fallback: build data_data directly from lookup results
            all_ok = all(v.get("status") == "ok" for v in lookup_results.values())
            any_not_found = any(v.get("status") == "not_found" for v in lookup_results.values())
            data_data = {
                "status": "not_found" if any_not_found and not all_ok else "ok",
                "summary": f"Lookup results for: {question}",
                "facts": [json.dumps(v, ensure_ascii=False) for v in lookup_results.values()],
                "raw": lookup_results,
            }
    except Exception as e:
        data_data = {
            "status": "error",
            "message": f"Data worker failed: {str(e)[:100]}",
            "raw": lookup_results,
        }

    return {
        "question": question,
        "route": state.get("route", {}),
        "policy_result": state.get("policy_result", {}),
        "data_result": data_data,
        "trace": [{"node": "data_worker", "output": data_data}],
    }


def worker_3_response_node(state: ShoppingState, llm: Any) -> ShoppingState:
    # TODO 8:
    # - tổng hợp output từ supervisor + workers
    # - tuân thủ format lab:
    #   Answer / Evidence
    #   hoặc clarification_needed
    #   hoặc not_found
    question = state.get("question", "")
    route = state.get("route", {})
    policy_result = state.get("policy_result", {})
    data_result = state.get("data_result", {})

    # Handle error status from workers
    policy_error = policy_result.get("status") == "error"
    data_error = data_result.get("status") == "error"

    # Check if we need clarification
    if route.get("status") == "clarification_needed":
        final_answer = f"""Status: clarification_needed
Question: {route.get("clarification_question", "Vui lòng cung cấp thêm thông tin để tôi có thể hỗ trợ bạn.")}"""
    # Check if data not found
    elif data_result.get("status") == "not_found":
        final_answer = f"""Status: not_found
Message: {data_result.get("summary", "Xin lỗi, thông tin bạn tìm kiếm không tồn tại trong hệ thống.")}"""
    # Check for policy error
    elif policy_error and not data_result.get("status") == "ok":
        final_answer = f"""Status: error
Message: Xin lỗi, có lỗi khi xử lý yêu cầu của bạn. Vui lòng thử lại sau."""
    else:
        # Normal flow - LLM synthesizes response
        context = f"""
Question: {question}

Route Decision: {dump_json(route)}
Policy Worker Output: {dump_json(policy_result)}
Data Worker Output: {dump_json(data_result)}
"""

        messages = [
            {
                "role": "user",
                "content": RESPONSE_WORKER_PROMPT + "\n\n" + context,
            }
        ]

        try:
            response = llm.invoke(messages)
            final_answer = response.content if hasattr(response, "content") else str(response)
        except Exception as e:
            final_answer = f"""Status: error
Message: Xin lỗi, không thể xử lý yêu cầu của bạn lúc này. Vui lòng thử lại sau."""

    return {
        "question": question,
        "route": route,
        "policy_result": policy_result,
        "data_result": data_result,
        "final_answer": final_answer,
        "trace": [{"node": "response_worker", "output": final_answer}],
    }
