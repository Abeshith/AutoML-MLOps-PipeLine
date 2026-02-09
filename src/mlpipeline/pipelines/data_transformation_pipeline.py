from mlpipeline.config.configuration import ConfigurationManager
from mlpipeline.components.data_transformation import DataTransformation
from mlpipeline.logging.logger import get_logger

logger = get_logger(__name__)


class DataTransformationPipeline:
    def __init__(self):
        self.config_manager = ConfigurationManager()
    
    def run(self):
        logger.info("Data Transformation Pipeline started")
        config = self.config_manager.get_data_transformation_config()
        data_transformation = DataTransformation(config=config)
        artifact = data_transformation.transform()
        logger.info(f"Data Transformation Pipeline completed: {artifact.message}")
        return artifact


if __name__ == "__main__":
    pipeline = DataTransformationPipeline()
    pipeline.run()