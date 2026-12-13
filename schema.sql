-- VENDORSCORE DATABASE SCHEMA V2 (approved, locked). PostgreSQL.
-- ONLY change vs the supplied script: added the missing comma after the transactions.data_source CHECK
-- clause (the original did not parse). No tables or columns were renamed, added or removed.

CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL CHECK (role IN ('vendor', 'lender', 'admin')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE vendors (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    business_name VARCHAR(255) NOT NULL,
    business_type VARCHAR(100),
    nic_code VARCHAR(10),
    city VARCHAR(100),
    years_in_operation NUMERIC(4,1),
    onboarding_date DATE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE financial_accounts (
    id SERIAL PRIMARY KEY,
    vendor_id INT NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
    institution_type VARCHAR(100) NOT NULL,
    account_type VARCHAR(50) NOT NULL CHECK (account_type IN ('SAVINGS', 'CURRENT')),
    masked_identifier VARCHAR(50) NOT NULL,
    consent_reference VARCHAR(255) UNIQUE NOT NULL,
    consent_status VARCHAR(50) NOT NULL CHECK (consent_status IN ('ACTIVE', 'REVOKED', 'EXPIRED')),
    data_start_date DATE NOT NULL,
    data_end_date DATE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE counterparties (
    id SERIAL PRIMARY KEY,
    vendor_id INT NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
    counterparty_hash VARCHAR(255) NOT NULL,
    counterparty_type VARCHAR(50) CHECK (counterparty_type IN ('INDIVIDUAL', 'BUSINESS', 'UNKNOWN')),
    is_declared_business_partner BOOLEAN DEFAULT FALSE,
    first_seen TIMESTAMP WITH TIME ZONE,
    last_seen TIMESTAMP WITH TIME ZONE,
    transaction_count INT DEFAULT 1,
    UNIQUE(vendor_id, counterparty_hash)
);

CREATE TABLE transactions (
    id SERIAL PRIMARY KEY,
    financial_account_id INT NOT NULL REFERENCES financial_accounts(id) ON DELETE CASCADE,
    vendor_id INT NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
    counterparty_id INT REFERENCES counterparties(id),
    transaction_date TIMESTAMP WITH TIME ZONE NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    transaction_type VARCHAR(10) NOT NULL CHECK (transaction_type IN ('CREDIT', 'DEBIT')),
    channel VARCHAR(50) NOT NULL CHECK (channel IN ('UPI', 'BANK_TRANSFER', 'CASH', 'OTHER')),
    data_source VARCHAR(50) NOT NULL DEFAULT 'SIMULATED_AA'
        CHECK (data_source IN ('SIMULATED_AA', 'STATEMENT_UPLOAD', 'MANUAL_TAG')),
    raw_narration TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_transactions_vendor_date ON transactions(vendor_id, transaction_date);
CREATE INDEX idx_transactions_counterparty ON transactions(counterparty_id);

CREATE TABLE transaction_classifications (
    id SERIAL PRIMARY KEY,
    transaction_id INT NOT NULL REFERENCES transactions(id) ON DELETE CASCADE,
    classification VARCHAR(50) NOT NULL CHECK (classification IN (
        'CUSTOMER_SALE', 'SUPPLIER_PAYMENT', 'BUSINESS_EXPENSE',
        'PERSONAL_TRANSFER', 'POSSIBLE_CIRCULAR_TRANSACTION', 'OTHER'
    )),
    confidence_score NUMERIC(5,2) CHECK (confidence_score >= 0 AND confidence_score <= 100),
    classification_method VARCHAR(50) NOT NULL,
    model_version VARCHAR(50) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_classification_active ON transaction_classifications(transaction_id, is_active);

CREATE TABLE monthly_business_metrics (
    id SERIAL PRIMARY KEY,
    vendor_id INT NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
    metric_month DATE NOT NULL,
    total_inflow NUMERIC(12,2) DEFAULT 0,
    verified_business_inflow NUMERIC(12,2) DEFAULT 0,
    business_expenses NUMERIC(12,2) DEFAULT 0,
    operational_surplus NUMERIC(12,2) DEFAULT 0,
    existing_debt_service NUMERIC(12,2) DEFAULT 0,
    net_available_cash_flow NUMERIC(12,2) DEFAULT 0,
    active_business_days INT DEFAULT 0 CHECK (active_business_days >= 0 AND active_business_days <= 31),
    business_transaction_count INT DEFAULT 0,
    unique_payers INT DEFAULT 0,
    top_counterparty_inflow_share NUMERIC(5,2) CHECK (top_counterparty_inflow_share >= 0 AND top_counterparty_inflow_share <= 100),
    top_5_counterparty_inflow_share NUMERIC(5,2) CHECK (top_5_counterparty_inflow_share >= 0 AND top_5_counterparty_inflow_share <= 100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(vendor_id, metric_month)
);

CREATE TABLE credit_obligations (
    id SERIAL PRIMARY KEY,
    vendor_id INT NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
    obligation_type VARCHAR(50) NOT NULL,
    monthly_payment NUMERIC(12,2) NOT NULL,
    outstanding_amount NUMERIC(12,2),
    status VARCHAR(30) NOT NULL CHECK (status IN ('ACTIVE', 'CLOSED', 'UNKNOWN')),
    data_source VARCHAR(50) NOT NULL CHECK (data_source IN ('SIMULATED', 'AA_DERIVED', 'MANUAL')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE integrity_signals (
    id SERIAL PRIMARY KEY,
    vendor_id INT NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
    evaluation_date DATE NOT NULL,
    payer_diversity_ratio NUMERIC(5,2) CHECK (payer_diversity_ratio >= 0 AND payer_diversity_ratio <= 100),
    rapid_round_trip_count INT DEFAULT 0,
    structuring_spike_score NUMERIC(5,2) DEFAULT 0 CHECK (structuring_spike_score >= 0 AND structuring_spike_score <= 100),
    dormant_period_flag BOOLEAN DEFAULT FALSE,
    potential_circular_risk_flag BOOLEAN DEFAULT FALSE,
    integrity_score NUMERIC(5,2) NOT NULL CHECK (integrity_score >= 0 AND integrity_score <= 100),
    integrity_explanation TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE vendor_scores (
    id SERIAL PRIMARY KEY,
    vendor_id INT NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
    score_date DATE NOT NULL,
    analysis_period_start DATE NOT NULL,
    analysis_period_end DATE NOT NULL,
    scoring_version VARCHAR(50) NOT NULL,
    vendor_score INT NOT NULL CHECK (vendor_score >= 0 AND vendor_score <= 100),
    score_band VARCHAR(1) NOT NULL CHECK (score_band IN ('A', 'B', 'C')),
    data_confidence INT NOT NULL CHECK (data_confidence >= 0 AND data_confidence <= 100),
    comp_business_activity INT NOT NULL CHECK (comp_business_activity >= 0 AND comp_business_activity <= 100),
    comp_cash_flow_health INT NOT NULL CHECK (comp_cash_flow_health >= 0 AND comp_cash_flow_health <= 100),
    comp_transaction_integrity INT NOT NULL CHECK (comp_transaction_integrity >= 0 AND comp_transaction_integrity <= 100),
    comp_credit_capacity INT NOT NULL CHECK (comp_credit_capacity >= 0 AND comp_credit_capacity <= 100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_vendor_score_run UNIQUE(vendor_id, score_date, scoring_version)
);

CREATE TABLE score_explanations (
    id SERIAL PRIMARY KEY,
    vendor_score_id INT NOT NULL REFERENCES vendor_scores(id) ON DELETE CASCADE,
    impact_type VARCHAR(20) NOT NULL CHECK (impact_type IN ('POSITIVE', 'NEGATIVE')),
    metric_involved VARCHAR(100) NOT NULL,
    explanation_text TEXT NOT NULL,
    score_impact INT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE recommendations (
    id SERIAL PRIMARY KEY,
    vendor_id INT NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
    vendor_score_id INT REFERENCES vendor_scores(id) ON DELETE CASCADE,
    recommendation_text TEXT NOT NULL,
    reasoning TEXT NOT NULL,
    target_metric VARCHAR(100),
    current_value NUMERIC(12,2),
    target_value NUMERIC(12,2),
    status VARCHAR(20) NOT NULL CHECK (status IN ('ACTIVE', 'COMPLETED', 'DISMISSED')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE loan_application_packages (
    id SERIAL PRIMARY KEY,
    vendor_id INT NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
    vendor_score_id INT NOT NULL REFERENCES vendor_scores(id),
    generated_date DATE NOT NULL,
    package_status VARCHAR(50) NOT NULL CHECK (package_status IN ('DRAFT', 'SUBMITTED_TO_LENDER', 'EXPIRED')),
    vendor_score_snapshot INT NOT NULL,
    score_band_snapshot VARCHAR(1) NOT NULL,
    data_confidence_snapshot INT NOT NULL,
    verified_inflow_snapshot NUMERIC(12,2) NOT NULL,
    operational_surplus_snapshot NUMERIC(12,2) NOT NULL,
    net_available_cash_flow_snapshot NUMERIC(12,2) NOT NULL,
    growth_trajectory VARCHAR(50) NOT NULL CHECK (growth_trajectory IN ('GROWING', 'STABLE', 'DECLINING', 'SEASONAL')),
    underwriting_observations TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_lender_packages_vendor ON loan_application_packages(vendor_id);
