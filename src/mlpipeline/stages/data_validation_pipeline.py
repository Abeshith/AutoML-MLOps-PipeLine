from mlpipeline.config.configuration import ConfigurationManager
from mlpipeline.components.data_validation import DataValidation
from mlpipeline.logging.logger import get_logger

logger = get_logger(__name__)


class DataValidationPipeline:
    def __init__(self):
        self.config_manager = ConfigurationManager()
    
    def run(self):
        logger.info("Data Validation Pipeline started")
        config = self.config_manager.get_data_validation_config()
        data_validation = DataValidation(config=config)
        artifact = data_validation.validate_schema()
        logger.info(f"Data Validation Pipeline completed: {artifact.message}")
        return artifact


if __name__ == "__main__":
    pipeline = DataValidationPipeline()
    pipeline.run()