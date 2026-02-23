import pandas as pd
import numpy as np
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from typing import Dict, Any, List
import json
from pathlib import Path
from datetime import datetime


class PerformanceTracker:
    def __init__(self, metrics_dir: Path):
        self.metrics_dir = Path(metrics_dir)
        self.metrics_dir.mkdir(parents=True, exist_ok=True)
        self.history = []
    
    def track_batch_performance(self, 
                               y_true: np.ndarray, 
                               y_pred: np.ndarray,
                               model_version: str = "v1") -> Dict[str, float]:
        """Calculate and track performance metrics"""
        metrics = {
            "timestamp": datetime.now().isoformat(),
            "model_version": model_version,
            "accuracy": float(accuracy_score(y_true, y_pred)),
            "f1_score": float(f1_score(y_true, y_pred, average='weighted', zero_division=0)),
            "precision": float(precision_score(y_true, y_pred, average='weighted', zero_division=0)),
            "recall": float(recall_score(y_true, y_pred, average='weighted', zero_division=0)),
            "n_samples": len(y_true)
        }
        
        self.history.append(metrics)
        self._save_metrics(metrics)
        
        return metrics
    
    def _save_metrics(self, metrics: Dict[str, Any]):
        """Save metrics to file"""
        metrics_file = self.metrics_dir / f"metrics_{datetime.now().strftime('%Y%m%d')}.jsonl"
        with open(metrics_file, 'a') as f:
            f.write(json.dumps(metrics) + '\n')
    
    def get_recent_metrics(self, n: int = 10) -> List[Dict[str, Any]]:
        """Get recent n metric entries"""
        return self.history[-n:] if len(self.history) >= n else self.history
    
    def get_metrics_summary(self) -> Dict[str, float]:
        """Get summary statistics of recent metrics"""
        if not self.history:
            return {}
        
        df = pd.DataFrame(self.history)
        return {
            "mean_accuracy": float(df['accuracy'].mean()),
            "mean_f1_score": float(df['f1_score'].mean()),
            "mean_precision": float(df['precision'].mean()),
            "mean_recall": float(df['recall'].mean()),
            "total_samples": int(df['n_samples'].sum())
        }
