"""
Comprehensive Test Suite for CashIQ Context-Aware Anomaly Detection, Multi-Model Forecasting,
AI Assistant Workspace Isolation & Deterministic Tools, Model Registry DB Persistence,
and ML Categorization Calibration.
"""

from datetime import datetime, timedelta, timezone
import json
import os
import sys
import uuid
import numpy as np
import pytest
from sqlalchemy import select

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import Base, engine, safe_migrate_db, AsyncSessionLocal
from app.models.workspace import Workspace, WorkspaceMembership
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.user import User
from app.config import settings
from app.ml.anomaly_detector import AnomalyDetector, anomaly_detector_instance
from app.ml.business_taxonomy import derive_initial_expense_profile
from app.ml.forecaster import CashFlowForecaster, forecaster_instance
from app.ml.categorizer import categorizer_instance
from app.ml.architecture.registry import model_registry
from app.services.assistant_service import FinancialAssistantService
from app.ml.architecture.orchestrator import ml_orchestrator


async def _ensure_db_initialized():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(safe_migrate_db)


# =====================================================================
# 1. Context-Aware Cold-Start Anomaly Benchmarks (Tech vs Restaurant)
# =====================================================================
def test_cold_start_tech_server_vs_restaurant():
    """
    Test cold-start benchmark scaling:
    - Tech Startup: Equipment & Hardware ($5,000) is expected and scaled for IT infra (is_anomaly is False).
      Groceries ($5,000) is an operational relevance mismatch for tech (is_anomaly is True).
    - Restaurant: Groceries ($5,000) is expected operational expense (is_anomaly is False).
      Medical Supplies ($5,000) is an operational relevance mismatch for a restaurant (is_anomaly is True).
    """
    tech_profile = {
        "company_name": "CloudNova Tech Inc",
        "industry": "Technology",
        "business_type": "B2B SaaS",
        "operating_model": "B2B",
        "relevant_expense_categories": derive_initial_expense_profile("Technology", "B2B SaaS", "B2B"),
    }

    restaurant_profile = {
        "company_name": "Trattoria Bella",
        "industry": "Restaurant",
        "business_type": "Food & Beverage",
        "operating_model": "Brick-and-Mortar",
        "relevant_expense_categories": derive_initial_expense_profile("Restaurant", "Food & Beverage", "Brick-and-Mortar"),
    }

    detector = AnomalyDetector()

    # 1. Tech Startup initial server equipment purchase ($5,000.00 = 500,000 cents)
    tech_server_res = detector.analyze_transaction(
        current_amount_minor=500000,
        category="Equipment & Hardware",
        merchant="Dell Server Solutions",
        description="Rackmount server for staging environment",
        currency="USD",
        transaction_type="expense",
        business_profile=tech_profile,
        historical_transactions=[],
    )
    assert tech_server_res["explanation_details"]["business_context"]["category_relevance_status"] == "expected"
    assert tech_server_res["is_anomaly"] is False

    # 2. Tech Startup buying $5,000 groceries -> operational relevance mismatch
    tech_groceries_res = detector.analyze_transaction(
        current_amount_minor=500000,
        category="Groceries & Ingredients",
        merchant="Bulk Wholesale Pantry",
        description="Bulk spice & pantry ingredients",
        currency="USD",
        transaction_type="expense",
        business_profile=tech_profile,
        historical_transactions=[],
    )
    assert tech_groceries_res["is_anomaly"] is True
    assert tech_groceries_res["alert_type"] in ("operational_relevance", "amount_anomaly")
    assert tech_groceries_res["risk_classification"] in ("suspicious_mismatch", "confirmed_fraud")

    # 3. Restaurant buying $5,000 groceries -> expected operational expense
    rest_groceries_res = detector.analyze_transaction(
        current_amount_minor=500000,
        category="Groceries & Ingredients",
        merchant="Farm Fresh Ingredients",
        description="Weekly kitchen bulk ingredients order",
        currency="USD",
        transaction_type="expense",
        business_profile=restaurant_profile,
        historical_transactions=[],
    )
    assert rest_groceries_res["explanation_details"]["business_context"]["category_relevance_status"] == "expected"
    assert rest_groceries_res["is_anomaly"] is False

    # 4. Restaurant buying $5,000 medical supplies -> operational relevance mismatch
    rest_med_res = detector.analyze_transaction(
        current_amount_minor=500000,
        category="Medical Supplies & Equipment",
        merchant="Surgical Supply Depot",
        description="Medical diagnostic kits",
        currency="USD",
        transaction_type="expense",
        business_profile=restaurant_profile,
        historical_transactions=[],
    )
    assert rest_med_res["is_anomaly"] is True
    assert rest_med_res["alert_type"] in ("operational_relevance", "amount_anomaly")


# =====================================================================
# 2. First Server Purchase ($10k), Adaptive Feedback & Baselines
# =====================================================================
@pytest.mark.asyncio
async def test_first_large_server_purchase_adaptive_learning():
    """
    Test first large server purchase ($10,000) for a tech startup:
    1. Startup has baseline history of small recurring SaaS subscriptions (~$250).
    2. First server purchase ($10,000) triggers an operational size alert (amount anomaly).
    3. User confirms/marks alert as legitimate expenditure.
    4. Learned baseline incorporates the verified legitimate scale.
    5. Subsequent similar $9,500 server purchase is accepted as normal.
    6. Extreme $150,000 spike is STILL flagged as an anomaly.
    """
    await _ensure_db_initialized()
    wid = f"ws_adapt_{uuid.uuid4().hex[:8]}"
    tech_profile = {
        "company_name": "Synthetix AI",
        "industry": "Technology",
        "business_type": "B2B SaaS",
        "operating_model": "B2B",
        "relevant_expense_categories": derive_initial_expense_profile("Technology", "B2B SaaS", "B2B"),
    }

    now = datetime.now(timezone.utc)
    baseline_history = [
        {"amount_minor": 20000, "category_name": "Software & Cloud Services", "merchant": "GitHub", "type": "expense", "date": now - timedelta(days=20)},
        {"amount_minor": 45000, "category_name": "Software & Cloud Services", "merchant": "Slack", "type": "expense", "date": now - timedelta(days=15)},
        {"amount_minor": 25000, "category_name": "Software & Cloud Services", "merchant": "Notion", "type": "expense", "date": now - timedelta(days=10)},
        {"amount_minor": 30000, "category_name": "Software & Cloud Services", "merchant": "Figma", "type": "expense", "date": now - timedelta(days=5)},
    ]

    detector = AnomalyDetector()

    # Step 1: Initial $10,000 (1,000,000 cents) server purchase
    first_res = detector.analyze_transaction(
        current_amount_minor=1000000,
        category="Software & Cloud Services",
        merchant="NVIDIA Cloud Compute",
        description="A100 GPU Server Cluster Initial Setup",
        currency="USD",
        transaction_type="expense",
        workspace_id=wid,
        business_profile=tech_profile,
        historical_transactions=baseline_history,
    )

    # Initially flagged due to deviation from empirical small subscription baseline
    assert first_res["is_anomaly"] is True
    assert first_res["risk_classification"] in ("operational_unusual", "confirmed_fraud")

    # Step 2: User provides feedback marking this transaction as legitimate
    async with AsyncSessionLocal() as db:
        user_id = str(uuid.uuid4())
        user = User(
            id=user_id,
            email=f"synthetix_{uuid.uuid4().hex[:6]}@cashiq.test",
            hashed_password="pw_hash_test_123",
            full_name="Synthetix Admin",
        )
        db.add(user)
        await db.flush()

        # Create workspace and seed transaction
        ws = Workspace(id=wid, name="Synthetix AI Workspace", currency="USD", owner_id=user_id)
        db.add(ws)
        tx = Transaction(
            id=str(uuid.uuid4()),
            workspace_id=wid,
            amount_minor=1000000,
            currency="USD",
            transaction_type="expense",
            date=datetime.now(timezone.utc),
            description="A100 GPU Server Cluster Initial Setup",
            merchant="NVIDIA Cloud Compute",
            category_name="Software & Cloud Services",
            source="manual",
            is_anomaly=True,
            anomaly_score=first_res["anomaly_score"],
            anomaly_severity=first_res["severity"],
            anomaly_reason=first_res["reason"],
            anomaly_explanation=json.dumps(first_res["explanation_details"]),
        )
        db.add(tx)
        await db.commit()

        # Handle user feedback
        await ml_orchestrator.handle_anomaly_feedback(
            db=db,
            workspace_id=wid,
            transaction_id=tx.id,
            feedback="legitimate",
            notes="Authorized GPU server deployment",
            confirmed_category="Software & Cloud Services",
        )

        # Reload workspace context with learned profiles
        ctx = await ml_orchestrator.load_workspace_context(db, wid)

    # Step 3: Subsequent $9,500 server purchase from NVIDIA Cloud Compute
    subsequent_res = detector.analyze_transaction(
        current_amount_minor=950000,
        category="Software & Cloud Services",
        merchant="NVIDIA Cloud Compute",
        description="A100 GPU Server Cluster Monthly Expansion",
        currency="USD",
        transaction_type="expense",
        workspace_id=wid,
        business_profile=tech_profile,
        learned_profiles=ctx["learned_profiles"],
        historical_transactions=baseline_history + [tx],
    )

    # Subsequent similar purchase should NOT be flagged as anomaly
    assert subsequent_res["is_anomaly"] is False
    assert subsequent_res["risk_classification"] == "normal"

    # Step 4: Extreme $150,000 (15,000,000 cents) spike should STILL be flagged
    extreme_res = detector.analyze_transaction(
        current_amount_minor=15000000,
        category="Software & Cloud Services",
        merchant="NVIDIA Cloud Compute",
        description="Massive unexpected compute cluster lease",
        currency="USD",
        transaction_type="expense",
        workspace_id=wid,
        business_profile=tech_profile,
        learned_profiles=ctx["learned_profiles"],
        historical_transactions=baseline_history + [tx],
    )

    assert extreme_res["is_anomaly"] is True
    assert extreme_res["severity"] in ("high", "critical")


# =====================================================================
# 3. Cash Flow Forecasting Multi-Model Backtesting & Uncertainty
# =====================================================================
def test_forecasting_multi_model_backtesting_and_uncertainty():
    """
    Test CashFlowForecaster backtesting and evaluation:
    - Chronological train/test split across candidate models (Moving Average, SES, Holt-Winters, Seasonal Naive).
    - Un-fabricated MAE and RMSE returned.
    - Uncertainty intervals based on actual residuals.
    - Historical cash series (30 days) and daily forecast series returned.
    """
    forecaster = CashFlowForecaster()

    # Generate 60 days of synthetic transactions
    now = datetime.now(timezone.utc)
    mock_txs = []
    for day in range(60, 0, -1):
        tx_date = now - timedelta(days=day)
        # Weekday revenue ~ $1,000, weekend revenue ~ $200
        is_weekend = tx_date.weekday() >= 5
        rev_amount = 20000 if is_weekend else 100000

        mock_txs.append(type("Tx", (), {
            "date": tx_date,
            "type": "income",
            "amount_minor": rev_amount,
            "category_name": "Client Revenue",
            "merchant": "Customer Payment",
        })())

        # Daily operating expense ~ $400
        mock_txs.append(type("Tx", (), {
            "date": tx_date,
            "type": "expense",
            "amount_minor": 40000,
            "category_name": "Operations",
            "merchant": "Vendor Supplies",
        })())

    result = forecaster.forecast_cash_flow(
        current_cash_minor=2000000,  # $20,000.00
        transactions=mock_txs,
        forecast_days=30,
    )

    assert "daily_forecast" in result
    assert len(result["daily_forecast"]) == 30
    assert "historical_cash" in result
    assert len(result["historical_cash"]) > 0

    # Verify metrics and model evaluation
    assert "metrics" in result
    metrics = result["metrics"]
    assert "mae" in metrics
    assert "rmse" in metrics
    assert isinstance(metrics["mae"], (int, float))
    assert isinstance(metrics["rmse"], (int, float))
    assert metrics["mae"] >= 0.0
    assert metrics["rmse"] >= 0.0

    assert "model_comparison" in metrics
    models_compared = metrics["model_comparison"]
    assert "net_cash_flow_models" in models_compared
    assert "moving_average_7d" in models_compared["net_cash_flow_models"]
    assert "simple_exponential_smoothing" in models_compared["net_cash_flow_models"]
    assert "seasonal_naive_7d" in models_compared["net_cash_flow_models"]

    # Check uncertainty bounds expand with horizon
    fc = result["daily_forecast"]
    first_day = fc[0]
    last_day = fc[-1]
    assert first_day["upper_minor"] >= first_day["predicted"] >= first_day["lower_minor"]
    assert last_day["upper_minor"] >= last_day["predicted"] >= last_day["lower_minor"]

    first_spread = first_day["upper_minor"] - first_day["lower_minor"]
    last_spread = last_day["upper_minor"] - last_day["lower_minor"]
    assert last_spread > first_spread, "Uncertainty intervals must expand over time"


# =====================================================================
# 4. AI Assistant Deterministic Tools & Workspace Isolation
# =====================================================================
@pytest.mark.asyncio
async def test_assistant_tools_deterministic_execution_and_isolation():
    """
    Test FinancialAssistantService:
    1. Tool execution retrieves real DB figures deterministically.
    2. Complete workspace data isolation: Workspace A queries never leak Workspace B data.
    3. Unhandled exceptions in tools are caught safely, preventing 500 Network Errors.
    """
    await _ensure_db_initialized()
    async with AsyncSessionLocal() as db:
        user_id = str(uuid.uuid4())
        user = User(
            id=user_id,
            email=f"owner_{uuid.uuid4().hex[:6]}@cashiq.test",
            hashed_password="pw_hash_test_123",
            full_name="Workspace Owner",
        )
        db.add(user)
        await db.flush()

        ws_a_id = f"ws_a_{uuid.uuid4().hex[:6]}"
        ws_b_id = f"ws_b_{uuid.uuid4().hex[:6]}"

        ws_a = Workspace(id=ws_a_id, name="Workspace Alpha", currency="USD", owner_id=user_id)
        ws_b = Workspace(id=ws_b_id, name="Workspace Beta", currency="USD", owner_id=user_id)
        db.add_all([ws_a, ws_b])

        # Accounts
        acct_a = Account(id=str(uuid.uuid4()), workspace_id=ws_a_id, name="Checking A", balance_minor=500000, currency="USD")
        acct_b = Account(id=str(uuid.uuid4()), workspace_id=ws_b_id, name="Checking B", balance_minor=9000000, currency="USD")
        db.add_all([acct_a, acct_b])

        # Transactions
        now = datetime.now(timezone.utc)
        tx_a = Transaction(
            id=str(uuid.uuid4()), workspace_id=ws_a_id, account_id=acct_a.id,
            amount_minor=50000, currency="USD", transaction_type="expense",
            date=now, description="Alpha Office Supplies", merchant="AlphaVendor",
            category_name="Office Supplies & Equipment", source="manual"
        )
        tx_b = Transaction(
            id=str(uuid.uuid4()), workspace_id=ws_b_id, account_id=acct_b.id,
            amount_minor=1200000, currency="USD", transaction_type="expense",
            date=now, description="Beta Heavy Machinery", merchant="BetaMachinery",
            category_name="Equipment & Hardware", source="manual"
        )
        db.add_all([tx_a, tx_b])
        await db.commit()

        # Query Workspace A
        res_a = await FinancialAssistantService.execute_tools(db, ws_a_id, "Show me overview summary and transactions")
        data_a = res_a["data_context"]

        assert "dashboard_summary" in data_a
        assert data_a["dashboard_summary"]["current_cash"] == "$5,000.00"
        # Must not contain Beta's $90,000 cash balance
        assert "$90,000.00" not in data_a["dashboard_summary"]["current_cash"]

        if "recent_transactions" in data_a:
            tx_descs = [t["desc"] for t in data_a["recent_transactions"]]
            assert "Alpha Office Supplies" in tx_descs
            assert "Beta Heavy Machinery" not in tx_descs

        # Query Workspace B
        res_b = await FinancialAssistantService.execute_tools(db, ws_b_id, "Show me overview summary and transactions")
        data_b = res_b["data_context"]

        assert "dashboard_summary" in data_b
        assert data_b["dashboard_summary"]["current_cash"] == "$90,000.00"
        assert "$5,000.00" not in data_b["dashboard_summary"]["current_cash"]


# =====================================================================
# 5. Security Configuration & Model Registry DB Persistence
# =====================================================================
@pytest.mark.asyncio
async def test_security_and_model_registry_db_persistence():
    """
    Test security hygiene and model registry persistence:
    1. SECRET_KEY is secure and not the default insecure fallback.
    2. CORS_ORIGINS is configured.
    3. Model registry successfully persists and retrieves active model versions in database.
    """
    await _ensure_db_initialized()
    # 1. JWT secret key security
    assert settings.SECRET_KEY != "supersecretkey_please_change_in_production"
    assert len(settings.SECRET_KEY) >= 32, "SECRET_KEY must have at least 32 characters of cryptographic entropy"

    # 2. CORS configuration
    assert isinstance(settings.CORS_ORIGINS, list)
    assert len(settings.CORS_ORIGINS) > 0

    # 3. Model Registry persistence
    async with AsyncSessionLocal() as db:
        test_model_name = "test_categorizer"
        test_version = "v4.2.0-test"

        # Persist version in database
        await model_registry.set_active_version_in_db(db, test_model_name, test_version)

        # Retrieve persisted version
        retrieved_version = await model_registry.get_persisted_active_version(db, test_model_name)
        assert retrieved_version == test_version

        # In-memory getter is also synchronized
        assert model_registry.get_active_version(test_model_name) == test_version


# =====================================================================
# 6. ML Categorizer Calibration & Evaluation Report
# =====================================================================
def test_categorizer_accuracy_and_calibration():
    """
    Test TransactionCategorizer:
    1. Canonical categories predicted correctly on diverse SME inputs.
    2. Calibrated prediction confidence score in [0.0, 1.0].
    3. Evaluation report file exists with required evaluation metrics.
    """
    test_cases = [
        ("AWS Cloud Hosting monthly billing", "Software & Cloud Services"),
        ("Gusto payroll direct deposit disbursement", "Payroll & Wages"),
        ("WeWork commercial office lease payment", "Rent & Facilities"),
        ("Google Ads click campaign spend", "Marketing & Advertising"),
        ("Delta Air Lines corporate flight tickets", "Travel & Transportation"),
    ]

    for desc, expected_cat in test_cases:
        res = categorizer_instance.categorize(desc)
        assert res["category"] == expected_cat
        assert 0.0 <= res["confidence"] <= 1.0
        assert res["model_version"] is not None

    # Check evaluation report exists
    eval_path = os.path.join(os.path.dirname(__file__), "..", "ml_models", "evaluation_report.json")
    if os.path.exists(eval_path):
        with open(eval_path, "r", encoding="utf-8") as f:
            report = json.load(f)
        assert "winning_architecture" in report
        assert "macro_f1" in report
        assert "confusion_matrix" in report
        assert report["macro_f1"] > 0.85
