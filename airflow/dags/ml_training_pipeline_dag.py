from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from mlpipeline.pipeline.training_pipeline import TrainingPipeline
from mlpipeline.logging.logger import get_logger

logger = get_logger(__name__)

# DAG configuration
default_args = {
    'owner': 'automl-mlops',
    'depends_on_past': False,
    'start_date': datetime(2026, 1, 1),
    'email_on_failure': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=5)
}

dag = DAG(
    'automl_training_pipeline',
    default_args=default_args,
    description='AutoML Training Pipeline with MLflow Tracking',
    schedule_interval='@daily',
    catchup=False,
    tags=['automl', 'mlops', 'mlflow']
)

# Single function to run entire pipeline
def run_training_pipeline():
    logger.info("Starting AutoML Training Pipeline")
    pipeline = TrainingPipeline()
    pipeline.run_pipeline()
    logger.info("Training Pipeline completed")

# Single task for entire pipeline
training_task = PythonOperator(
    task_id='automl_training_pipeline',
    python_callable=run_training_pipeline,
    dag=dag
)
