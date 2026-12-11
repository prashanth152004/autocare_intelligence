"""SQLAlchemy ORM models for OLTP operational tables & Star Schema Warehouse."""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# =============================================================================
# Operational (OLTP) Models
# =============================================================================


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": "oltp"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    dealer_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Vehicle(Base):
    __tablename__ = "vehicles"
    __table_args__ = {"schema": "oltp"}

    vehicle_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    vin: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    model_id: Mapped[str] = mapped_column(String(20), nullable=False)
    model: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    variant: Mapped[str] = mapped_column(String(64), nullable=False)
    powertrain: Mapped[str] = mapped_column(String(32), nullable=False)
    manufacture_date: Mapped[date] = mapped_column(Date, nullable=False)
    dealer_id: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    customer_id: Mapped[str] = mapped_column(String(20), nullable=False)
    odometer_km: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    warranty_expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="Active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class TelemetryEvent(Base):
    __tablename__ = "telemetry_events"
    __table_args__ = {"schema": "oltp"}

    event_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    vehicle_id: Mapped[str] = mapped_column(String(20), ForeignKey("oltp.vehicles.vehicle_id"), nullable=False, index=True)
    event_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    rpm: Mapped[int] = mapped_column(Integer, nullable=False)
    temperature: Mapped[float] = mapped_column(Float, nullable=False)
    battery: Mapped[float] = mapped_column(Float, nullable=False)
    vibration: Mapped[float] = mapped_column(Float, nullable=False)
    is_anomaly: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    anomaly_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    abnormal_sensor: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ingestion_source: Mapped[str] = mapped_column(String(32), default="batch_seed", nullable=False)
    is_late_event: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DiagnosticEvent(Base):
    __tablename__ = "diagnostic_events"
    __table_args__ = {"schema": "oltp"}

    diagnostic_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    vehicle_id: Mapped[str] = mapped_column(String(20), ForeignKey("oltp.vehicles.vehicle_id"), nullable=False, index=True)
    event_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    component: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ServiceRecord(Base):
    __tablename__ = "service_records"
    __table_args__ = {"schema": "oltp"}

    service_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    vehicle_id: Mapped[str] = mapped_column(String(20), ForeignKey("oltp.vehicles.vehicle_id"), nullable=False, index=True)
    dealer_id: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    visit_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    issue: Mapped[str] = mapped_column(String(255), nullable=False)
    component: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    cost: Mapped[float] = mapped_column(Float, nullable=False)
    turnaround_hours: Mapped[float] = mapped_column(Float, nullable=False)
    repeat_visit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class WarrantyClaim(Base):
    __tablename__ = "warranty_claims"
    __table_args__ = {"schema": "oltp"}

    claim_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    vehicle_id: Mapped[str] = mapped_column(String(20), ForeignKey("oltp.vehicles.vehicle_id"), nullable=False, index=True)
    dealer_id: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    component: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    claim_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    is_anomaly: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    anomaly_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SparePart(Base):
    __tablename__ = "spare_parts"
    __table_args__ = {"schema": "oltp"}

    part_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    part_name: Mapped[str] = mapped_column(String(120), nullable=False)
    component_id: Mapped[str] = mapped_column(String(20), nullable=False)
    component: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    dealer_id: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    stock: Mapped[int] = mapped_column(Integer, nullable=False)
    reorder_threshold: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_monthly_demand: Mapped[int] = mapped_column(Integer, nullable=False)
    lead_time: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ServiceCase(Base):
    __tablename__ = "service_cases"
    __table_args__ = {"schema": "oltp"}

    case_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    vehicle_id: Mapped[str] = mapped_column(String(20), ForeignKey("oltp.vehicles.vehicle_id"), nullable=False, index=True)
    dealer_id: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    diagnostic_code: Mapped[str] = mapped_column(String(16), nullable=False)
    component: Mapped[str] = mapped_column(String(64), nullable=False)
    priority: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="Open", nullable=False)
    recommended_action: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = {"schema": "oltp"}

    alert_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    dedup_key: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    rule_name: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), default="Open", nullable=False, index=True)
    owner: Mapped[str | None] = mapped_column(String(64), nullable=True)
    trigger_reason: Mapped[str] = mapped_column(String(500), nullable=False)
    vehicle_id: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    dealer_id: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    component: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AlertAuditHistory(Base):
    __tablename__ = "alert_audit_history"
    __table_args__ = {"schema": "oltp"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[str] = mapped_column(String(40), ForeignKey("oltp.alerts.alert_id", ondelete="CASCADE"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MLPrediction(Base):
    __tablename__ = "ml_predictions"
    __table_args__ = {"schema": "oltp"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vehicle_id: Mapped[str] = mapped_column(String(20), ForeignKey("oltp.vehicles.vehicle_id"), nullable=False, index=True)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    failure_probability: Mapped[float] = mapped_column(Float, nullable=False)
    risk_category: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    health_score: Mapped[float] = mapped_column(Float, nullable=False)
    top_contributing_features: Mapped[str] = mapped_column(Text, nullable=False)
    predicted_component: Mapped[str | None] = mapped_column(String(64), nullable=True)
    recommended_action: Mapped[str] = mapped_column(String(255), nullable=False)
    predicted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DQCheckRun(Base):
    __tablename__ = "dq_check_runs"
    __table_args__ = {"schema": "oltp"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    dataset_name: Mapped[str] = mapped_column(String(64), nullable=False)
    check_name: Mapped[str] = mapped_column(String(120), nullable=False)
    records_checked: Mapped[int] = mapped_column(Integer, nullable=False)
    passed_count: Mapped[int] = mapped_column(Integer, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"
    __table_args__ = {"schema": "oltp"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dag_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    records_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class NotificationLog(Base):
    __tablename__ = "notification_logs"
    __table_args__ = {"schema": "oltp"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    channel: Mapped[str] = mapped_column(String(24), nullable=False)
    recipient: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    payload_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SystemSetting(Base):
    __tablename__ = "system_settings"
    __table_args__ = {"schema": "oltp"}

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


# =============================================================================
# Star Schema Warehouse (DW) Models
# =============================================================================


class DimModel(Base):
    __tablename__ = "dim_model"
    __table_args__ = {"schema": "dw"}

    model_sk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_id: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    variant: Mapped[str] = mapped_column(String(64), nullable=False)
    powertrain: Mapped[str] = mapped_column(String(32), nullable=False)
    launch_year: Mapped[int] = mapped_column(Integer, nullable=False)
    msrp_usd: Mapped[float] = mapped_column(Float, nullable=False)


class DimDealer(Base):
    __tablename__ = "dim_dealer"
    __table_args__ = {"schema": "dw"}

    dealer_sk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dealer_id: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    dealer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    region: Mapped[str] = mapped_column(String(64), nullable=False)
    city: Mapped[str] = mapped_column(String(64), nullable=False)
    tier: Mapped[str] = mapped_column(String(32), nullable=False)
    service_bays: Mapped[int] = mapped_column(Integer, nullable=False)
    sla_target_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False)


class DimCustomer(Base):
    __tablename__ = "dim_customer"
    __table_args__ = {"schema": "dw"}

    customer_sk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    segment: Mapped[str] = mapped_column(String(64), nullable=False)
    masked_email: Mapped[str] = mapped_column(String(120), nullable=False)
    masked_phone: Mapped[str] = mapped_column(String(32), nullable=False)
    region: Mapped[str] = mapped_column(String(64), nullable=False)


class DimComponent(Base):
    __tablename__ = "dim_component"
    __table_args__ = {"schema": "dw"}

    component_sk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    component_id: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    component_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    system_category: Mapped[str] = mapped_column(String(32), nullable=False)
    unit_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    base_lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False)


class DimDate(Base):
    __tablename__ = "dim_date"
    __table_args__ = {"schema": "dw"}

    date_key: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_date: Mapped[date] = mapped_column(Date, unique=True, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    quarter: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    month_name: Mapped[str] = mapped_column(String(16), nullable=False)
    week_of_year: Mapped[int] = mapped_column(Integer, nullable=False)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    is_weekend: Mapped[bool] = mapped_column(Boolean, nullable=False)


class DimVehicle(Base):
    __tablename__ = "dim_vehicle"
    __table_args__ = {"schema": "dw"}

    vehicle_sk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vehicle_id: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    vin: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    model_sk: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_model.model_sk"), nullable=False)
    dealer_sk: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_dealer.dealer_sk"), nullable=False)
    customer_sk: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_customer.customer_sk"), nullable=False)
    manufacture_date: Mapped[date] = mapped_column(Date, nullable=False)
    warranty_expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    odometer_km: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)


class FactTelemetry(Base):
    __tablename__ = "fact_telemetry"
    __table_args__ = {"schema": "dw"}

    telemetry_sk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    vehicle_sk: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_vehicle.vehicle_sk"), nullable=False, index=True)
    date_key: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_date.date_key"), nullable=False, index=True)
    event_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    rpm: Mapped[int] = mapped_column(Integer, nullable=False)
    temperature: Mapped[float] = mapped_column(Float, nullable=False)
    battery: Mapped[float] = mapped_column(Float, nullable=False)
    vibration: Mapped[float] = mapped_column(Float, nullable=False)
    is_anomaly: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    anomaly_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)


class FactService(Base):
    __tablename__ = "fact_service"
    __table_args__ = {"schema": "dw"}

    service_sk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    service_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    vehicle_sk: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_vehicle.vehicle_sk"), nullable=False, index=True)
    dealer_sk: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_dealer.dealer_sk"), nullable=False, index=True)
    component_sk: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_component.component_sk"), nullable=False)
    date_key: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_date.date_key"), nullable=False, index=True)
    cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    turnaround_hours: Mapped[float] = mapped_column(Float, nullable=False)
    repeat_visit_flag: Mapped[int] = mapped_column(Integer, nullable=False)


class FactWarranty(Base):
    __tablename__ = "fact_warranty"
    __table_args__ = {"schema": "dw"}

    warranty_sk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    claim_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    vehicle_sk: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_vehicle.vehicle_sk"), nullable=False, index=True)
    dealer_sk: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_dealer.dealer_sk"), nullable=False, index=True)
    component_sk: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_component.component_sk"), nullable=False, index=True)
    date_key: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_date.date_key"), nullable=False, index=True)
    claim_amount_usd: Mapped[float] = mapped_column(Float, nullable=False)
    claim_status: Mapped[str] = mapped_column(String(32), nullable=False)
    is_anomaly: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class FactParts(Base):
    __tablename__ = "fact_parts"
    __table_args__ = {"schema": "dw"}

    parts_sk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    part_id: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    dealer_sk: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_dealer.dealer_sk"), nullable=False, index=True)
    component_sk: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_component.component_sk"), nullable=False)
    date_key: Mapped[int] = mapped_column(Integer, ForeignKey("dw.dim_date.date_key"), nullable=False)
    stock_on_hand: Mapped[int] = mapped_column(Integer, nullable=False)
    reorder_threshold: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_monthly_demand: Mapped[int] = mapped_column(Integer, nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    shortage_gap: Mapped[int] = mapped_column(Integer, nullable=False)
