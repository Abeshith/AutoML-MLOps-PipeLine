import pandas as pd
from mlpipeline.entity import ModelTrainerConfig, ModelTrainerArtifact
from mlpipeline.automl import AutoMLFactory
from mlpipeline.logging.logger import get_logger
from mlpipeline.exception import ModelTrainingException
from mlpipeline.constants import AUTOML_CONFIG_FILE_PATH
from mlpipeline.utils.common import read_yaml
from pathlib import Path
import sys
import os

logger = get_logger(__name__)


class AutoMLTrainer:
    def __init__(self, config: ModelTrainerConfig):
        self.config = config
    
    def train(self) -> ModelTrainerArtifact:
        try:
            logger.info("Starting model training")
            
            train_df = pd.read_csv(self.config.train_data_path)
            
            automl_config = read_yaml(Path(AUTOML_CONFIG_FILE_PATH))
            library_config = automl_config[self.config.automl_library]
            
            trainer = AutoMLFactory.create_trainer(
                self.config.automl_library,
                library_config
            )
            
            os.makedirs(self.config.root_dir, exist_ok=True)
            
            if self.config.automl_library == 'autogluon':
                metrics = trainer.train(train_df, self.config.target_column, self.config.model_path)
            else:
                X_train = train_df.drop(columns=[self.config.target_column])
                y_train = train_df[self.config.target_column]
                metrics = trainer.train(X_train, y_train, self.config.model_path)
            
            logger.info(f"Model trained with metrics: {metrics}")
            
            return ModelTrainerArtifact(
                model_path=self.config.model_path,
                train_metrics=metrics,
                is_trained=True,
                message=f"Model trained successfully with score: {metrics.get('score', 0.0):.4f}"
            )
        except Exception as e:
            raise ModelTrainingException(str(e), sys)