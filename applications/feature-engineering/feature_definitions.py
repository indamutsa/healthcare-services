"""
Feast Feature Definitions for Clinical Trials Feature Store
"""

from datetime import timedelta
from feast import (
    Entity, FeatureView, FeatureService,
    FileSource, PushSource, RequestSource,
    Field, Feature
)
from feast.types import Float32, Int32, String, Bool
from feast.infra.offline_stores.file import FileOfflineStoreConfig
from feast.infra.online_stores.redis import RedisOnlineStoreConfig

# ============================================================================
# ENTITIES
# ============================================================================

patient = Entity(
    name="patient",
    description="Clinical trial patient",
    join_keys=["patient_id"],
)

# ============================================================================
# DATA SOURCES
# ============================================================================

# Patient Vitals Source (Base data)
vitals_source = FileSource(
    name="vitals_source",
    path="data/processed/patient_vitals_stream/",
    timestamp_field="timestamp",
    created_timestamp_column="created_at",
)

# Lab Results Source
labs_source = FileSource(
    name="labs_source", 
    path="data/processed/lab_results/",
    timestamp_field="timestamp",
    created_timestamp_column="created_at",
)

# Medications Source
meds_source = FileSource(
    name="meds_source",
    path="data/processed/medications/",
    timestamp_field="timestamp", 
    created_timestamp_column="created_at",
)

# Adverse Events Source (for labels)
adverse_source = FileSource(
    name="adverse_source",
    path="data/processed/adverse_events_stream/",
    timestamp_field="timestamp",
    created_timestamp_column="created_at",
)

# ============================================================================
# FEATURE VIEWS
# ============================================================================

# Temporal Features View (60+ features)
temporal_features_view = FeatureView(
    name="temporal_features",
    entities=[patient],
    ttl=timedelta(hours=72),
    schema=[
        Field(name="heart_rate_mean_1h", dtype=Float32),
        Field(name="heart_rate_std_1h", dtype=Float32),
        Field(name="heart_rate_min_1h", dtype=Float32),
        Field(name="heart_rate_max_1h", dtype=Float32),
        Field(name="heart_rate_trend_1h", dtype=Float32),
        
        Field(name="heart_rate_mean_6h", dtype=Float32),
        Field(name="heart_rate_std_6h", dtype=Float32),
        Field(name="heart_rate_min_6h", dtype=Float32),
        Field(name="heart_rate_max_6h", dtype=Float32),
        Field(name="heart_rate_trend_6h", dtype=Float32),
        
        Field(name="heart_rate_mean_24h", dtype=Float32),
        Field(name="heart_rate_std_24h", dtype=Float32),
        Field(name="heart_rate_min_24h", dtype=Float32),
        Field(name="heart_rate_max_24h", dtype=Float32),
        Field(name="heart_rate_trend_24h", dtype=Float32),
        
        # Blood pressure features
        Field(name="bp_systolic_mean_1h", dtype=Float32),
        Field(name="bp_systolic_std_1h", dtype=Float32),
        Field(name="bp_systolic_min_1h", dtype=Float32),
        Field(name="bp_systolic_max_1h", dtype=Float32),
        Field(name="bp_systolic_trend_1h", dtype=Float32),
        
        Field(name="bp_systolic_mean_6h", dtype=Float32),
        Field(name="bp_systolic_std_6h", dtype=Float32),
        Field(name="bp_systolic_min_6h", dtype=Float32),
        Field(name="bp_systolic_max_6h", dtype=Float32),
        Field(name="bp_systolic_trend_6h", dtype=Float32),
        
        Field(name="bp_systolic_mean_24h", dtype=Float32),
        Field(name="bp_systolic_std_24h", dtype=Float32),
        Field(name="bp_systolic_min_24h", dtype=Float32),
        Field(name="bp_systolic_max_24h", dtype=Float32),
        Field(name="bp_systolic_trend_24h", dtype=Float32),
        
        # Temperature features
        Field(name="temperature_mean_1h", dtype=Float32),
        Field(name="temperature_std_1h", dtype=Float32),
        Field(name="temperature_min_1h", dtype=Float32),
        Field(name="temperature_max_1h", dtype=Float32),
        Field(name="temperature_trend_1h", dtype=Float32),
        
        Field(name="temperature_mean_6h", dtype=Float32),
        Field(name="temperature_std_6h", dtype=Float32),
        Field(name="temperature_min_6h", dtype=Float32),
        Field(name="temperature_max_6h", dtype=Float32),
        Field(name="temperature_trend_6h", dtype=Float32),
        
        Field(name="temperature_mean_24h", dtype=Float32),
        Field(name="temperature_std_24h", dtype=Float32),
        Field(name="temperature_min_24h", dtype=Float32),
        Field(name="temperature_max_24h", dtype=Float32),
        Field(name="temperature_trend_24h", dtype=Float32),
        
        # SpO2 features
        Field(name="spo2_mean_1h", dtype=Float32),
        Field(name="spo2_std_1h", dtype=Float32),
        Field(name="spo2_min_1h", dtype=Float32),
        Field(name="spo2_max_1h", dtype=Float32),
        Field(name="spo2_trend_1h", dtype=Float32),
        
        Field(name="spo2_mean_6h", dtype=Float32),
        Field(name="spo2_std_6h", dtype=Float32),
        Field(name="spo2_min_6h", dtype=Float32),
        Field(name="spo2_max_6h", dtype=Float32),
        Field(name="spo2_trend_6h", dtype=Float32),
        
        Field(name="spo2_mean_24h", dtype=Float32),
        Field(name="spo2_std_24h", dtype=Float32),
        Field(name="spo2_min_24h", dtype=Float32),
        Field(name="spo2_max_24h", dtype=Float32),
        Field(name="spo2_trend_24h", dtype=Float32),
        
        # Derived temporal features
        Field(name="pulse_pressure_mean_1h", dtype=Float32),
        Field(name="pulse_pressure_std_1h", dtype=Float32),
        Field(name="pulse_pressure_trend_1h", dtype=Float32),
        
        Field(name="pulse_pressure_mean_6h", dtype=Float32),
        Field(name="pulse_pressure_std_6h", dtype=Float32),
        Field(name="pulse_pressure_trend_6h", dtype=Float32),
        
        Field(name="pulse_pressure_mean_24h", dtype=Float32),
        Field(name="pulse_pressure_std_24h", dtype=Float32),
        Field(name="pulse_pressure_trend_24h", dtype=Float32),
        
        Field(name="mean_arterial_pressure_mean_1h", dtype=Float32),
        Field(name="mean_arterial_pressure_std_1h", dtype=Float32),
        Field(name="mean_arterial_pressure_trend_1h", dtype=Float32),
        
        Field(name="mean_arterial_pressure_mean_6h", dtype=Float32),
        Field(name="mean_arterial_pressure_std_6h", dtype=Float32),
        Field(name="mean_arterial_pressure_trend_6h", dtype=Float32),
        
        Field(name="mean_arterial_pressure_mean_24h", dtype=Float32),
        Field(name="mean_arterial_pressure_std_24h", dtype=Float32),
        Field(name="mean_arterial_pressure_trend_24h", dtype=Float32),
    ],
    source=vitals_source,
)

# Lab Features View (25+ features)
lab_features_view = FeatureView(
    name="lab_features",
    entities=[patient],
    ttl=timedelta(hours=72),
    schema=[
        # WBC features
        Field(name="lab_wbc_latest", dtype=Float32),
        Field(name="lab_wbc_mean_24h", dtype=Float32),
        Field(name="lab_wbc_trend_24h", dtype=Float32),
        Field(name="lab_wbc_change_from_baseline", dtype=Float32),
        
        Field(name="lab_wbc_mean_72h", dtype=Float32),
        Field(name="lab_wbc_trend_72h", dtype=Float32),
        
        # Hemoglobin features
        Field(name="lab_hemoglobin_latest", dtype=Float32),
        Field(name="lab_hemoglobin_mean_24h", dtype=Float32),
        Field(name="lab_hemoglobin_trend_24h", dtype=Float32),
        Field(name="lab_hemoglobin_change_from_baseline", dtype=Float32),
        
        Field(name="lab_hemoglobin_mean_72h", dtype=Float32),
        Field(name="lab_hemoglobin_trend_72h", dtype=Float32),
        
        # Platelet features
        Field(name="lab_platelet_latest", dtype=Float32),
        Field(name="lab_platelet_mean_24h", dtype=Float32),
        Field(name="lab_platelet_trend_24h", dtype=Float32),
        Field(name="lab_platelet_change_from_baseline", dtype=Float32),
        
        Field(name="lab_platelet_mean_72h", dtype=Float32),
        Field(name="lab_platelet_trend_72h", dtype=Float32),
        
        # Creatinine features
        Field(name="lab_creatinine_latest", dtype=Float32),
        Field(name="lab_creatinine_mean_24h", dtype=Float32),
        Field(name="lab_creatinine_trend_24h", dtype=Float32),
        Field(name="lab_creatinine_change_from_baseline", dtype=Float32),
        
        Field(name="lab_creatinine_mean_72h", dtype=Float32),
        Field(name="lab_creatinine_trend_72h", dtype=Float32),
        
        # ALT features
        Field(name="lab_alt_latest", dtype=Float32),
        Field(name="lab_alt_mean_24h", dtype=Float32),
        Field(name="lab_alt_trend_24h", dtype=Float32),
        Field(name="lab_alt_change_from_baseline", dtype=Float32),
        
        Field(name="lab_alt_mean_72h", dtype=Float32),
        Field(name="lab_alt_trend_72h", dtype=Float32),
        
        # AST features
        Field(name="lab_ast_latest", dtype=Float32),
        Field(name="lab_ast_mean_24h", dtype=Float32),
        Field(name="lab_ast_trend_24h", dtype=Float32),
        Field(name="lab_ast_change_from_baseline", dtype=Float32),
        
        Field(name="lab_ast_mean_72h", dtype=Float32),
        Field(name="lab_ast_trend_72h", dtype=Float32),
    ],
    source=labs_source,
)

# Medication Features View (10+ features)
medication_features_view = FeatureView(
    name="medication_features",
    entities=[patient],
    ttl=timedelta(hours=72),
    schema=[
        Field(name="current_medications_count", dtype=Int32),
        Field(name="high_risk_medication_flag", dtype=Bool),
        Field(name="polypharmacy_count", dtype=Int32),
        Field(name="days_on_medication", dtype=Int32),
        
        # Specific medication flags
        Field(name="warfarin_present", dtype=Bool),
        Field(name="insulin_present", dtype=Bool),
        Field(name="opioids_present", dtype=Bool),
        Field(name="chemotherapy_present", dtype=Bool),
        
        # Interaction features
        Field(name="high_risk_drug_interaction_count", dtype=Int32),
        Field(name="medication_complexity_score", dtype=Float32),
    ],
    source=meds_source,
)

# Patient Context Features View (5+ features)
patient_context_view = FeatureView(
    name="patient_context",
    entities=[patient],
    ttl=timedelta(hours=72),
    schema=[
        Field(name="trial_site", dtype=String),
        Field(name="trial_arm", dtype=String),
        Field(name="days_since_enrollment", dtype=Int32),
        Field(name="time_of_day", dtype=Int32),
        Field(name="day_of_week", dtype=Int32),
        Field(name="enrollment_age", dtype=Int32),
        Field(name="gender", dtype=String),
    ],
    source=vitals_source,
)

# Derived Features View (20+ features)
derived_features_view = FeatureView(
    name="derived_features",
    entities=[patient],
    ttl=timedelta(hours=72),
    schema=[
        # Interaction scores
        Field(name="vital_instability_score", dtype=Float32),
        Field(name="hemodynamic_stress", dtype=Float32),
        Field(name="fever_tachycardia_interaction", dtype=Float32),
        
        # Lab abnormality scores
        Field(name="lab_abnormality_count_24h", dtype=Int32),
        Field(name="lab_abnormality_count_72h", dtype=Int32),
        Field(name="critical_lab_flag", dtype=Bool),
        
        # Vital abnormality scores
        Field(name="vital_abnormality_count_1h", dtype=Int32),
        Field(name="vital_abnormality_count_6h", dtype=Int32),
        Field(name="vital_abnormality_count_24h", dtype=Int32),
        
        # Composite scores
        Field(name="patient_risk_score", dtype=Float32),
        Field(name="clinical_stability_score", dtype=Float32),
        Field(name="treatment_response_score", dtype=Float32),
        
        # Trend indicators
        Field(name="deteriorating_trend_flag", dtype=Bool),
        Field(name="improving_trend_flag", dtype=Bool),
        Field(name="stable_trend_flag", dtype=Bool),
        
        # Alert flags
        Field(name="critical_alert_flag", dtype=Bool),
        Field(name="warning_alert_flag", dtype=Bool),
        Field(name="monitoring_alert_flag", dtype=Bool),
    ],
    source=vitals_source,
)

# Adverse Events View (for labels)
adverse_events_view = FeatureView(
    name="adverse_events",
    entities=[patient],
    ttl=timedelta(hours=72),
    schema=[
        Field(name="adverse_event_24h", dtype=Bool),
        Field(name="adverse_event_type", dtype=String),
        Field(name="adverse_event_severity", dtype=String),
    ],
    source=adverse_source,
)

# ============================================================================
# FEATURE SERVICES
# ============================================================================

# Complete feature service for ML training
ml_training_features = FeatureService(
    name="ml_training_features",
    features=[
        temporal_features_view,
        lab_features_view,
        medication_features_view,
        patient_context_view,
        derived_features_view,
        adverse_events_view,
    ],
)

# Real-time prediction features
real_time_features = FeatureService(
    name="real_time_features",
    features=[
        temporal_features_view,
        lab_features_view,
        medication_features_view,
        patient_context_view,
        derived_features_view,
    ],
)