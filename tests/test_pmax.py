"""Tests for Performance Max campaign support."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from adloop.config import AdLoopConfig, AdsConfig, SafetyConfig


@pytest.fixture
def config():
    return AdLoopConfig(
        ads=AdsConfig(customer_id="1234567890"),
        safety=SafetyConfig(max_daily_budget=100.0),
    )


# ---------------------------------------------------------------------------
# Asset group validation
# ---------------------------------------------------------------------------


class TestValidateAssetGroup:
    def _validate(self, asset_group):
        from adloop.ads.write import _validate_asset_group

        return _validate_asset_group(asset_group)

    def test_valid_asset_group(self):
        errors = self._validate({
            "name": "Test AG",
            "final_urls": ["https://example.com"],
            "headlines": ["Headline One", "Headline Two", "Headline Three"],
            "long_headline": "This is a longer headline for Performance Max",
            "descriptions": ["Short desc", "A longer description that gives more detail about the product"],
            "business_name": "TestBiz",
        })
        assert errors == []

    def test_missing_name(self):
        errors = self._validate({
            "name": "",
            "final_urls": ["https://example.com"],
            "headlines": ["H1", "H2", "H3"],
            "long_headline": "Long headline",
            "descriptions": ["D1", "D2"],
            "business_name": "Biz",
        })
        assert any("name" in e for e in errors)

    def test_missing_final_urls(self):
        errors = self._validate({
            "name": "AG",
            "final_urls": [],
            "headlines": ["H1", "H2", "H3"],
            "long_headline": "Long headline",
            "descriptions": ["D1", "D2"],
            "business_name": "Biz",
        })
        assert any("final_urls" in e for e in errors)

    def test_too_few_headlines(self):
        errors = self._validate({
            "name": "AG",
            "final_urls": ["https://example.com"],
            "headlines": ["H1", "H2"],
            "long_headline": "Long headline",
            "descriptions": ["D1", "D2"],
            "business_name": "Biz",
        })
        assert any("headline" in e.lower() and "3" in e for e in errors)

    def test_headline_too_long(self):
        errors = self._validate({
            "name": "AG",
            "final_urls": ["https://example.com"],
            "headlines": ["H1", "H2", "This headline is way too long and exceeds the thirty character limit"],
            "long_headline": "Long headline",
            "descriptions": ["D1", "D2"],
            "business_name": "Biz",
        })
        assert any("30 chars" in e for e in errors)

    def test_missing_long_headline(self):
        errors = self._validate({
            "name": "AG",
            "final_urls": ["https://example.com"],
            "headlines": ["H1", "H2", "H3"],
            "long_headline": "",
            "descriptions": ["D1", "D2"],
            "business_name": "Biz",
        })
        assert any("long_headline" in e for e in errors)

    def test_long_headline_too_long(self):
        errors = self._validate({
            "name": "AG",
            "final_urls": ["https://example.com"],
            "headlines": ["H1", "H2", "H3"],
            "long_headline": "X" * 91,
            "descriptions": ["D1", "D2"],
            "business_name": "Biz",
        })
        assert any("long_headline" in e and "90" in e for e in errors)

    def test_too_few_descriptions(self):
        errors = self._validate({
            "name": "AG",
            "final_urls": ["https://example.com"],
            "headlines": ["H1", "H2", "H3"],
            "long_headline": "Long headline",
            "descriptions": ["D1"],
            "business_name": "Biz",
        })
        assert any("description" in e.lower() and "2" in e for e in errors)

    def test_all_descriptions_too_long_for_short_requirement(self):
        # Both descriptions > 60 chars
        errors = self._validate({
            "name": "AG",
            "final_urls": ["https://example.com"],
            "headlines": ["H1", "H2", "H3"],
            "long_headline": "Long headline",
            "descriptions": [
                "This description is definitely more than sixty characters long for sure",
                "And this second description also exceeds sixty characters as well",
            ],
            "business_name": "Biz",
        })
        assert any("≤60" in e for e in errors)

    def test_missing_business_name(self):
        errors = self._validate({
            "name": "AG",
            "final_urls": ["https://example.com"],
            "headlines": ["H1", "H2", "H3"],
            "long_headline": "Long headline",
            "descriptions": ["D1", "D2"],
            "business_name": "",
        })
        assert any("business_name" in e for e in errors)

    def test_business_name_too_long(self):
        errors = self._validate({
            "name": "AG",
            "final_urls": ["https://example.com"],
            "headlines": ["H1", "H2", "H3"],
            "long_headline": "Long headline",
            "descriptions": ["D1", "D2"],
            "business_name": "A" * 26,
        })
        assert any("business_name" in e and "25" in e for e in errors)


# ---------------------------------------------------------------------------
# PMax campaign validation in _validate_campaign
# ---------------------------------------------------------------------------


class TestValidatePMaxCampaign:
    def _validate(self, **overrides):
        from adloop.ads.write import _validate_campaign

        defaults = {
            "campaign_name": "Test PMax",
            "daily_budget": 20.0,
            "bidding_strategy": "MAXIMIZE_CONVERSIONS",
            "target_cpa": 0,
            "target_roas": 0,
            "channel_type": "PERFORMANCE_MAX",
            "keywords": None,
            "geo_target_ids": ["2276"],
            "language_ids": ["1001"],
            "asset_group": {
                "name": "AG1",
                "final_urls": ["https://example.com"],
                "headlines": ["H1", "H2", "H3"],
                "long_headline": "Long headline here",
                "descriptions": ["Short", "A longer description for the product"],
                "business_name": "TestBiz",
            },
        }
        defaults.update(overrides)
        return _validate_campaign(
            AdLoopConfig(safety=SafetyConfig(max_daily_budget=100.0)),
            **defaults,
        )

    def test_valid_pmax(self):
        errors, warnings = self._validate()
        assert errors == []

    def test_pmax_rejects_keywords(self):
        errors, _ = self._validate(
            keywords=[{"text": "test", "match_type": "EXACT"}]
        )
        assert any("keyword" in e.lower() for e in errors)

    def test_pmax_rejects_manual_cpc(self):
        errors, _ = self._validate(bidding_strategy="MANUAL_CPC")
        assert any("Performance Max" in e for e in errors)

    def test_pmax_rejects_target_spend(self):
        errors, _ = self._validate(bidding_strategy="TARGET_SPEND")
        assert any("Performance Max" in e for e in errors)

    def test_pmax_requires_asset_group(self):
        errors, _ = self._validate(asset_group=None)
        assert any("asset_group" in e for e in errors)

    def test_pmax_allows_maximize_conversion_value(self):
        errors, _ = self._validate(bidding_strategy="MAXIMIZE_CONVERSION_VALUE")
        assert errors == []

    def test_pmax_allows_target_roas(self):
        errors, _ = self._validate(
            bidding_strategy="TARGET_ROAS", target_roas=3.0
        )
        assert errors == []


# ---------------------------------------------------------------------------
# draft_campaign for PMax
# ---------------------------------------------------------------------------


class TestDraftPMaxCampaign:
    def test_draft_pmax_produces_preview(self, config):
        from adloop.ads.write import draft_campaign

        result = draft_campaign(
            config,
            customer_id="1234567890",
            campaign_name="PMax Test",
            daily_budget=20.0,
            bidding_strategy="MAXIMIZE_CONVERSIONS",
            channel_type="PERFORMANCE_MAX",
            geo_target_ids=["2276"],
            language_ids=["1001"],
            asset_group={
                "name": "AG1",
                "final_urls": ["https://example.com"],
                "headlines": ["H1", "H2", "H3"],
                "long_headline": "Long headline text",
                "descriptions": ["Short", "Longer description text here"],
                "business_name": "TestBiz",
            },
        )
        assert "plan_id" in result
        assert result["operation"] == "create_campaign"
        assert result["changes"]["channel_type"] == "PERFORMANCE_MAX"
        assert result["changes"]["asset_group"] is not None
        # Should not have ad_group_name or keywords for PMax
        assert "ad_group_name" not in result["changes"]
        assert "keywords" not in result["changes"]

    def test_draft_pmax_rejects_keywords(self, config):
        from adloop.ads.write import draft_campaign

        result = draft_campaign(
            config,
            customer_id="1234567890",
            campaign_name="PMax Test",
            daily_budget=20.0,
            bidding_strategy="MAXIMIZE_CONVERSIONS",
            channel_type="PERFORMANCE_MAX",
            keywords=[{"text": "test", "match_type": "EXACT"}],
            geo_target_ids=["2276"],
            language_ids=["1001"],
            asset_group={
                "name": "AG1",
                "final_urls": ["https://example.com"],
                "headlines": ["H1", "H2", "H3"],
                "long_headline": "Long headline text",
                "descriptions": ["Short", "Longer description text"],
                "business_name": "TestBiz",
            },
        )
        assert "error" in result


# ---------------------------------------------------------------------------
# draft_asset_group
# ---------------------------------------------------------------------------


class TestDraftAssetGroup:
    def test_draft_produces_preview(self, config):
        from adloop.ads.write import draft_asset_group

        with patch("adloop.ads.write._validate_urls", return_value={}):
            result = draft_asset_group(
                config,
                customer_id="1234567890",
                campaign_id="999",
                name="AG Test",
                final_urls=["https://example.com"],
                headlines=["H1", "H2", "H3"],
                long_headline="Long headline text here",
                descriptions=["Short", "Longer description"],
                business_name="TestBiz",
            )
        assert "plan_id" in result
        assert result["operation"] == "create_asset_group"
        # Should warn about missing images
        assert "warnings" in result
        assert any("image" in w.lower() for w in result["warnings"])

    def test_draft_rejects_missing_campaign_id(self, config):
        from adloop.ads.write import draft_asset_group

        result = draft_asset_group(
            config,
            customer_id="1234567890",
            campaign_id="",
            name="AG Test",
            final_urls=["https://example.com"],
            headlines=["H1", "H2", "H3"],
            long_headline="Long headline text here",
            descriptions=["Short", "Longer description"],
            business_name="TestBiz",
        )
        assert "error" in result

    def test_draft_validates_char_limits(self, config):
        from adloop.ads.write import draft_asset_group

        result = draft_asset_group(
            config,
            customer_id="1234567890",
            campaign_id="999",
            name="AG Test",
            final_urls=["https://example.com"],
            headlines=["H1", "H2", "This headline exceeds the thirty char limit by far"],
            long_headline="Long headline text here",
            descriptions=["Short", "Longer description"],
            business_name="TestBiz",
        )
        assert "error" in result
        assert any("30 chars" in d for d in result["details"])


# ---------------------------------------------------------------------------
# get_asset_group_performance (mocked)
# ---------------------------------------------------------------------------


class TestGetAssetGroupPerformance:
    def test_returns_enriched_data(self, config):
        mock_rows = [
            {
                "asset_group.id": 123,
                "asset_group.name": "Test AG",
                "asset_group.status": "ENABLED",
                "asset_group.ad_strength": "EXCELLENT",
                "asset_group.campaign": "customers/123/campaigns/456",
                "asset_group.primary_status": "ELIGIBLE",
                "asset_group.primary_status_reasons": [],
                "metrics.impressions": 1000,
                "metrics.clicks": 50,
                "metrics.cost_micros": 25000000,
                "metrics.conversions": 5,
                "metrics.conversions_value": 500.0,
            }
        ]

        with patch("adloop.ads.gaql.execute_query", return_value=mock_rows):
            from adloop.ads.read import get_asset_group_performance

            result = get_asset_group_performance(
                config,
                customer_id="1234567890",
                date_range_start="2026-01-01",
                date_range_end="2026-01-31",
            )

        assert result["total_asset_groups"] == 1
        ag = result["asset_groups"][0]
        assert ag["metrics.cost"] == 25.0
        assert ag["metrics.cpa"] == 5.0
        assert ag["asset_group.name"] == "Test AG"


class TestGetAssetGroupAssets:
    def test_returns_assets(self, config):
        mock_rows = [
            {
                "asset_group_asset.field_type": "HEADLINE",
                "asset_group_asset.status": "ENABLED",
                "asset_group_asset.performance_label": "BEST",
                "asset.text_asset.text": "Great Headline",
            }
        ]

        with patch("adloop.ads.gaql.execute_query", return_value=mock_rows):
            from adloop.ads.read import get_asset_group_assets

            result = get_asset_group_assets(
                config,
                customer_id="1234567890",
                asset_group_id="123",
            )

        assert result["total_assets"] == 1
        assert result["assets"][0]["asset.text_asset.text"] == "Great Headline"

    def test_requires_asset_group_id(self, config):
        from adloop.ads.read import get_asset_group_assets

        result = get_asset_group_assets(
            config,
            customer_id="1234567890",
            asset_group_id="",
        )
        assert "error" in result
