# EcoMind AI – Development and academic project plan

## Problem statement
Industrial teams may have energy, water, fuel and production data spread across separate systems. This prototype brings sample or authorized operational data into one analytics platform and demonstrates forecasting, anomaly detection, emissions estimation and evidence-based recommendations.

## Primary alignment
- Theme 5: AI and ML for industrial productivity and sustainability.
- Supporting alignment: Theme 2 (energy security), Theme 3 (decarbonisation), Theme 4 (resource conservation and circularity), Theme 6 (future industrial infrastructure).

## Objectives
1. Centralize industrial energy and resource readings.
2. Forecast short-term energy consumption.
3. Flag unusual energy readings for investigation.
4. Estimate emissions from documented activity data and emission factors.
5. Present recommendations with evidence and limitations.
6. Support multi-factory visibility and reporting.

## Suggested 12-week schedule
1. Week 1: requirements, objectives, use cases and architecture.
2. Week 2: database and UI design.
3. Weeks 3–4: frontend pages and dashboard.
4. Weeks 5–6: APIs, database, upload validation and roles.
5. Weeks 7–8: ML data preparation, forecasting and anomaly models.
6. Week 9: model integration, recommendations and alerts.
7. Weeks 10–11: simulations, reports, security and testing.
8. Week 12: deployment, documentation and presentation.

## Model evaluation
- Forecasting: MAE, RMSE and MAPE where target values are non-zero.
- Anomaly detection: precision, recall and F1 against labelled test cases; otherwise report qualitative review and avoid claiming validated accuracy.
- Emissions: verify factor source, units, geography, reporting year and boundary.
- Recommendations: review relevance and feasibility with domain experts.

## Safety and limitations
- The application is not an industrial control system and does not issue machine commands.
- Never connect to operational technology networks without authorization and a cybersecurity review.
- Sample data is synthetic/illustrative.
- A flagged anomaly is an investigation lead, not proof of equipment failure.
- Forecasts trained on small or simulated datasets are demonstrations, not production-grade predictions.
- Emissions depend on valid and traceable factors.
- Authentication and authorization need production hardening before multi-user deployment.
