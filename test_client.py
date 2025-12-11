import base64
import requests

# Ruta local a una imagen de prueba
img_path = r"C:\Users\inaki\Downloads\PC3\mi-PC3\test.png"  # ajusta la ruta real

with open(img_path, "rb") as f:
    img_b64 = base64.b64encode(f.read()).decode("utf-8")

payload = {
    "data": img_b64,
}

# min_confidence es opcional, por defecto 80
resp = requests.post("http://127.0.0.1:8080/image?min_confidence=80", json=payload)
print("STATUS:", resp.status_code)
print("BODY:", resp.text)
