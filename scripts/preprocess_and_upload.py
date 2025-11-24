import os
import cv2
import numpy as np
import pandas as pd
import pickle
import pymongo
import certifi
from tqdm import tqdm
import tensorflow as tf
from dotenv import load_dotenv

# Cargar variables de entorno (.env debe estar en la raiz o configurado localmente)
load_dotenv("../.env")

# --- CONFIGURACIÓN LOCAL ---
IMG_SIZE = 64  # 64x64 para ahorrar espacio en Mongo (512MB límite)
DATA_PATH = "../data/HAM10000/"  # Ajusta a tu ruta real donde extrajiste las imágenes
METADATA_CSV = "../data/HAM10000_metadata.csv"  # Ajusta a tu CSV
MONGO_URI = os.getenv("MONGO_URI")
DB_NAME = "skin_cancer_db"
COLLECTION_NAME = "skin_images"

# Cargar modelos (Solo funciona en local)
print("Cargando modelos de IA...")
try:
    model_resnet = tf.keras.models.load_model("modelo_resnet.keras")
    model_alexnet = tf.keras.models.load_model(
        "modelo_alexnet.keras"
    )  # Asegúrate del nombre correcto
    print("Modelos cargados exitosamente.")
except Exception as e:
    print(f"Error cargando modelos: {e}")
    exit()


def process_image(path):
    """Lee imagen, redimensiona y normaliza"""
    if not os.path.exists(path):
        return None
    img = cv2.imread(path)
    if img is None:
        return None
    img = cv2.resize(img, (IMG_SIZE, IMG_SIZE))
    # Convertir BGR a RGB
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    return img


def run_pipeline():
    # 1. Leer CSV
    df = pd.read_csv(METADATA_CSV)
    # Limitar si es necesario, pero pidió 10015 datos.
    # df = df.sample(frac=1).reset_index(drop=True)

    data_to_upload = []

    print(f"Procesando {len(df)} imágenes...")

    for idx, row in tqdm(df.iterrows(), total=len(df)):

        # Construir rutas (Ajustar según estructura real de carpetas HAM10000)
        # Asumiendo que imagen está en folder images/ y mascara en masks/
        img_name = row["image_id"] + ".jpg"
        img_path = os.path.join(DATA_PATH, "images", img_name)

        # NOTA: HAM10000 a veces no tiene máscaras públicas para todas.
        # Si no tienes máscaras, generaremos una máscara dummy o usaremos segmentación básica.
        # Asumiremos que tienes máscaras correspondientes o usaremos la misma imagen procesada.
        mask_path = os.path.join(
            DATA_PATH, "masks", row["image_id"] + "_segmentation.png"
        )

        img_array = process_image(img_path)

        if img_array is None:
            continue

        # Procesar Máscara
        mask_array = process_image(mask_path)

        # Si no existe máscara, creamos una negra o usamos lógica de umbral simple
        if mask_array is None:
            # Crear máscara dummy (negra) si no existe archivo
            mask_array = np.zeros((IMG_SIZE, IMG_SIZE, 3), dtype=np.uint8)
            has_tumor_mask = 0
        else:
            has_tumor_mask = 1

        # --- PRE-CALCULAR PREDICCIONES ---
        # Preparamos batch de 1
        img_batch = np.expand_dims(img_array / 255.0, axis=0)

        pred_res = model_resnet.predict(img_batch, verbose=0)[0][
            0
        ]  # Asumiendo salida sigmoide (0-1)
        pred_alex = model_alexnet.predict(img_batch, verbose=0)[0][0]

        # Estructura del Documento Mongo
        doc = {
            "original_index": idx,
            "image_id": row["image_id"],  # string ej: ISIC_0027419
            "patient_id": idx,  # Usamos indice numérico para la búsqueda simple del usuario (0-10014)
            # Guardamos como lista nativa de Python para JSON serializable
            "mri_image_64x64": img_array.tolist(),
            "mask_image_64x64": mask_array.tolist(),
            "prediction_resnet50": {"1": float(pred_res)},
            "prediction_alexnet": {"1": float(pred_alex)},
            "has_mask": has_tumor_mask,
        }
        data_to_upload.append(doc)

    # 2. Guardar Pickle local (Backup)
    print("Guardando backup local .pkl...")
    with open("skin_data_backup.pkl", "wb") as f:
        pickle.dump(data_to_upload, f)

    # 3. Subir a MongoDB
    print("Conectando a MongoDB Atlas...")
    client = pymongo.MongoClient(MONGO_URI, tlsCAFile=certifi.where())
    db = client[DB_NAME]
    collection = db[COLLECTION_NAME]

    print("Limpiando colección antigua...")
    collection.delete_many({})

    print("Insertando documentos...")
    # Insertar en lotes para evitar timeout
    batch_size = 100
    for i in range(0, len(data_to_upload), batch_size):
        batch = data_to_upload[i : i + batch_size]
        collection.insert_many(batch)
        print(f"Lote {i}-{i+batch_size} insertado.")

    print("¡Carga Completa!")


if __name__ == "__main__":
    run_pipeline()
