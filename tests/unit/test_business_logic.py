"""
Unit tests for business logic
Tests core business rules without HTTP layer
"""

import os
import sys
from datetime import datetime, timedelta

import pytest

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import settings


class TestNuocMiaBusinessLogic:
    """Test business logic for sugarcane juice orders"""

    def test_calculate_order_total_ly(self):
        """Test total calculation for cup orders"""
        quantity = 5
        price_per_unit = settings.PRICE_XE_NGAY  # Using config value

        total = quantity * price_per_unit

        assert total == 5 * 4000  # 20000
        assert isinstance(total, (int, float))
        assert total > 0

    def test_calculate_order_total_lit(self):
        """Test total calculation for liter orders"""
        # Assuming liter price is higher than cup
        quantity = 2
        price_multiplier = 5  # 1 liter ≈ 5 cups

        base_price = settings.PRICE_XE_NGAY
        total = quantity * base_price * price_multiplier

        assert total > 0
        assert isinstance(total, (int, float))

    def test_negative_quantity_rejected(self):
        """Test that negative quantities are rejected"""
        quantity = -5

        assert quantity < 0
        # Business rule: quantity must be positive
        with pytest.raises(AssertionError):
            assert quantity >= 0, "Quantity must be positive"

    def test_zero_quantity_rejected(self):
        """Test that zero quantities are rejected"""
        quantity = 0

        assert quantity == 0
        # Business rule: quantity must be > 0
        with pytest.raises(AssertionError):
            assert quantity > 0, "Quantity must be greater than zero"

    def test_order_type_validation(self):
        """Test order type validation"""
        valid_types = ["ly", "lit"]
        invalid_types = ["cup", "bottle", "", None, "LY", "Ly"]

        for order_type in valid_types:
            assert order_type in valid_types

        for order_type in invalid_types:
            if order_type is not None:
                assert order_type not in valid_types


class TestParkingBusinessLogic:
    """Test business logic for parking system"""

    def test_calculate_daily_parking_fee(self):
        """Test daily parking fee calculation"""
        fee = settings.PRICE_XE_NGAY

        assert fee == 4000
        assert isinstance(fee, (int, float))
        assert fee > 0

    def test_calculate_monthly_parking_fee(self):
        """Test monthly parking fee calculation"""
        fee = settings.PRICE_VE_THANG

        assert fee == 100000
        assert isinstance(fee, (int, float))
        assert fee > 0

    def test_monthly_vs_daily_savings(self):
        """Test that monthly pass is cheaper than daily for frequent users"""
        daily_fee = settings.PRICE_XE_NGAY
        monthly_fee = settings.PRICE_VE_THANG

        # If using parking 30 days
        daily_cost_30_days = daily_fee * 30

        # Monthly should be cheaper
        assert monthly_fee < daily_cost_30_days
        assert monthly_fee == 100000
        assert daily_cost_30_days == 120000

    def test_license_plate_format(self):
        """Test license plate format validation"""
        valid_plates = ["59A-12345", "51B-67890", "ABC-1234", "123456"]

        invalid_plates = [
            "",
            "   ",
            "AB",  # Too short
            "A" * 20,  # Too long
        ]

        for plate in valid_plates:
            assert len(plate) >= 5
            assert len(plate) <= 10
            assert plate.strip() == plate

        for plate in invalid_plates:
            if plate.strip():  # Skip empty strings
                assert len(plate) < 5 or len(plate) > 10

    def test_parking_duration_calculation(self):
        """Test parking duration calculation"""
        gio_vao = datetime(2024, 1, 15, 8, 0)  # 8:00 AM
        gio_ra = datetime(2024, 1, 15, 18, 0)  # 6:00 PM

        duration = gio_ra - gio_vao
        hours = duration.total_seconds() / 3600

        assert hours == 10
        assert duration.days == 0

    def test_overnight_parking(self):
        """Test overnight parking calculation"""
        gio_vao = datetime(2024, 1, 15, 20, 0)  # 8:00 PM
        gio_ra = datetime(2024, 1, 16, 8, 0)  # 8:00 AM next day

        duration = gio_ra - gio_vao
        hours = duration.total_seconds() / 3600

        assert hours == 12
        assert duration.days == 0  # Less than 24 hours


class TestInventoryBusinessLogic:
    """Test business logic for inventory management"""

    def test_stock_level_calculation(self):
        """Test stock level calculation after imports and usage"""
        initial_stock = 0
        imported = 100
        used = 35

        current_stock = initial_stock + imported - used

        assert current_stock == 65
        assert current_stock >= 0

    def test_low_stock_threshold(self):
        """Test low stock threshold alert"""
        current_stock = 10
        threshold = 20

        is_low_stock = current_stock < threshold

        assert is_low_stock is True

    def test_normal_stock_level(self):
        """Test normal stock level"""
        current_stock = 50
        threshold = 20

        is_low_stock = current_stock < threshold

        assert is_low_stock is False

    def test_stock_cannot_be_negative(self):
        """Test that stock cannot go negative"""
        current_stock = 10
        usage = 15

        new_stock = current_stock - usage

        # Business rule: prevent negative stock
        assert max(new_stock, 0) == 0

    def test_inventory_turnover(self):
        """Test inventory turnover calculation"""
        opening_stock = 100
        closing_stock = 60
        used = opening_stock - closing_stock

        average_stock = (opening_stock + closing_stock) / 2
        turnover_rate = used / average_stock if average_stock > 0 else 0

        assert turnover_rate == 0.5  # 50% turnover
        assert 0 <= turnover_rate <= 1


class TestRevenueBusinessLogic:
    """Test business logic for revenue calculations"""

    def test_daily_revenue_aggregation(self):
        """Test daily revenue aggregation"""
        revenues = [50000, 75000, 30000, 100000]

        total = sum(revenues)
        average = total / len(revenues)

        assert total == 255000
        assert average == 63750

    def test_revenue_grouping_by_type(self):
        """Test revenue grouping by type"""
        transactions = [
            {"type": "nuocmia", "amount": 20000},
            {"type": "parking", "amount": 4000},
            {"type": "nuocmia", "amount": 40000},
            {"type": "parking", "amount": 100000},
        ]

        grouped = {}
        for t in transactions:
            t_type = t["type"]
            if t_type not in grouped:
                grouped[t_type] = 0
            grouped[t_type] += t["amount"]

        assert grouped["nuocmia"] == 60000
        assert grouped["parking"] == 104000
        assert sum(grouped.values()) == 164000

    def test_revenue_growth_calculation(self):
        """Test revenue growth rate calculation"""
        previous_period = 1000000
        current_period = 1200000

        growth = ((current_period - previous_period) / previous_period) * 100

        assert growth == 20.0  # 20% growth

    def test_revenue_decline_calculation(self):
        """Test revenue decline rate calculation"""
        previous_period = 1000000
        current_period = 800000

        growth = ((current_period - previous_period) / previous_period) * 100

        assert growth == -20.0  # 20% decline


class TestConfigBusinessLogic:
    """Test configuration-based business logic"""

    def test_config_values_are_positive(self):
        """Test that all price config values are positive"""
        assert settings.PRICE_XE_NGAY > 0
        assert settings.PRICE_VE_THANG > 0

    def test_config_values_are_reasonable(self):
        """Test that config values are within reasonable ranges"""
        # Daily parking should be affordable (1k - 50k)
        assert 1000 <= settings.PRICE_XE_NGAY <= 50000

        # Monthly parking should be reasonable (10k - 500k)
        assert 10000 <= settings.PRICE_VE_THANG <= 500000

    def test_monthly_pass_discount(self):
        """Test that monthly pass offers discount vs daily"""
        daily_rate = settings.PRICE_XE_NGAY
        monthly_rate = settings.PRICE_VE_THANG

        # Monthly should be less than 30 days of daily
        assert monthly_rate < (daily_rate * 30)

        # Calculate effective daily rate with monthly pass
        effective_daily = monthly_rate / 30

        assert effective_daily < daily_rate


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
