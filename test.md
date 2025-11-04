┌─────────────────────────────────────────────────────────────────────────────┐
│                         🌍 DATA & FEATURE LAYER                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│ 🧱 This is where everything begins — the "ingredients" for our AI recipe.    │
│                                                                              │
│ ┌────────────────────────────┐                                                │
│ │ RAW DATA SOURCES           │                                                │
│ │────────────────────────────│                                                │
│ │ 📦 What it is:                                                 │
│ │ - Information from databases, sensors, APIs, or logs.          │
│ │ - Could be numbers, images, text, or clicks.                   │
│ │                                                                │
│ │ 💡 Why it matters:                                             │
│ │ - Models can’t think without data. They learn from examples.   │
│ └──────────────┬─────────────┘                                                │
│                │                                                             │
│                ▼                                                             │
│ ┌────────────────────────────┐                                                │
│ │ ETL PIPELINES (Airflow)    │                                                │
│ │────────────────────────────│                                                │
│ │ ⚙️ What happens:                                                │
│ │ - Airflow is like a robot scheduler.                            │
│ │ - It tells the computer:                                        │
│ │    → when to collect data,                                      │
│ │    → how to clean it,                                           │
│ │    → and where to store it.                                     │
│ │                                                                │
│ │ 🧼 Tasks it does:                                               │
│ │ - Remove duplicates and missing values.                        │
│ │ - Convert text to numbers or categories.                       │
│ │ - Create features (new useful columns).                         │
│ │                                                                │
│ │ 🧮 Why Airflow:                                                 │
│ │ - Keeps all data jobs organized and on time.                   │
│ └──────────────┬─────────────┘                                                │
│                │                                                             │
│                ▼                                                             │
│ ┌────────────────────────────┐                                                │
│ │ DATA VERSIONING (DVC)      │                                                │
│ │────────────────────────────│                                                │
│ │ 📂 What happens:                                                │
│ │ - DVC keeps track of dataset versions — like Git for data.      │
│ │ - Each change to data is saved and tagged.                      │
│ │                                                                │
│ │ 💡 Why:                                                        │
│ │ - We always know *which data* created *which model.*            │
│ │ - Makes experiments reproducible and safe.                     │
│ └────────────────────────────┘                                    │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘


                 ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ⚙️ MODEL DEVELOPMENT LAYER                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│ 🧠 This is the “learning” part — where computers actually study examples     │
│     and get smarter through repetition and feedback.                         │
│                                                                              │
│ ┌────────────────────────────┐                                                │
│ │ MODEL TRAINING (Kubeflow)  │                                                │
│ │────────────────────────────│                                                │
│ │ - We feed the model with training data.                                    │
│ │ - It looks for patterns and builds “rules.”                                │
│ │ - Kubeflow automates this so we can train again and again easily.          │
│ │                                                                          │
│ │ 📊 Metrics we watch:                                                      │
│ │   Accuracy → right predictions ratio                                      │
│ │   Precision → % of correct positives                                      │
│ │   Recall → how many real cases we caught                                  │
│ │   F1-score → balance between precision & recall                           │
│ │   AUC → how well we separate good/bad cases                               │
│ │   Loss → difference between guess and truth                               │
│ │   Latency → speed of predictions                                          │
│ └──────────────┬─────────────┘                                                │
│                ▼                                                             │
│ ┌────────────────────────────┐                                                │
│ │ EXPERIMENT TRACKING (MLflow)│                                               │
│ │────────────────────────────│                                                │
│ │ - Keeps a diary of every experiment: parameters, data, code, metrics.      │
│ │ - So we can compare and reproduce results.                                 │
│ │ - Like a science lab notebook for AI.                                      │
│ └──────────────┬─────────────┘                                                │
│                ▼                                                             │
│ ┌────────────────────────────┐                                                │
│ │ MODEL REGISTRY (MLflow)    │                                                │
│ │────────────────────────────│                                                │
│ │ - Stores the trained models safely with version numbers.                   │
│ │ - Shows who made them, when, and how well they work.                       │
│ │ - Lets us go back or promote new ones later.                               │
│ └──────────────┬─────────────┘                                                │
│                ▼                                                             │
│ ┌────────────────────────────┐                                                │
│ │ PROMOTION DECISION         │                                                │
│ │────────────────────────────│                                                │
│ │ - Compare new vs old model.                                                │
│ │ - If new one is better → promote it.                                       │
│ │ - If not → keep old one in production.                                     │
│ │ - Humans may approve this step for safety.                                 │
│ └────────────────────────────┘                                                │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘


                 ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                       🚀 DEPLOYMENT & SERVING LAYER                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│ 🛰️ Now the model leaves the lab and goes into the real world!                │
│                                                                              │
│ ┌────────────────────────────┐     ┌────────────────────────────┐            │
│ │ MODEL SERVING (KServe)     │     │ DEPLOYMENT (Argo Rollouts) │            │
│ │────────────────────────────│     │────────────────────────────│            │
│ │ - KServe makes the model reachable via API.                    │           │
│ │ - Apps send data → get predictions instantly.                  │           │
│ │ - It can autoscale to handle many users.                       │           │
│ │                                                                │           │
│ │ Argo Rollouts decides *how* to deploy safely:                  │           │
│ │ - Canary: send 10% traffic to new model, test metrics.         │           │
│ │ - Blue-Green: run both old and new, then switch completely.    │           │
│ │ - Auto rollback if new model performs worse.                   │           │
│ └──────────────┬─────────────┘     └──────────────┬─────────────┘            │
│                │                                  │                          │
│                ▼                                  ▼                          │
│ ┌────────────────────────────┐       ┌────────────────────────────┐           │
│ │ PROMETHEUS MONITORING      │       │ GRAFANA DASHBOARDS         │           │
│ │────────────────────────────│       │────────────────────────────│           │
│ │ - Measures latency, errors, CPU/GPU usage.                     │           │
│ │ - Watches for sudden drops in accuracy.                        │           │
│ │ - Exposes all numbers as /metrics for Grafana.                 │           │
│ │                                                                │           │
│ │ - Grafana shows pretty charts and sends alerts (email, Slack). │           │
│ │ - Alerts trigger Airflow or humans when things drift.          │           │
│ └──────────────┬─────────────┘       └──────────────┬─────────────┘           │
│                │                                  │                          │
│                ▼                                  ▼                          │
│ ┌────────────────────────────┐       ┌────────────────────────────┐           │
│ │ EVIDENTLY.AI MONITORING    │       │ HUMAN-IN-THE-LOOP          │           │
│ │────────────────────────────│       │────────────────────────────│           │
│ │ - Checks if new data looks very different (drift).              │           │
│ │ - Uses math tests like PSI or KS to detect changes.             │           │
│ │ - Visualizes trends to confirm drift visually.                  │           │
│ │                                                                │           │
│ │ - Humans review reports before retraining.                     │           │
│ │ - Adds accountability & safety.                                 │           │
│ └────────────────────────────┘       └────────────────────────────┘           │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘


                 ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      🔁 ORCHESTRATION & RETRAINING LAYER                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│ 🕹️ When drift or poor accuracy is detected, this layer makes the system fix  │
│     itself by retraining with new data.                                      │
│                                                                              │
│ ┌────────────────────────────┐                                                │
│ │ AIRFLOW (Conductor)        │                                                │
│ │────────────────────────────│                                                │
│ │ - Listens for alerts from Grafana or Evidently.                            │
│ │ - Decides when to rerun training jobs.                                     │
│ │ - Triggers Kubeflow to start retraining.                                   │
│ │ - Keeps logs and schedules for every task.                                 │
│ └──────────────┬─────────────┘                                                │
│                ▼                                                             │
│ ┌────────────────────────────┐                                                │
│ │ RETRAIN PIPELINE (Kubeflow)│                                                │
│ │────────────────────────────│                                                │
│ │ - Loads latest data from DVC or Feature Store.                             │
│ │ - Retrains the model automatically.                                        │
│ │ - Logs metrics to MLflow for comparison.                                   │
│ │ - If improved → registers and promotes new version.                        │
│ │ - If worse → keeps old one.                                                │
│ └──────────────┬─────────────┘                                                │
│                ▼                                                             │
│ ┌────────────────────────────┐                                                │
│ │ GOVERNANCE & EXPLAINABILITY│                                                │
│ │────────────────────────────│                                                │
│ │ - Uses SHAP or LIME to explain why the model made decisions.               │
│ │ - Runs fairness and bias checks.                                           │
│ │ - Keeps audit logs for compliance (banks, health, etc.).                   │
│ │ - Humans sign off before final production promotion.                       │
│ └────────────────────────────┘                                                │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
