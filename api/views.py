from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.conf import settings
import pymongo
import certifi

# Conexión Global (Singleton pattern para evitar reconexiones)
client = None
collection = None

def get_db_collection():
    global client, collection
    if collection is None:
        try:
            client = pymongo.MongoClient(settings.MONGO_URI, tlsCAFile=certifi.where())
            db = client[settings.MONGO_DBNAME]
            collection = db[settings.COLLECTION_NAME]
        except Exception as e:
            print(f"❌ Error Mongo: {e}")
    return collection

def mongo_document_to_json(doc):
    if doc and '_id' in doc:
        doc['_id'] = str(doc['_id'])
    return doc

@api_view(['GET'])
def get_image_by_index(request, index_id):
    col = get_db_collection()
    if col is None: return Response({"error": "DB Error"}, status=500)
    
    try:
        # Buscamos por 'patient_id' que es el índice numérico simple (0, 1, 2...)
        document = col.find_one({"patient_id": int(index_id)})
        if document:
            return Response(mongo_document_to_json(document))
        return Response({"error": "ID no encontrado"}, status=404)
    except ValueError:
        return Response({"error": "Debe ser un número"}, status=400)

@api_view(['GET'])
def get_random_images(request, count):
    col = get_db_collection()
    if col is None: return Response({"error": "DB Error"}, status=500)
    
    pipeline = [{ "$sample": { "size": int(count) } }]
    documents = list(col.aggregate(pipeline))
    return Response([mongo_document_to_json(doc) for doc in documents])

@api_view(['GET'])
def get_random_tumor_images(request, count):
    col = get_db_collection()
    if col is None: return Response({"error": "DB Error"}, status=500)
    
    # Buscamos aquellos donde has_mask sea 1
    pipeline = [
        { "$match": { "has_mask": 1 } },
        { "$sample": { "size": int(count) } }
    ]
    documents = list(col.aggregate(pipeline))
    if documents:
        return Response([mongo_document_to_json(doc) for doc in documents])
    return Response({"error": "No se encontraron muestras con máscara"}, status=404)