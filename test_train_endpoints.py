import requests

BASE_URL = "http://localhost:8000"


def test_reload():
    print("Testing model reload...")
    response = requests.post(f"{BASE_URL}/train/reload")
    print(f"Response: {response.json()}\n")


def test_health_after_load():
    print("Testing health after model load...")
    response = requests.get(f"{BASE_URL}/health/")
    print(f"Response: {response.json()}\n")


def test_ready():
    print("Testing readiness endpoint...")
    response = requests.get(f"{BASE_URL}/health/ready")
    print(f"Response: {response.json()}\n")


if __name__ == "__main__":
    test_reload()
    test_health_after_load()
    test_ready()
    print("All endpoint tests completed!")
