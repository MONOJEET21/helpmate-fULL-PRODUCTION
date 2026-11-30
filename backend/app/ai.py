from fastapi import UploadFile

async def predict_crop_disease(file: UploadFile) -> dict:
    # DEMO PLACEHOLDER: replace with preprocessing and inference from a validated trained model.
    content = await file.read(8 * 1024 * 1024 + 1)
    if len(content) > 8 * 1024 * 1024:
        raise ValueError("Image must be 8 MB or smaller")
    return {
        "status": "demo_placeholder",
        "message": "Image received. No trained disease model is connected yet.",
        "prediction": None,
        "confidence": None,
        "next_step": "Connect and validate the AgriBrain model before using this for farm decisions."
    }
