import os
import pandas as pd
from pathlib import Path
from autogluon.tabular import TabularPredictor
from mlpipeline.logging.logger import get_logger
from mlpipeline.exception import MLPipelineException
import sys

logger = get_logger(__name__)

# Project root is 4 levels up from this file:
# src/mlpipeline/pipeline/prediction_pipeline.py  ->  project root
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_MODEL_PATH = _PROJECT_ROOT / "models" / "production" / "model"


class PredictionPipeline:
    def __init__(self, model_path: str = None):
        if model_path is None:
            # Prefer explicit env var, fall back to path relative to this file
            model_path = os.environ.get(
                "MODEL_PATH", str(_DEFAULT_MODEL_PATH)
            )
        self.model_path = Path(model_path)
        self.model = None
    
    def load_model(self):
        try:
            if not self.model_path.exists():
                raise FileNotFoundError(f"Model not found at {self.model_path}")
            
            logger.info(f"Loading model from {self.model_path}")
            self.model = TabularPredictor.load(str(self.model_path))
            logger.info("Model loaded successfully")
            
        except Exception as e:
            raise MLPipelineException(f"Failed to load model: {str(e)}", sys)
    
    def predict(self, input_data: pd.DataFrame) -> dict:
        try:
            if self.model is None:
                self.load_model()
            
            logger.info("Making predictions")
            predictions = self.model.predict(input_data)
            binary_predictions = (predictions > 0).astype(int)
            
            try:
                probabilities = self.model.predict_proba(input_data)
                proba_list = probabilities.values.tolist() if hasattr(probabilities, 'values') else probabilities
            except:
                proba_list = None
            
            result = {
                "predictions": binary_predictions.tolist(),
                "probabilities": proba_list,
                "num_samples": len(input_data)
            }
            
            logger.info(f"Predictions completed for {len(input_data)} samples")
            return result
            
        except Exception as e:
            raise MLPipelineException(f"Prediction failed: {str(e)}", sys)
    
    def predict_single(self, input_dict: dict) -> dict:
        try:
            df = pd.DataFrame([input_dict])
            result = self.predict(df)
            
            return {
                "prediction": result["predictions"][0],
                "probability": result["probabilities"][0] if result["probabilities"] else None
            }
            
        except Exception as e:
            raise MLPipelineException(f"Single prediction failed: {str(e)}", sys)


if __name__ == "__main__":
    pipeline = PredictionPipeline()
    test_data = pd.read_csv("artifacts/feature_engineering/test_features.csv")
    
    if "Heart Disease" in test_data.columns:
        test_data = test_data.drop(columns=["Heart Disease"])
    
    results = pipeline.predict(test_data.head(10))
    logger.info(f"Predictions: {results['predictions']}")
    logger.info(f"Number of samples: {results['num_samples']}")
