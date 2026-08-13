"""
Monitoring module with Prometheus metrics
"""

import time
from functools import wraps
from typing import Any, Callable

from fastapi import Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

# ============================================================================
# METRICS DEFINITIONS
# ============================================================================

# Request counters
REQUEST_COUNT = Counter(
    "app_requests_total", "Total number of requests", ["method", "endpoint", "status"]
)

# Request duration histogram
REQUEST_DURATION = Histogram(
    "app_request_duration_seconds",
    "Request duration in seconds",
    ["method", "endpoint"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

# Business metrics - NuocMia
NUOCMIA_ORDERS_TOTAL = Counter(
    "nuocmia_orders_total",
    "Total number of sugarcane juice orders",
    ["type"],  # 'ly' or 'lit'
)

NUOCMIA_REVENUE = Counter(
    "nuocmia_revenue_total", "Total revenue from sugarcane juice sales", ["type"]
)

# Business metrics - Parking (GiuXe)
PARKING_VEHICLES_TOTAL = Counter(
    "parking_vehicles_total",
    "Total number of vehicles parked",
    ["loai_ve"],  # 'ngay' or 'thang'
)

PARKING_ACTIVE_VEHICLES = Gauge(
    "parking_active_vehicles", "Number of currently active vehicles in parking"
)

PARKING_REVENUE = Counter(
    "parking_revenue_total", "Total revenue from parking fees", ["loai_ve"]
)

# Business metrics - Inventory (TonKho)
INVENTORY_QUANTITY = Gauge(
    "inventory_quantity",
    "Current inventory quantity",
    ["nguyenlieu_id", "ten_nguyenlieu"],
)

INVENTORY_LOW_STOCK = Gauge(
    "inventory_low_stock_count", "Number of ingredients with low stock"
)

# Database metrics
DB_QUERY_DURATION = Histogram(
    "db_query_duration_seconds",
    "Database query duration in seconds",
    ["table", "operation"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
)

DB_CONNECTIONS_ACTIVE = Gauge(
    "db_connections_active", "Number of active database connections"
)

# Error metrics
ERROR_COUNT = Counter(
    "app_errors_total", "Total number of errors", ["error_type", "endpoint"]
)


# ============================================================================
# MIDDLEWARE & DECORATORS
# ============================================================================


def monitor_endpoint(method: str, endpoint: str):
    """Decorator to monitor API endpoint performance"""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            start_time = time.time()
            status = "2xx"

            try:
                result = await func(*args, **kwargs)

                # Determine status code range
                if hasattr(result, "status_code"):
                    status_code = result.status_code
                    if 200 <= status_code < 300:
                        status = "2xx"
                    elif 300 <= status_code < 400:
                        status = "3xx"
                    elif 400 <= status_code < 500:
                        status = "4xx"
                    else:
                        status = "5xx"

                return result

            except Exception as e:
                status = "5xx"
                ERROR_COUNT.labels(error_type=type(e).__name__, endpoint=endpoint).inc()
                raise

            finally:
                duration = time.time() - start_time
                REQUEST_COUNT.labels(
                    method=method, endpoint=endpoint, status=status
                ).inc()
                REQUEST_DURATION.labels(method=method, endpoint=endpoint).observe(
                    duration
                )

        return wrapper

    return decorator


def track_db_query(table: str, operation: str):
    """Decorator to track database query performance"""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            start_time = time.time()
            try:
                return func(*args, **kwargs)
            finally:
                duration = time.time() - start_time
                DB_QUERY_DURATION.labels(table=table, operation=operation).observe(
                    duration
                )

        return wrapper

    return decorator


# ============================================================================
# FASTAPI INTEGRATION
# ============================================================================


def create_metrics_endpoint():
    """Create FastAPI endpoint for Prometheus metrics scraping"""
    from fastapi import Response

    async def metrics():
        """Prometheus metrics endpoint"""
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return metrics


def update_business_metrics(event_type: str, **kwargs):
    """Update business metrics based on events"""

    if event_type == "nuocmia_order":
        order_type = kwargs.get("type", "unknown")
        amount = kwargs.get("amount", 0)
        NUOCMIA_ORDERS_TOTAL.labels(type=order_type).inc()
        NUOCMIA_REVENUE.labels(type=order_type).inc(amount)

    elif event_type == "vehicle_parked":
        loai_ve = kwargs.get("loai_ve", "unknown")
        fee = kwargs.get("fee", 0)
        PARKING_VEHICLES_TOTAL.labels(loai_ve=loai_ve).inc()
        PARKING_REVENUE.labels(loai_ve=loai_ve).inc(fee)
        PARKING_ACTIVE_VEHICLES.inc()

    elif event_type == "vehicle_exited":
        PARKING_ACTIVE_VEHICLES.dec()

    elif event_type == "inventory_update":
        nguyenlieu_id = kwargs.get("nguyenlieu_id", "unknown")
        ten_nguyenlieu = kwargs.get("ten_nguyenlieu", "unknown")
        quantity = kwargs.get("quantity", 0)
        INVENTORY_QUANTITY.labels(
            nguyenlieu_id=nguyenlieu_id, ten_nguyenlieu=ten_nguyenlieu
        ).set(quantity)

    elif event_type == "low_stock_alert":
        INVENTORY_LOW_STOCK.inc()


# ============================================================================
# DASHBOARD DATA
# ============================================================================


def get_metrics_dashboard() -> dict:
    """Get current metrics for dashboard display"""
    return {
        "requests": {
            "total": REQUEST_COUNT._value.sum()._value,
            "by_status": {
                "2xx": sum(
                    v._value.sum()._value
                    for k, v in REQUEST_COUNT._value.items()
                    if k[2] == "2xx"
                ),
                "4xx": sum(
                    v._value.sum()._value
                    for k, v in REQUEST_COUNT._value.items()
                    if k[2] == "4xx"
                ),
                "5xx": sum(
                    v._value.sum()._value
                    for k, v in REQUEST_COUNT._value.items()
                    if k[2] == "5xx"
                ),
            },
        },
        "avg_response_time": REQUEST_DURATION.time_sum()
        / max(REQUEST_DURATION.count(), 1),
        "active_vehicles": PARKING_ACTIVE_VEHICLES._value,
        "low_stock_items": INVENTORY_LOW_STOCK._value,
        "errors_total": ERROR_COUNT._value.sum()._value,
    }
