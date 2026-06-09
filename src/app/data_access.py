from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from langchain_core.tools import tool


class ShoppingDataStore:
    """Student scaffold for mock-data lookup."""

    def __init__(self, json_path: Path) -> None:
        # TODO 1:
        # - đọc JSON
        # - lưu `metadata`, `customers`, `orders`, `vouchers`
        # - build các index để lookup nhanh
        with open(json_path, encoding="utf-8") as f:
            data = json.load(f)

        self.metadata = data.get("metadata", {})
        self.customers_list = data.get("customers", [])
        self.orders_list = data.get("orders", [])
        self.vouchers_list = data.get("vouchers", [])

        self.customer_by_id = {c["customer_id"]: c for c in self.customers_list}
        self.order_by_id = {o["order_id"]: o for o in self.orders_list}
        self.orders_by_customer_id = {}
        for order in self.orders_list:
            cid = order["customer_id"]
            if cid not in self.orders_by_customer_id:
                self.orders_by_customer_id[cid] = []
            self.orders_by_customer_id[cid].append(order)
        self.vouchers_by_customer_id = {}
        for voucher in self.vouchers_list:
            cid = voucher["customer_id"]
            if cid not in self.vouchers_by_customer_id:
                self.vouchers_by_customer_id[cid] = []
            self.vouchers_by_customer_id[cid].append(voucher)

    def get_customer_by_id(self, customer_id: str) -> dict[str, Any]:
        # TODO 2:
        # - trả {"status":"ok","customer":...} hoặc {"status":"not_found", ...}
        if customer_id in self.customer_by_id:
            return {"status": "ok", "customer": self.customer_by_id[customer_id]}
        return {"status": "not_found", "message": f"Customer {customer_id} not found"}

    def get_orders_by_customer_id(self, customer_id: str, limit: int = 10) -> dict[str, Any]:
        # TODO 3:
        # - trả danh sách order gần nhất cho customer
        if customer_id not in self.orders_by_customer_id:
            return {"status": "not_found", "message": f"No orders found for customer {customer_id}"}
        orders = self.orders_by_customer_id[customer_id]
        return {
            "status": "ok",
            "customer_id": customer_id,
            "orders": orders[:limit],
            "total_orders": len(orders),
        }

    def get_order_detail_by_order_id(self, order_id: str) -> dict[str, Any]:
        # TODO 4:
        # - trả chi tiết một order
        if order_id in self.order_by_id:
            return {"status": "ok", "order": self.order_by_id[order_id]}
        return {"status": "not_found", "message": f"Order {order_id} not found"}

    def get_vouchers_by_customer_id(
        self,
        customer_id: str,
        only_active: bool = False,
    ) -> dict[str, Any]:
        # TODO 5:
        # - lọc voucher theo customer
        # - nếu `only_active=True` thì chỉ giữ voucher còn dùng được
        if customer_id not in self.vouchers_by_customer_id:
            return {"status": "not_found", "message": f"No vouchers found for customer {customer_id}"}
        vouchers = self.vouchers_by_customer_id[customer_id]
        if only_active:
            vouchers = [v for v in vouchers if v.get("status") == "active"]
        return {
            "status": "ok",
            "customer_id": customer_id,
            "vouchers": vouchers,
            "total_vouchers": len(vouchers),
        }


def build_data_tools(store: ShoppingDataStore) -> list:
    # TODO 6:
    # - dùng decorator @tool của LangChain
    # - wrap 4 methods lookup thành 4 tools nhỏ
    # - mô tả tool rõ ràng để LLM chọn đúng

    @tool
    def get_customer_by_id(customer_id: str) -> dict[str, Any]:
        """Get customer details by customer ID. Returns customer info or not_found status."""
        return store.get_customer_by_id(customer_id)

    @tool
    def get_orders_by_customer_id(customer_id: str, limit: int = 10) -> dict[str, Any]:
        """Get list of orders for a customer. Returns list of orders or not_found status."""
        return store.get_orders_by_customer_id(customer_id, limit)

    @tool
    def get_order_detail_by_order_id(order_id: str) -> dict[str, Any]:
        """Get detailed information about a specific order by order ID."""
        return store.get_order_detail_by_order_id(order_id)

    @tool
    def get_vouchers_by_customer_id(customer_id: str, only_active: bool = False) -> dict[str, Any]:
        """Get vouchers for a customer. Set only_active=True to get only active vouchers."""
        return store.get_vouchers_by_customer_id(customer_id, only_active)

    return [
        get_customer_by_id,
        get_orders_by_customer_id,
        get_order_detail_by_order_id,
        get_vouchers_by_customer_id,
    ]
