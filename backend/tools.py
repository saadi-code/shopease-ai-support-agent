import json

# ---------------------------------------------------------------------------
# Mock order database
# ---------------------------------------------------------------------------
ORDER_DATABASE = {
    "123": {
        "status": "Shipped",
        "carrier": "FedEx",
        "tracking": "FX123456789US",
        "estimated_delivery": "2024-03-15",
        "items": ["Blue Denim Jacket (M)", "White T-Shirt x2 (L)"],
    },
    "456": {
        "status": "Processing",
        "carrier": None,
        "tracking": None,
        "estimated_delivery": "2024-03-18",
        "items": ["Sony Wireless Headphones WH-1000XM5"],
    },
    "789": {
        "status": "Delivered",
        "carrier": "UPS",
        "tracking": "UP987654321US",
        "estimated_delivery": "2024-03-10",
        "items": ["Nike Air Max Running Shoes (US 10)", "Sports Socks 3-Pack"],
    },
    "321": {
        "status": "Out for Delivery",
        "carrier": "USPS",
        "tracking": "US456789123US",
        "estimated_delivery": "2024-03-13",
        "items": ["Breville Coffee Maker BES870XL"],
    },
    "654": {
        "status": "Cancelled",
        "carrier": None,
        "tracking": None,
        "estimated_delivery": None,
        "items": ["Adjustable Laptop Stand"],
    },
    "987": {
        "status": "Return Initiated",
        "carrier": "FedEx",
        "tracking": "FX999888777US",
        "estimated_delivery": None,
        "items": ["4K Smart TV 55-inch"],
    },
}


# ---------------------------------------------------------------------------
# Tool implementation
# ---------------------------------------------------------------------------

def get_order_status(order_id: str) -> dict:
    """
    Retrieve the status of an order by its ID.
    Returns order details or an error message if not found.
    """
    order_id = str(order_id).strip().lstrip("#")

    if order_id in ORDER_DATABASE:
        order = ORDER_DATABASE[order_id]
        result = {
            "found": True,
            "order_id": order_id,
            "status": order["status"],
            "items": order["items"],
        }
        if order.get("carrier"):
            result["carrier"] = order["carrier"]
            result["tracking_number"] = order["tracking"]
        if order.get("estimated_delivery"):
            result["estimated_delivery"] = order["estimated_delivery"]
        return result

    return {
        "found": False,
        "order_id": order_id,
        "message": (
            f"Order #{order_id} was not found in our system. "
            "Please double-check your order number and try again, "
            "or contact support@shopease.com for further assistance."
        ),
    }


def execute_tool(tool_name: str, tool_args: dict) -> dict:
    """Dispatch a tool call by name."""
    if tool_name == "get_order_status":
        order_id = tool_args.get("order_id", "")
        return get_order_status(order_id)
    return {"error": f"Unknown tool: {tool_name}"}


# ---------------------------------------------------------------------------
# OpenAI tool / function schema
# ---------------------------------------------------------------------------

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": (
                "Retrieve the current status and details of a customer order by its order ID. "
                "Use this whenever a customer asks about their order, shipping status, tracking, "
                "or delivery information."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "The numeric order ID (e.g., '123', '456'). Strip any leading '#' symbol.",
                    }
                },
                "required": ["order_id"],
            },
        },
    }
]
