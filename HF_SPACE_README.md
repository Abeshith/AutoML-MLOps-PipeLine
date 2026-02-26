---
title: AutoML MLOps Pipeline
emoji: 🤖
colorFrom: blue
colorTo: green
sdk: docker
app_port: 8000
pinned: false
license: mit
---

# AutoML MLOps Pipeline

Production-ready AutoML pipeline with MLflow tracking, monitoring, and orchestration.

## Features

- 🤖 **AutoML**: AutoGluon, FLAML, PyCaret
- 📊 **MLflow Tracking**: DagsHub integration
- 🔍 **Monitoring**: Drift detection, performance tracking
- 📈 **Observability**: Prometheus & Grafana
- 🔄 **Orchestration**: Airflow scheduling
- 🐳 **Docker**: Containerized deployment

## API Endpoints

Once deployed, access:
- **API Documentation**: `/docs`
- **Health Check**: `/health`
- **Predictions**: `/predict`
- **Monitoring**: `/monitoring/metrics`

## Quick Test

```bash
curl -X POST https://abeshith-automl-mlops-pipeline.hf.space/predict \
  -H "Content-Type: application/json" \
  -d '{"age": 45, "sex": 1, "cp": 2, "trestbps": 130, "chol": 250, "fbs": 0, "restecg": 1, "thalach": 150, "exang": 0, "oldpeak": 2.5, "slope": 2, "ca": 0, "thal": 2}'
```

## Repository

Full source code: [GitHub](https://github.com/Abeshith/AutoML-MLOps-PipeLine)
