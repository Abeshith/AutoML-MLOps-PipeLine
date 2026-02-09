import pandas as pd
import json
from sklearn.metrics import accuracy_score, f1_score, classification_report
from mlpipeline.entity import ModelEvaluationConfig, ModelEvaluationArtifact
from autogluon.tabular import TabularPredictor
from mlpipeline.logging.logger import get_logger
from mlpipeline.exception import ModelEvaluationException
import sys
import os

logger = get_logger(__name__)


class ModelEvaluation:
    def __init__(self, config: ModelEvaluationConfig):
        self.config = config
    
    def evaluate(self) -> ModelEvaluationArtifact:
        try:
            logger.info("Starting model evaluation")
            
            test_df = pd.read_csv(self.config.test_data_path)
            
            predictor = TabularPredictor.load(str(self.config.model_path))
            
            predictions = predictor.predict(test_df)
            y_test = test_df[self.config.target_column]
            
            predictions_binary = (predictions > 0).astype(int)
            y_test_binary = (y_test > 0).astype(int)
            
            accuracy = float(accuracy_score(y_test_binary, predictions_binary))
            f1 = float(f1_score(y_test_binary, predictions_binary, average='weighted'))
            
            metrics = {
                "accuracy": accuracy,
                "f1_score": f1
            }
            
            os.makedirs(self.config.root_dir, exist_ok=True)
            
            with open(self.config.metrics_file, "w") as f:
                json.dump(metrics, f, indent=2)
            
            logger.info(f"Evaluation metrics: {metrics}")
            
            return ModelEvaluationArtifact(
                is_model_accepted=True,
                evaluation_metrics=metrics,
                message=f"Model evaluation completed with accuracy: {accuracy:.4f}"
            )
        except Exception as e:
            raise ModelEvaluationException(str(e), sys)