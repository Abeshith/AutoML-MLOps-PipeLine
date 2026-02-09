from mlpipeline.config.configuration import ConfigurationManager
from mlpipeline.components.data_ingestion import DataIngestion
from mlpipeline.logging.logger import get_logger

logger = get_logger(__name__)


class DataIngestionPipeline:
    def __init__(self):
        self.config_manager = ConfigurationManager()
    
    def run(self):
        logger.info("Data Ingestion Pipeline started")
        config = self.config_manager.get_data_ingestion_config()
        data_ingestion = DataIngestion(config=config)
        artifact = data_ingestion.download_data()
        logger.info(f"Data Ingestion Pipeline completed: {artifact.message}")
        return artifact


if __name__ == "__main__":
    pipeline = DataIngestionPipeline()
    pipeline.run()