from fastapi import APIRouter, HTTPException
from app.schemas.request import PredictionRequest, BatchPredictionRequest
from app.schemas.response import PredictionResponse, BatchPredictionResponse
from app.utils.model_loader import model_loader
import pandas as pd

router = APIRouter(prefix="/predict", tags=["prediction"])


def convert_to_original_columns(data_dict):
    mapping = {
        "Chest_pain_type": "Chest pain type",
        "FBS_over_120": "FBS over 120",
        "EKG_results": "EKG results",
        "Max_HR": "Max HR",
        "Exercise_angina": "Exercise angina",
        "ST_depression": "ST depression",
        "Slope_of_ST": "Slope of ST",
        "Number_of_vessels_fluro": "Number of vessels fluro"
    }
    return {mapping.get(k, k): v for k, v in data_dict.items()}


def add_interaction_features(df):
    df['id_x_Age'] = df['id'] * df['Age']
    return df


@router.post("/", response_model=PredictionResponse)
async def predict_single(request: PredictionRequest):
    try:
        pipeline = model_loader.get_pipeline()
        input_dict = convert_to_original_columns(request.model_dump())
        df = pd.DataFrame([input_dict])
        df = add_interaction_features(df)
        result = pipeline.predict(df)
        
        return PredictionResponse(
            prediction=result["predictions"][0],
            probability=result.get("probabilities")[0] if result.get("probabilities") else None
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/batch", response_model=BatchPredictionResponse)
async def predict_batch(request: BatchPredictionRequest):
    try:
        pipeline = model_loader.get_pipeline()
        data_list = [convert_to_original_columns(item.model_dump()) for item in request.data]
        df = pd.DataFrame(data_list)
        df = add_interaction_features(df)
        result = pipeline.predict(df)
        
        return BatchPredictionResponse(
            predictions=result["predictions"],
            probabilities=result.get("probabilities"),
            num_samples=result["num_samples"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
