import requests
import json

BASE_URL = "http://localhost:8000"


def test_health():
    response = requests.get(f"{BASE_URL}/health/")
    print(f"Health Check: {response.json()}")


def test_predict():
    data = {
        "id": 1,
        "Age": 50,
        "Sex": 1,
        "Chest pain type": 2,
        "BP": 120,
        "Cholesterol": 200,
        "FBS over 120": 0,
        "EKG results": 0,
        "Max HR": 150,
        "Exercise angina": 0,
        "ST depression": 1.0,
        "Slope of ST": 1,
        "Number of vessels fluro": 0,
        "Thallium": 3
    }
    response = requests.post(f"{BASE_URL}/predict/", json=data)
    print(f"Prediction: {response.json()}")


def test_batch_predict():
    data = {
        "data": [
            {
                "id": 1,
                "Age": 50,
                "Sex": 1,
                "Chest pain type": 2,
                "BP": 120,
                "Cholesterol": 200,
                "FBS over 120": 0,
                "EKG results": 0,
                "Max HR": 150,
                "Exercise angina": 0,
                "ST depression": 1.0,
                "Slope of ST": 1,
                "Number of vessels fluro": 0,
                "Thallium": 3
            },
            {
                "id": 2,
                "Age": 60,
                "Sex": 0,
                "Chest pain type": 1,
                "BP": 130,
                "Cholesterol": 220,
                "FBS over 120": 1,
                "EKG results": 1,
                "Max HR": 140,
                "Exercise angina": 1,
                "ST depression": 2.0,
                "Slope of ST": 2,
                "Number of vessels fluro": 1,
                "Thallium": 6
            }
        ]
    }
    response = requests.post(f"{BASE_URL}/predict/batch", json=data)
    print(f"Batch Prediction: {response.json()}")


if __name__ == "__main__":
    print("Testing API Endpoints...")
    print("-" * 50)
    
    try:
        test_health()
        print("-" * 50)
        test_predict()
        print("-" * 50)
        test_batch_predict()
    except Exception as e:
        print(f"Error: {e}")
